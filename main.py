"""
🎙️ 全自动说书人生产线 - 主入口

使用方法:
    1. 将小说txt文件放入 input/ 目录
    2. 运行: python main.py
    3. 产出音频在 output/ 目录
"""

import os
import sys
import glob
import time
import yaml
import shutil

# 确保能找到modules
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.cleaner import process_novel
from modules.ai_parser import parse_chapter, extract_all_speakers
from modules.cast_manager import CastManager
from modules.tts_engine import TTSEngine
from modules.audio_editor import AudioEditor


def load_config(config_path: str = "config.yaml") -> dict:
    """加载配置文件"""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def find_novel_files(input_dir: str) -> list:
    """在input目录中找到所有txt文件"""
    patterns = [
        os.path.join(input_dir, "*.txt"),
        os.path.join(input_dir, "*.TXT"),
    ]
    files = []
    for pattern in patterns:
        files.extend(glob.glob(pattern))
    return sorted(set(files))


def main():
    """主流水线"""
    start_time = time.time()
    task_timestamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(start_time))

    print("=" * 60)
    print("🎙️  全自动说书人生产线")
    print("    完全本地运行 | ChatTTS")
    print("=" * 60)

    # --- 0. 加载配置 ---
    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base_dir)

    config = load_config("config.yaml")
    tts_config = config.get("tts", {})
    llm_config = config.get("llm", {})
    audio_config = config["audio"]
    paths_config = config["paths"]
    cleaner_config = config["cleaner"]

    input_dir = paths_config["input_dir"]
    temp_dir = paths_config["temp_dir"]
    output_dir = paths_config["output_dir"]
    characters_file = paths_config["characters_file"]

    # 创建目录
    os.makedirs(input_dir, exist_ok=True)
    os.makedirs(temp_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    # --- 1. 查找小说文件 ---
    novel_files = find_novel_files(input_dir)

    if not novel_files:
        print(f"\n❌ 在 {os.path.abspath(input_dir)} 目录中没有找到txt文件")
        print("   请将小说txt文件放入 input/ 目录后重新运行")
        return

    print(f"\n📚 找到 {len(novel_files)} 个小说文件:")
    for f in novel_files:
        print(f"   - {os.path.basename(f)}")

    # --- 2. 初始化各模块 ---
    print("\n🔧 初始化模块...")

    # 初始化TTS引擎（加载模型，最耗时的一步）
    tts_engine = TTSEngine(**tts_config)
    tts_engine.initialize()

    # 初始化演员库
    cast_manager = CastManager(config, characters_file)

    # 初始化音频编辑器
    audio_editor = AudioEditor(audio_config)

    # --- 3. 逐文件处理 ---
    for novel_path in novel_files:
        novel_name = os.path.splitext(os.path.basename(novel_path))[0]
        
        # 在处理期间使用固定的输出文件夹，以便支持断点续传
        novel_output_dir = os.path.join(output_dir, "成品有声书", novel_name)
        os.makedirs(novel_output_dir, exist_ok=True)
        
        # 为每本小说创建独立的临时缓存文件夹，防止不同小说的缓存混淆
        novel_temp_dir = os.path.join(temp_dir, novel_name)
        os.makedirs(novel_temp_dir, exist_ok=True)
        
        print(f"\n{'='*60}")
        print(f"📖 开始处理: {novel_name}")
        print(f"{'='*60}")
        
        chapter_mp3_files = []

        # --- 模块1：文本清洗与切片 ---
        chapters = process_novel(
            file_path=novel_path,
            junk_patterns=cleaner_config["junk_patterns"],
            chapter_pattern=cleaner_config["chapter_pattern"],
            chunk_size=llm_config.get("chunk_size", 2000), 
        )

        if not chapters:
            print(f"  ⚠️ 没有可处理的章节，跳过此文件")
            continue

        # --- 并行处理优化 (生产者-消费者模型) ---
        import threading
        import queue

        total_chapters = len(chapters)
        task_queue = queue.Queue(maxsize=3) # 控制队列大小，防止一次性请求过多大模型 API

        # 生产者线程：负责大模型解析
        def parser_worker():
            for ch_idx, chapter in enumerate(chapters):
                ch_num = chapter["chapter_num"]
                ch_title = chapter["title"]

                output_mp3 = os.path.join(novel_output_dir, f"第{ch_num}章.mp3")
                
                # 检查是否已有最终MP3（全流程跳过）
                if os.path.exists(output_mp3):
                    print(f"\n[解析线程] ⏩ 已有成品 {output_mp3}，跳过解析")
                    task_queue.put((ch_idx, chapter, output_mp3, None))
                    continue

                print(f"\n{'─'*50}")
                print(f"📖 [解析线程] [{ch_idx + 1}/{total_chapters}] {ch_title} - 开始请求大模型")
                print(f"{'─'*50}")

                # 调用 AI 解析
                script_lines = parse_chapter(
                    chapter=chapter,
                    llm_config=llm_config,
                    cache_dir=novel_temp_dir,
                )
                
                # 将解析好的剧本放入队列，交由合成线程处理
                task_queue.put((ch_idx, chapter, output_mp3, script_lines))
                
            # 发送结束信号
            task_queue.put(None)

        # 消费者线程：负责 TTS 合成与拼接
        def tts_worker():
            while True:
                item = task_queue.get()
                if item is None:
                    task_queue.task_done()
                    break
                    
                ch_idx, chapter, output_mp3, script_lines = item
                ch_num = chapter["chapter_num"]
                ch_title = chapter["title"]

                if script_lines is None:
                    # 已经被标记为已有成品
                    chapter_mp3_files.append(output_mp3)
                    task_queue.task_done()
                    continue

                if not script_lines:
                    print(f"\n[合成线程] ⚠️ 第{ch_num}章解析结果为空，跳过合成")
                    task_queue.task_done()
                    continue

                print(f"\n{'─'*50}")
                print(f"🔊 [合成线程] [{ch_idx + 1}/{total_chapters}] {ch_title} - 开始语音合成")
                print(f"{'─'*50}")

                chapter_start = time.time()
                ch_dir = os.path.join(novel_temp_dir, f"ch{ch_num:03d}")

                # 分配音色
                voice_map = cast_manager.assign_voices(script_lines)

                # TTS语音合成
                synthesis_results = tts_engine.synthesize_chapter(
                    script_lines=script_lines,
                    voice_map=voice_map,
                    chapter_dir=ch_dir,
                )

                # 音频拼接导出
                final_mp3 = audio_editor.assemble_chapter(
                    synthesis_results=synthesis_results,
                    chapter_dir=ch_dir,
                    chapter_num=ch_num,
                    chapter_title=ch_title,
                    output_dir=novel_output_dir,
                )
                
                if final_mp3 and os.path.exists(final_mp3):
                    chapter_mp3_files.append(final_mp3)

                chapter_elapsed = time.time() - chapter_start
                print(f"  ⏱️ 本章合成耗时: {chapter_elapsed:.1f}秒")
                task_queue.task_done()

        # 启动双线程流水线
        print("\n🚀 启动双线程流水线 (边解析边合成)...")
        t_parser = threading.Thread(target=parser_worker, name="ParserThread")
        t_tts = threading.Thread(target=tts_worker, name="TTSThread")
        
        t_parser.start()
        t_tts.start()
        
        # 等待所有任务完成
        t_parser.join()
        t_tts.join()

        # 按照章节编号对 mp3 列表排序，防止线程乱序导致最终拼接顺序错误
        import re
        def get_ch_num(f):
            match = re.search(r'第(\d+)章\.mp3', f)
            return int(match.group(1)) if match else 0
        chapter_mp3_files = sorted(chapter_mp3_files, key=get_ch_num)

        # --- 拼接全书音频 ---
        if chapter_mp3_files:
            audio_editor.assemble_novel(
                novel_name=novel_name,
                chapter_files=chapter_mp3_files,
                output_dir=novel_output_dir
            )
            
        # 将原始 txt 文件移动到成品文件夹中
        try:
            shutil.move(novel_path, os.path.join(novel_output_dir, os.path.basename(novel_path)))
            print(f"  📁 原始文本已移动至: {novel_output_dir}")
        except Exception as e:
            print(f"  ⚠️ 移动原始文本失败: {e}")
            
        # 将成品文件夹整体移动到带时间戳的任务文件夹中进行归档
        try:
            task_output_dir = os.path.join(output_dir, "成品有声书", task_timestamp)
            os.makedirs(task_output_dir, exist_ok=True)
            final_dest = os.path.join(task_output_dir, novel_name)
            if os.path.exists(final_dest):
                shutil.rmtree(final_dest)
            shutil.move(novel_output_dir, task_output_dir)
            print(f"  📦 本书已打包归档至: {final_dest}")
        except Exception as e:
            print(f"  ⚠️ 归档本书失败: {e}")

    # --- 4. 完成 ---
    total_elapsed = time.time() - start_time
    total_min = total_elapsed / 60

    print(f"\n{'='*60}")
    print(f"🎉 全部完成！")
    print(f"   总耗时: {total_min:.1f} 分钟")
    print(f"   输出目录: {os.path.abspath(output_dir)}")
    print(f"{'='*60}")

    # 打印演员库摘要
    print(f"\n{cast_manager.get_summary()}")

    # 列出所有产出文件 (支持子目录，如 成品有声书)
    mp3_files = sorted(glob.glob(os.path.join(output_dir, "**", "*.mp3"), recursive=True))
    if mp3_files:
        print(f"\n📁 产出文件 ({len(mp3_files)} 个):")
        for f in mp3_files:
            size_mb = os.path.getsize(f) / (1024 * 1024)
            print(f"   🎵 {os.path.basename(f)} ({size_mb:.1f}MB)")


if __name__ == "__main__":
    main()

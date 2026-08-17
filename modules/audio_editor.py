"""
模块5：音频拼接与导出
使用pydub将碎片音频按剧本顺序拼接，插入停顿静音，导出为MP3
"""

import os
from typing import List, Dict
from pydub import AudioSegment


class AudioEditor:
    """
    音频后期编辑器

    - 按剧本顺序拼接wav片段
    - 根据上下文场景类型插入不同时长的静音
    - 导出为MP3格式
    - 同步生成剧本文本文件
    """

    def __init__(self, config: Dict):
        """
        参数:
            config: 来自config.yaml的audio配置段
        """
        silence_config = config.get("silence", {})
        self.silence_rules = {
            "narration_to_narration": silence_config.get("narration_to_narration", 200),
            "narration_to_dialogue": silence_config.get("narration_to_dialogue", 500),
            "dialogue_to_narration": silence_config.get("dialogue_to_narration", 500),
            "dialogue_to_dialogue_diff": silence_config.get("dialogue_to_dialogue_diff", 300),
            "dialogue_to_dialogue_same": silence_config.get("dialogue_to_dialogue_same", 150),
            "chapter_start": silence_config.get("chapter_start", 1000),
            "chapter_end": silence_config.get("chapter_end", 1500),
        }
        self.output_format = config.get("output_format", "mp3")
        self.output_bitrate = config.get("output_bitrate", "128k")
        self.target_sample_rate = config.get("target_sample_rate", 44100)

    def _get_silence_duration(
        self, prev_line: Dict, curr_line: Dict
    ) -> int:
        """
        根据前后两行的类型和角色，决定插入多少毫秒静音

        返回: 静音毫秒数
        """
        prev_type = prev_line.get("type", "旁白")
        curr_type = curr_line.get("type", "旁白")
        prev_speaker = prev_line.get("speaker", "旁白")
        curr_speaker = curr_line.get("speaker", "旁白")

        base_silence = self.silence_rules["narration_to_narration"]
        if prev_type == "旁白" and curr_type == "旁白":
            base_silence = self.silence_rules["narration_to_narration"]
        elif prev_type == "旁白" and curr_type == "对话":
            base_silence = self.silence_rules["narration_to_dialogue"]
        elif prev_type == "对话" and curr_type == "旁白":
            base_silence = self.silence_rules["dialogue_to_narration"]
        elif prev_type == "对话" and curr_type == "对话":
            if prev_speaker == curr_speaker:
                base_silence = self.silence_rules["dialogue_to_dialogue_same"]
            else:
                base_silence = self.silence_rules["dialogue_to_dialogue_diff"]

        # 如果上一句是疑问句，增加额外停顿（例如增加 500ms）
        prev_text = prev_line.get("text", "").strip()
        if "？" in prev_text[-3:] or "?" in prev_text[-3:]:
            base_silence += 500  # 遇到问号额外停顿半秒

        return base_silence

    def assemble_chapter(
        self,
        synthesis_results: List[Dict],
        chapter_dir: str,
        chapter_num: int,
        chapter_title: str,
        output_dir: str = "output",
    ) -> str:
        """
        将一章的所有音频片段拼接并导出

        参数:
            synthesis_results: synthesize_chapter的返回值
            chapter_dir: wav片段所在目录
            chapter_num: 章节编号
            chapter_title: 章节标题
            output_dir: MP3输出目录

        返回:
            输出文件路径
        """
        os.makedirs(output_dir, exist_ok=True)

        # 过滤出成功合成的片段
        valid_results = [r for r in synthesis_results if r.get("success", False)]

        if not valid_results:
            print(f"  ⚠️ 第{chapter_num}章没有可用的音频片段，跳过")
            return ""

        print(f"  🎬 正在拼接第{chapter_num}章（{len(valid_results)}个片段）...")

        # 开始拼接
        combined = AudioSegment.silent(
            duration=self.silence_rules["chapter_start"],
            frame_rate=self.target_sample_rate,
        )

        for i, result in enumerate(valid_results):
            audio_path = os.path.join(chapter_dir, result["audio_file"])

            if not os.path.exists(audio_path):
                print(f"    ⚠️ 音频文件不存在: {audio_path}")
                continue

            try:
                # 加载wav片段
                segment = AudioSegment.from_wav(audio_path)

                # 统一采样率
                if segment.frame_rate != self.target_sample_rate:
                    segment = segment.set_frame_rate(self.target_sample_rate)

                # 如果不是第一个片段，插入静音
                if i > 0:
                    prev_result = valid_results[i - 1]
                    silence_ms = self._get_silence_duration(prev_result, result)
                    silence = AudioSegment.silent(
                        duration=silence_ms,
                        frame_rate=self.target_sample_rate,
                    )
                    combined += silence

                combined += segment

            except Exception as e:
                print(f"    ❌ 加载音频失败: {result['audio_file']} - {e}")
                continue

        # 添加章节结束静音
        combined += AudioSegment.silent(
            duration=self.silence_rules["chapter_end"],
            frame_rate=self.target_sample_rate,
        )

        # 导出MP3
        output_filename = f"第{chapter_num}章.{self.output_format}"
        output_path = os.path.join(output_dir, output_filename)

        combined.export(
            output_path,
            format=self.output_format,
            bitrate=self.output_bitrate,
        )

        duration_sec = len(combined) / 1000
        duration_min = duration_sec / 60
        file_size_mb = os.path.getsize(output_path) / (1024 * 1024)

        print(
            f"  ✅ 导出: {output_filename} "
            f"({duration_min:.1f}分钟, {file_size_mb:.1f}MB)"
        )

        # 同步生成剧本文本
        self._export_script_text(
            valid_results, chapter_num, chapter_title, output_dir
        )
        
        return output_path
    def _export_script_text(
        self,
        results: List[Dict],
        chapter_num: int,
        chapter_title: str,
        output_dir: str,
    ):
        """
        导出配套的剧本文本文件，便于校对
        """
        script_path = os.path.join(output_dir, f"第{chapter_num}章_script.txt")

        with open(script_path, "w", encoding="utf-8") as f:
            f.write(f"{'='*50}\n")
            f.write(f"{chapter_title}\n")
            f.write(f"{'='*50}\n\n")

            for r in results:
                if r["type"] == "旁白":
                    f.write(f"【旁白】{r['text']}\n\n")
                else:
                    f.write(f"【{r['speaker']}】{r['text']}\n\n")

    def assemble_novel(self, novel_name: str, chapter_files: list[str], output_dir: str):
        """将一本书的所有章节合并为一个大的音频文件"""
        if not chapter_files:
            return

        print(f"\n🎧 开始合成全书音频: {novel_name}.{self.output_format}")
        print(f"   共 {len(chapter_files)} 个章节")

        try:
            from pydub import AudioSegment
            combined = AudioSegment.empty()
            
            for file_path in sorted(chapter_files):
                if os.path.exists(file_path):
                    print(f"    - 正在拼接: {os.path.basename(file_path)}")
                    segment = AudioSegment.from_file(file_path)
                    combined += segment
            
            output_filename = f"{novel_name}_完整版.{self.output_format}"
            output_path = os.path.join(output_dir, output_filename)
            
            print("   正在导出大文件，这可能需要一些时间...")
            combined.export(
                output_path,
                format=self.output_format,
                bitrate=self.output_bitrate,
            )
            
            duration_sec = len(combined) / 1000
            duration_min = duration_sec / 60
            file_size_mb = os.path.getsize(output_path) / (1024 * 1024)

            print(f"  ✅ 全书导出成功: {output_filename} ({duration_min:.1f}分钟, {file_size_mb:.1f}MB)")
            return output_path
        except Exception as e:
            print(f"  ❌ 合成全书音频失败: {e}")
            return None

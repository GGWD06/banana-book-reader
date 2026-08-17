"""
测试声音脚本
用于快速测试当前 config.yaml 中配置的 GPT-SoVITS API 声音效果。
"""

import os
import yaml
from modules.tts_engine import TTSEngine

def test_voice():
    print("=" * 50)
    print("🎙️ 说书人生产线 - 声音测试 (GPT-SoVITS)")
    print("=" * 50)

    # 1. 读取配置
    try:
        with open("config.yaml", "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
    except Exception as e:
        print(f"❌ 无法读取 config.yaml: {e}")
        return

    tts_config = config.get("tts", {})
    api_url = tts_config.get("api_url", "未配置")
    ref_audio_path = tts_config.get("ref_audio_path", "未配置")
    
    print(f"🔗 当前配置的 API 地址: {api_url}")
    print(f"🎧 当前参考音频路径: {ref_audio_path}")

    # 2. 初始化引擎
    engine = TTSEngine(**tts_config)
    engine.initialize()
    
    if not engine.is_ready:
        print("\n⚠️ 无法进行语音测试。请先在 config.yaml 中填写 ref_audio_path 和 prompt_text。")
        return

    # 3. 测试文本
    test_text = "这是一段测试音频。大江东去，浪淘尽，千古风流人物。你觉得我现在的克隆声音，讲起故事来感觉如何呢？"
    output_path = "test_voice.wav"

    # 先删除旧的测试音频（如果存在）
    if os.path.exists(output_path):
        os.remove(output_path)

    print(f"\n🗣️ 正在通过 API 请求生成测试音频 (内容: {test_text[:15]}...)")
    
    # 4. 生成音频
    success = engine.synthesize_line(test_text, output_path)
    
    if success and os.path.exists(output_path):
        print(f"\n✅ 测试音频生成成功！")
        print(f"🎵 请在文件夹中双击播放: {os.path.abspath(output_path)}")
        print(f"💡 如果想换个声音，只需要在硬盘上替换那段参考音频文件，或者在 config.yaml 里换一个新的路径即可。")
    else:
        print("\n❌ 测试音频生成失败。请检查 GPT-SoVITS 终端黑框里是否有报错信息。")

if __name__ == "__main__":
    test_voice()

"""
模块4：TTS引擎 (基于 GPT-SoVITS API)
"""

import os
import requests
from typing import List, Dict
from tqdm import tqdm


class TTSEngine:
    """
    GPT-SoVITS 引擎封装 (API 模式)
    - 不在本地加载模型，而是向运行中的 GPT-SoVITS 服务发送请求
    - 断点续传：已存在的音频片段自动跳过
    """

    def __init__(self, **tts_config):
        self.api_url = tts_config.get("api_url", "http://127.0.0.1:9880")
        
        # 确保 api_url 以 / 结尾或者包含正确的 endpoint，这里简单处理
        if self.api_url.endswith("/"):
            self.api_url = self.api_url[:-1]
            
        self.ref_audio_path = tts_config.get("ref_audio_path", "")
        self.prompt_text = tts_config.get("prompt_text", "")
        self.prompt_lang = tts_config.get("prompt_lang", "zh")
        self.text_lang = tts_config.get("text_lang", "zh")
        
        # --- 推理进阶参数 ---
        self.top_p = tts_config.get("top_p", 1.0)
        self.temperature = tts_config.get("temperature", 1.0)
        self.speed_factor = tts_config.get("speed_factor", 1.0)
        
        # 如果用户暂未填写参考音频，给出警告但允许初始化
        self.is_ready = True
        if not self.ref_audio_path or not self.prompt_text:
            self.is_ready = False

    def initialize(self):
        """
        验证API是否联通
        """
        print(f"  🔊 正在连接 GPT-SoVITS API ({self.api_url})...")
        try:
            # 发送一个空请求测试连通性
            requests.get(self.api_url, timeout=3)
            print("  ✅ GPT-SoVITS API 连接成功！")
        except requests.exceptions.RequestException:
            print("  ⚠️ 警告: 无法连接到 GPT-SoVITS API。请确保您已开启了 API 服务。")
            # 不阻断，因为可能用户只是运行别的测试

        if not self.is_ready:
            print("  ⚠️ 警告: config.yaml 中尚未配置 ref_audio_path 或 prompt_text，无法进行语音克隆合成！")

    def synthesize_line(
        self,
        text: str,
        output_path: str,
    ) -> bool:
        
        if not self.is_ready:
            print(f"    ❌ 缺少参考音频配置，无法合成: {text[:30]}...")
            return False

        if os.path.exists(output_path):
            return True

        try:
            # 构造请求参数，主流的 GPT-SoVITS API 接受这些参数
            params = {
                "text": text,
                "text_lang": self.text_lang,
                "ref_audio_path": self.ref_audio_path,
                "prompt_lang": self.prompt_lang,
                "prompt_text": self.prompt_text,
                "top_p": self.top_p,
                "temperature": self.temperature,
                "speed_factor": self.speed_factor,
                # 根据不同版本的 API，有时还需要传 text_split_method 等，这里用默认
            }
            
            # 部分API端点是 /tts，部分是 /
            # 兼容性处理：如果原 api_url 没指定路径，我们可以尝试追加
            target_url = self.api_url
            if not target_url.endswith("/tts") and not target_url.endswith("/"):
                # 如果没有额外路径，可以保守不用加，大部分基于 FastAPI 的默认路由就是根路径
                pass 

            res = requests.get(target_url, params=params, timeout=120)
            
            if res.status_code == 200:
                # 返回的内容即为 wav 二进制数据
                dirname = os.path.dirname(output_path)
                if dirname:
                    os.makedirs(dirname, exist_ok=True)
                    
                with open(output_path, "wb") as f:
                    f.write(res.content)
                return True
            else:
                print(f"    ❌ API 返回错误码 {res.status_code}: {res.text[:100]}")
                return False

        except Exception as e:
            print(f"    ❌ 合成请求失败: {text[:30]}... - {e}")
            return False

    def synthesize_chapter(
        self,
        script_lines: List[Dict],
        voice_map: Dict[str, int],
        chapter_dir: str,
    ) -> List[Dict]:
        """
        批量合成一章的所有台词
        """
        os.makedirs(chapter_dir, exist_ok=True)
        results = []

        existing = sum(
            1
            for i in range(len(script_lines))
            if os.path.exists(os.path.join(chapter_dir, f"line_{i:04d}.wav"))
        )

        if existing > 0:
            print(f"  ⏩ 跳过已合成的 {existing}/{len(script_lines)} 条")

        desc = f"调用 API 合成语音"
        for i, line in enumerate(tqdm(script_lines, desc=desc, unit="句")):
            audio_filename = f"line_{i:04d}.wav"
            audio_path = os.path.join(chapter_dir, audio_filename)

            # 发送 API 请求
            success = self.synthesize_line(
                text=line["text"],
                output_path=audio_path,
            )

            results.append(
                {
                    "index": i,
                    "type": line.get("type", "旁白"),
                    "speaker": line.get("speaker", "说书人"),
                    "text": line["text"],
                    "audio_file": audio_filename,
                    "success": success,
                }
            )

        success_count = sum(1 for r in results if r["success"])
        print(f"  ✅ 语音合成完毕: {success_count}/{len(results)} 句成功")

        return results

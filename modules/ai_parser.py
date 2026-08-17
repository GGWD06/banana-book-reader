"""
模块2：文本智能解析 (云端大模型模式)
调用云端 LLM，将生肉小说转化为带有角色标注、文本修正的 JSON 剧本。
"""

import json
import os
import re
from typing import List, Dict
from dotenv import load_dotenv
from openai import OpenAI

# 向上两级目录寻找 .env 文件
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), '.env')
load_dotenv(env_path)

PROVIDER_MAP = {
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_env": "OPENROUTER_API_KEY",
        "default_model": "qwen/qwen-2.5-72b-instruct"
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "default_model": "llama-3.3-70b-versatile"
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_env": "GEMINI_API_KEY",
        "default_model": "gemini-1.5-pro-latest"
    },
    "nvidia": {
        "base_url": "https://integrate.api.nvidia.com/v1",
        "key_env": "NVIDIA_API_KEYS", # NVIDIA_API_KEYS 中可能包含多个，默认取第一个或者整体
        "default_model": "meta/llama-3.1-70b-instruct"
    },
    "cerebras": {
        "base_url": "https://api.cerebras.ai/v1",
        "key_env": "CEREBRAS_API_KEY",
        "default_model": "gpt-oss-120b"
    },
    "zhipu": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "key_env": "ZHIPU_API_KEY",
        "default_model": "glm-4"
    },
    "modelscope": {
        "base_url": "https://api-inference.modelscope.cn/v1",
        "key_env": "MODELSCOPE_API_KEY",
        "default_model": "qwen/Qwen2.5-72B-Instruct"
    },
    "cloudflare": {
        "key_env": "CLOUDFLARE_API_KEY",
        "default_model": "@cf/meta/llama-3.1-8b-instruct-fp8"
    }
}

class AIParser:
    def __init__(self, **llm_config):
        self.provider = llm_config.get("provider", "openrouter").lower()
        self.model = llm_config.get("model", "qwen/qwen-2.5-72b-instruct")
        self.temperature = llm_config.get("temperature", 0.1)
        self.enable = llm_config.get("enable", True)

        if not self.enable:
            return

        self.clients = []

        # 1. 优先添加主提供商
        primary_info = PROVIDER_MAP.get(self.provider)
        if primary_info:
            api_key = os.environ.get(primary_info["key_env"])
            if api_key:
                if "," in api_key:
                    api_key = api_key.split(",")[0].strip()
                if api_key.strip():
                    base_url = primary_info.get("base_url")
                    if self.provider == "cloudflare":
                        cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
                        if cf_account:
                            base_url = f"https://api.cloudflare.com/client/v4/accounts/{cf_account}/ai/v1"
                    
                    if base_url:
                        self.clients.append({
                            "provider": self.provider,
                            "model": self.model,
                            "client": OpenAI(base_url=base_url, api_key=api_key.strip())
                        })
        else:
            print(f"⚠️ 未知的 LLM Provider: {self.provider}，将尝试使用其他已配置的 API")

        # 2. 添加其他配置了密钥的提供商作为备用
        for prov_name, info in PROVIDER_MAP.items():
            if prov_name == self.provider:
                continue
            api_key = os.environ.get(info["key_env"])
            if api_key:
                if "," in api_key:
                    api_key = api_key.split(",")[0].strip()
                if api_key.strip():
                    base_url = info.get("base_url")
                    if prov_name == "cloudflare":
                        cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
                        if not cf_account:
                            continue
                        base_url = f"https://api.cloudflare.com/client/v4/accounts/{cf_account}/ai/v1"
                    
                    if base_url:
                        self.clients.append({
                            "provider": prov_name,
                            "model": info.get("default_model", "gpt-3.5-turbo"),
                            "client": OpenAI(base_url=base_url, api_key=api_key.strip())
                        })

        if not self.clients:
            print("⚠️ 未找到任何有效的 LLM API Key，将全程使用传统正则拆分。")
            self.enable = False

    def parse_chunk(self, text: str, previous_context: str = "") -> List[Dict]:
        """
        调用大模型解析单个文本块，要求返回严格的 JSON 数组。
        previous_context: 上一个文本块的结尾部分，用于保持人物对话的连贯性
        """
        if not self.enable:
            # 降级：如果未开启大模型，则执行普通正则分行
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            return [{"type": "对话" if re.search(r'[「」“”『』"\'\']', line) else "旁白", "speaker": "说书人", "text": line} for line in lines]

        sys_prompt = (
            "你是一个专业的广播剧文本解析专家。你的任务是将传入的小说段落解析为结构化的剧本数组。\n"
            "要求：\n"
            "1. 严格按照JSON数组格式输出。\n"
            "2. 不要遗漏任何一句话。对于包含错别字、漏标点的地方，请顺手修正，以保证 TTS 朗读通顺。\n"
            "3. 剔除“本章完”、“加入群聊”等与剧情无关的废话。\n"
            "4. 输出格式示范：\n"
            "[\n"
            '  {"type": "旁白", "speaker": "旁白", "text": "雷米利亚看着眼前的报告，眉头紧锁。"},\n'
            '  {"type": "对话", "speaker": "雷米利亚", "text": "这到底是怎么回事？"}\n'
            "]\n"
            "注意：只需输出 JSON 数组，不需要任何多余的解释、Markdown 代码块符号等（不要带有 ```json 的包裹）。"
        )
        
        user_prompt = f"请解析以下文本，直接返回合法的 JSON 数组：\n\n【本段文本】：\n{text}"
        if previous_context:
            user_prompt = f"【上文回顾 (仅供参考，无需输出)】：\n{previous_context}\n\n" + user_prompt

        for client_info in self.clients:
            provider_name = client_info["provider"]
            model_name = client_info["model"]
            client = client_info["client"]

            try:
                response = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=self.temperature,
                    timeout=60, # 添加 60 秒超时防止卡死
                )
                
                if getattr(response, "choices", None) is None or len(response.choices) == 0:
                    raise ValueError(f"API 拒绝返回内容或返回为空: {response}")
                    
                content = response.choices[0].message.content
                if content is None:
                    raise ValueError(f"大模型返回了空字符串 (可能被内容审查过滤)")
                    
                content = content.strip()
                
                # 清理可能的 markdown 包裹
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                
                parsed_data = json.loads(content.strip())
                
                # 虽然提取了说话人，但目前统一用单人音色播报，如果未来要多播，可以直接用这个 speaker
                return parsed_data

            except Exception as e:
                print(f"  ❌ [{provider_name.upper()} API] 大模型解析失败: {e}")
                print(f"  ⚠️ 尝试切换到下一个备用 API...")
                continue
                
        print("  ❌ 所有配置的 API 均请求失败，自动降级为传统正则拆分...")
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        return [{"type": "对话" if re.search(r'[「」“”『』"\'\']', line) else "旁白", "speaker": "说书人", "text": line} for line in lines]

def parse_chapter(
    chapter: Dict,
    llm_config: Dict,
    cache_dir: str = None,
) -> List[Dict]:
    """
    解析整个章节（包含缓存机制）
    """
    ch_num = chapter["chapter_num"]
    cache_file = None

    if cache_dir:
        cache_file = os.path.join(cache_dir, f"ai_script_ch{ch_num:03d}.json")
        if os.path.exists(cache_file):
            print(f"  ⏩ 发现 AI 剧本缓存 {os.path.basename(cache_file)}，直接读取")
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print("  ⚠️ 缓存文件损坏，重新解析")

    all_script_lines = []
    chunks = chapter["chunks"]
    total_chunks = len(chunks)

    parser = AIParser(**llm_config)
    print(f"  🤖 第{ch_num}章：开始大模型解析 [当前使用平台: {parser.provider.upper()}]（{total_chunks}个文本块）...")
    previous_context = ""

    for i, chunk in enumerate(chunks):
        print(f"    - 正在请求大模型解析第 {i+1}/{total_chunks} 块...")
        lines = parser.parse_chunk(text=chunk, previous_context=previous_context)
        
        if lines:
            all_script_lines.extend(lines)
            # 截取最后 3 句话作为下一个 chunk 的上文回顾
            last_lines = lines[-3:] if len(lines) >= 3 else lines
            previous_context = "\n".join([f"{l['speaker']}: {l['text']}" for l in last_lines])
        else:
            previous_context = ""

    if cache_file and all_script_lines:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(all_script_lines, f, ensure_ascii=False, indent=2)

    return all_script_lines

def extract_all_speakers(script_lines: List[Dict]) -> List[str]:
    """提取所有的说话人"""
    speakers = set()
    for line in script_lines:
        speakers.add(line.get("speaker", "说书人"))
    return list(speakers)

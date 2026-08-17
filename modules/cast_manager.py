"""
模块3：说书人配置（原演员库管理）
简化为仅提供说书人的固定配置。
"""

from typing import Dict, List


class CastManager:
    """
    极简的说书人配置管理器
    """

    def __init__(self, config: Dict, characters_file: str = "characters.json"):
        # 读取配置中的固定seed，默认为2222
        tts_config = config.get("tts", {})
        self.voice_seed = tts_config.get("voice_seed", 2222)

    def assign_voices(
        self, script_lines: List[Dict], major_threshold: int = 5
    ) -> Dict[str, int]:
        """
        统一分配给指定的voice_seed
        """
        # 返回角色名→seed映射
        return {"说书人": self.voice_seed}

    def get_summary(self) -> str:
        """返回摘要信息"""
        return f"🎭 当前模式: 单人说书人\n  声音Seed → {self.voice_seed}"

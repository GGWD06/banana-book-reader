"""
测试大模型解析脚本
"""
import yaml
import json
from modules.ai_parser import AIParser

def test_ai_parser():
    print("=" * 50)
    print("🤖 说书人生产线 - 云端大模型解析测试")
    print("=" * 50)

    # 读取配置
    with open("config.yaml", "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    
    llm_config = config.get("llm", {})
    if not llm_config.get("enable"):
        print("❌ config.yaml 中 LLM 尚未启用 (enable: false)")
        return
        
    print(f"🔗 正在使用 Provider: {llm_config.get('provider')}")
    print(f"🧠 模型: {llm_config.get('model')}")
    
    try:
        parser = AIParser(**llm_config)
    except Exception as e:
        print(f"❌ 初始化解析器失败: {e}")
        return

    test_text = (
        "「喂，你这小子到底想干什么？」满脸横肉的壮汉一把揪住了少年的衣领。\n"
        "少年没有挣扎，只是冷冷地盯着他，那眼神如同看死人一般，『把你的脏手，拿开。』\n"
        "周围的空气似乎瞬间降到了冰点。---本章完---"
    )

    print("\n📝 原始输入文本：")
    print(test_text)
    
    print("\n⏳ 正在请求大模型解析，请稍候...")
    results = parser.parse_chunk(test_text)

    print("\n✅ 解析完成，输出剧本 JSON：")
    print(json.dumps(results, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    test_ai_parser()

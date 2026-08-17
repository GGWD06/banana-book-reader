"""
模块2：文本解析 (说书人模式)
纯代码切分，保留原文所有信息，去除LLM依赖，全部标记为说书人。
"""

import json
import os
import re
from typing import List, Dict


def parse_chapter(
    chapter: Dict,
    model: str = None,
    temperature: float = 0,
    max_retries: int = 0,
    cache_dir: str = None,
) -> List[Dict]:
    """
    解析整个章节（包含缓存机制）
    """
    ch_num = chapter["chapter_num"]
    cache_file = None

    if cache_dir:
        cache_file = os.path.join(cache_dir, f"script_ch{ch_num:03d}.json")
        if os.path.exists(cache_file):
            print(f"  ⏩ 发现剧本缓存 {os.path.basename(cache_file)}，直接读取")
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print("  ⚠️ 缓存文件损坏，重新解析")

    all_script_lines = []
    chunks = chapter["chunks"]
    total_chunks = len(chunks)

    print(f"  🤖 第{ch_num}章：开始文本分行解析（{total_chunks}个文本块）...")

    for i, chunk in enumerate(chunks):
        lines = parse_chunk(text=chunk)
        all_script_lines.extend(lines)

    if cache_file and all_script_lines:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(all_script_lines, f, ensure_ascii=False, indent=2)

    return all_script_lines


def parse_chunk(text: str) -> List[Dict]:
    """
    逐行切分确保不丢字。
    全部指派给 "说书人"。带引号的视为对话，否则视为旁白（仅用于节奏区分）。
    返回: [{"type": "旁白/对话", "speaker": "说书人", "text": "内容"}]
    """
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    if not lines:
        return []

    results = []
    for line in lines:
        if re.search(r'[「」“”『』"\'\']', line):
            results.append({"type": "对话", "speaker": "说书人", "text": line})
        else:
            results.append({"type": "旁白", "speaker": "说书人", "text": line})

    return results


def extract_all_speakers(script_lines: List[Dict]) -> List[str]:
    """对于说书人模式，只返回固定角色"""
    return ["说书人"]

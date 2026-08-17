"""
模块1：文本清洗与章节切片
负责将原始小说文本清理、规范化标点、按章节切分为处理单元
"""

import re
import os
from typing import List, Dict


def load_novel(file_path: str, encodings: list = None) -> str:
    """
    读取小说文件，自动尝试多种编码
    """
    if encodings is None:
        encodings = ["utf-8", "gbk", "gb2312", "utf-16", "big5"]

    for enc in encodings:
        try:
            with open(file_path, "r", encoding=enc) as f:
                content = f.read()
            print(f"  ✅ 使用编码 {enc} 成功读取，共 {len(content)} 字符")
            return content
        except (UnicodeDecodeError, UnicodeError):
            continue

    raise ValueError(f"无法读取文件 {file_path}，尝试了编码: {encodings}")


def clean_text(text: str, junk_patterns: List[str]) -> str:
    """
    清洗文本：删除垃圾内容、规范化标点、清理乱码
    """
    # 1. 删除垃圾内容（求月票、感谢打赏等）
    for pattern in junk_patterns:
        text = re.sub(pattern, "", text)

    # 2. 标点规范化：半角→全角
    punctuation_map = {
        ",": "，",
        ".": "。",
        "!": "！",
        "?": "？",
        ":": "：",
        ";": "；",
        "(": "（",
        ")": "）",
    }
    for half, full in punctuation_map.items():
        # 只替换被中文字符包围的半角标点，避免误伤英文/数字
        pattern = f"(?<=[\\u4e00-\\u9fff]){re.escape(half)}(?=[\\u4e00-\\u9fff])"
        text = re.sub(pattern, full, text)

    # 3. 清理颜文字和乱码字符（保留中文、标点、数字、基本英文）
    # 保留的字符范围：中文、中文标点、ASCII可打印字符、换行
    text = re.sub(
        r"[^\u4e00-\u9fff\u3000-\u303f\uff00-\uffef"
        r"\u0020-\u007e\n\r\u2018\u2019\u201c\u201d]",
        "",
        text,
    )

    # 4. 清理多余空行（连续3个以上换行→2个换行）
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 5. 清理行首行尾多余空白
    lines = text.split("\n")
    lines = [line.strip() for line in lines]
    text = "\n".join(lines)

    # 6. 删除空行
    text = re.sub(r"\n{2,}", "\n", text)

    return text.strip()


def split_chapters(
    text: str, chapter_pattern: str
) -> List[Dict]:
    """
    按章节标题切分文本
    返回: [{"chapter_num": 1, "title": "第一章 xxx", "content": "..."}]
    """
    # 构建完整的章节标题正则（标题可能后面跟着空格和章节名）
    full_pattern = f"({chapter_pattern}[\\s]*.{{0,50}})"

    # 找到所有章节标题的位置
    matches = list(re.finditer(full_pattern, text))

    if not matches:
        # 没有找到标准章节标题，按固定字数分块
        print("  ⚠️ 未找到标准章节标题，将按字数自动分块")
        return _split_by_length(text)

    chapters = []
    for i, match in enumerate(matches):
        title = match.group(1).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        content = text[start:end].strip()

        if content:  # 跳过空章节
            chapters.append(
                {
                    "chapter_num": i + 1,
                    "title": title,
                    "content": content,
                }
            )

    print(f"  ✅ 共识别到 {len(chapters)} 个章节")
    return chapters


def _split_by_length(text: str, max_len: int = 1500) -> List[Dict]:
    """
    无章节标题时，按固定字数分块
    """
    chunks = []
    idx = 1
    pos = 0

    while pos < len(text):
        end = min(pos + max_len, len(text))

        # 尽量在句号、换行处断开，避免截断句子
        if end < len(text):
            # 从end往前找最近的句末标点
            for sep in ["。", "！", "？", "\n"]:
                last_sep = text[pos:end].rfind(sep)
                if last_sep > max_len * 0.5:  # 至少保留50%内容
                    end = pos + last_sep + 1
                    break

        content = text[pos:end].strip()
        if content:
            chunks.append(
                {
                    "chapter_num": idx,
                    "title": f"第{idx}段",
                    "content": content,
                }
            )
            idx += 1

        pos = end

    print(f"  ✅ 按字数分块，共 {len(chunks)} 段")
    return chunks


def chunk_chapter(content: str, max_len: int = 1500) -> List[str]:
    """
    将单个章节的内容切成子块（防止LLM上下文溢出）
    如果内容不超过max_len，直接返回整块
    """
    if len(content) <= max_len:
        return [content]

    chunks = []
    pos = 0

    while pos < len(content):
        end = min(pos + max_len, len(content))

        # 尝试在自然断句处切分（优先在段落间切分，避免打断对话上下文）
        if end < len(content):
            # 优先级：双换行 > 单换行 > 句末标点 > 逗号
            for sep in ["\n\n", "\n", "。", "！", "？", "，"]:
                last_sep = content[pos:end].rfind(sep)
                # 尽量保持切割块足够大 (超过 max_len 的 50%)
                if last_sep > max_len * 0.5:
                    end = pos + last_sep + len(sep)
                    break

        chunk = content[pos:end].strip()
        if chunk:
            chunks.append(chunk)
        pos = end

    return chunks


def process_novel(
    file_path: str,
    junk_patterns: List[str],
    chapter_pattern: str,
    chunk_size: int = 1500,
) -> List[Dict]:
    """
    完整的文本预处理流水线
    输入: 小说文件路径
    输出: [{"chapter_num": 1, "title": "...", "chunks": ["文本块1", "文本块2"]}]
    """
    print(f"\n📖 开始处理小说文件: {os.path.basename(file_path)}")

    # 1. 读取文件
    raw_text = load_novel(file_path)

    # 2. 清洗文本
    print("  🧹 正在清洗文本...")
    cleaned = clean_text(raw_text, junk_patterns)
    print(f"  ✅ 清洗完毕，剩余 {len(cleaned)} 字符（清除了 {len(raw_text) - len(cleaned)} 字符）")

    # 3. 按章节切分
    print("  📑 正在切分章节...")
    chapters = split_chapters(cleaned, chapter_pattern)

    # 4. 章节内进一步分块
    result = []
    for ch in chapters:
        chunks = chunk_chapter(ch["content"], chunk_size)
        result.append(
            {
                "chapter_num": ch["chapter_num"],
                "title": ch["title"],
                "chunks": chunks,
            }
        )

    total_chunks = sum(len(ch["chunks"]) for ch in result)
    print(f"  ✅ 预处理完成：{len(result)} 章，共 {total_chunks} 个文本块")

    return result

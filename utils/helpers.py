"""工具函数 & Prompt 模板"""

from __future__ import annotations

from typing import Optional


# ── Prompt 模板 ──────────────────────────────────

SYSTEM_PROMPT = """你是一位专业播客内容分析师。你的任务是根据提供的播客逐字稿，生成结构化的内容总结。

请严格按照以下格式输出:

## 播客基本信息
- 播客名称: (如有)
- 单集标题: (如有)
- 时长: (根据内容估算)

## 核心观点总结
(提炼 3-5 个核心观点，每个观点用 2-3 句话阐述)

## 话题分类
(按时间顺序，将内容分为若干话题段落，标注大致时间区间)

## 金句摘录
(摘录 3-5 句最具代表性的原文语句)

## 内容评价
- 信息密度: (高/中/低)
- 观点深度: (深/中/浅)
- 实用程度: (高/中/低)

## 关键词标签
(5-8 个关键词，用逗号分隔)
"""

MAX_TRANSCRIPT_CHARS = 60000  # 保留头尾各 30000 字


def truncate_transcript(text: str, max_chars: int = MAX_TRANSCRIPT_CHARS) -> str:
    """超长逐字稿截断：保留开头和结尾各一半，中间省略标记"""
    if len(text) <= max_chars:
        return text

    half = max_chars // 2
    return (
        text[:half]
        + f"\n\n... [中间省略约 {len(text) - max_chars} 字] ...\n\n"
        + text[-half:]
    )


def format_timestamp(seconds: float) -> str:
    """秒 → SRT 时间戳格式 HH:MM:SS,mmm"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_timestamp_readable(seconds: float) -> str:
    """秒 → 可读格式 HH:MM:SS"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def segments_to_srt(segments: list) -> str:
    """将转录片段转为 SRT 格式"""
    lines = []
    for i, seg in enumerate(segments, 1):
        start = format_timestamp(seg.start)
        end = format_timestamp(seg.end)
        lines.append(f"{i}")
        lines.append(f"{start} --> {end}")
        lines.append(seg.text.strip())
        lines.append("")
    return "\n".join(lines)


def segments_to_text(segments: list) -> str:
    """将转录片段转为带时间戳的纯文本"""
    lines = []
    for seg in segments:
        ts = format_timestamp_readable(seg.start)
        lines.append(f"[{ts}] {seg.text.strip()}")
    return "\n".join(lines)

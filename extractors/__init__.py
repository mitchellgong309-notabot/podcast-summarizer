"""提取器注册 & 调度"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base import BaseExtractor, EpisodeInfo

# ── 延迟导入，避免循环依赖 ────────────────────────


def _get_extractors() -> list["BaseExtractor"]:
    from .xiaoyuzhou import XiaoYuZhouExtractor
    from .youtube import YouTubeExtractor
    from .apple_podcasts import ApplePodcastsExtractor
    from .generic import GenericExtractor

    return [
        XiaoYuZhouExtractor(),
        YouTubeExtractor(),
        ApplePodcastsExtractor(),
        GenericExtractor(),
    ]


def extract_audio(url: str, output_dir: str | Path = "downloads") -> "EpisodeInfo":
    """遍历提取器列表，找到能处理该 URL 的提取器并执行"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for extractor in _get_extractors():
        if extractor.can_handle(url):
            return extractor.extract(url, output_dir)

    raise ValueError(f"无法识别的链接格式: {url}")

"""兜底提取器 — 直链音频下载"""

from __future__ import annotations

import re
from pathlib import Path

from .base import BaseExtractor, EpisodeInfo


class GenericExtractor(BaseExtractor):
    """兜底提取器，支持直链音频 URL (.mp3, .m4a, .wav, .ogg, .aac, .opus)"""

    _AUDIO_PATTERN = re.compile(
        r"\.(mp3|m4a|wav|ogg|aac|opus|flac|wma)(\?|$)", re.IGNORECASE
    )

    def can_handle(self, url: str) -> bool:
        return bool(self._AUDIO_PATTERN.search(url))

    def extract(self, url: str, output_dir: str | Path) -> EpisodeInfo:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 从 URL 提取文件名
        filename = self._extract_filename(url)
        save_path = output_dir / filename

        self.download_file(url, save_path)

        return EpisodeInfo(
            title=filename,
            audio_url=url,
            audio_local_path=str(save_path),
            source_platform="直链",
        )

    @staticmethod
    def _extract_filename(url: str) -> str:
        """从 URL 提取文件名"""
        # 去掉查询参数
        path = url.split("?")[0]
        # 取最后一段
        name = path.rstrip("/").split("/")[-1]
        if not name:
            name = "audio.mp3"
        # 清理非法字符
        name = re.sub(r"[^\w\-.]", "_", name)
        return name

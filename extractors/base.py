"""提取器基类 & 数据模型"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class EpisodeInfo:
    """播客单集信息"""

    title: str = ""
    podcast_name: str = ""
    host: str = ""
    description: str = ""
    publish_date: str = ""  # ISO 格式
    duration_seconds: int = 0
    audio_url: str = ""
    audio_local_path: str = ""
    source_platform: str = ""


class BaseExtractor(ABC):
    """音频提取器抽象基类"""

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """判断是否能处理该 URL"""

    @abstractmethod
    def extract(self, url: str, output_dir: str | Path) -> EpisodeInfo:
        """提取音频及元数据，返回 EpisodeInfo"""

    # ── 公共工具 ──────────────────────────────────
    @staticmethod
    def download_file(url: str, save_path: str | Path, headers: Optional[dict] = None) -> Path:
        """下载文件并显示进度"""
        import requests
        from pathlib import Path

        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        resp = requests.get(url, headers=headers, stream=True, timeout=120)
        resp.raise_for_status()

        total = int(resp.headers.get("content-length", 0))
        downloaded = 0

        with open(save_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
                downloaded += len(chunk)

        return save_path

"""YouTube 音频提取器 — 基于 yt-dlp"""

from __future__ import annotations

import re
from pathlib import Path

from .base import BaseExtractor, EpisodeInfo


class YouTubeExtractor(BaseExtractor):
    _PATTERNS = [
        re.compile(r"(https?://)?(www\.)?youtube\.com/watch\?"),
        re.compile(r"(https?://)?youtu\.be/"),
        re.compile(r"(https?://)?(www\.)?youtube\.com/shorts/"),
        re.compile(r"(https?://)?music\.youtube\.com/watch\?"),
    ]

    def can_handle(self, url: str) -> bool:
        return any(p.match(url) for p in self._PATTERNS)

    def extract(self, url: str, output_dir: str | Path) -> EpisodeInfo:
        import yt_dlp

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        ydl_opts = {
            "format": "bestaudio/best",
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "wav",
                }
            ],
            "outtmpl": str(output_dir / "%(id)s.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        # 找到下载的文件
        audio_path = self._find_audio(output_dir, info["id"])

        return EpisodeInfo(
            title=info.get("title", ""),
            podcast_name=info.get("channel", ""),
            host=info.get("uploader", ""),
            description=info.get("description", ""),
            publish_date=info.get("upload_date", ""),
            duration_seconds=int(info.get("duration", 0) or 0),
            audio_url=url,
            audio_local_path=str(audio_path),
            source_platform="YouTube",
        )

    @staticmethod
    def _find_audio(output_dir: Path, video_id: str) -> Path:
        """查找下载后的音频文件"""
        for ext in ("wav", "mp3", "m4a", "ogg", "opus"):
            p = output_dir / f"{video_id}.{ext}"
            if p.exists():
                return p
        # 兜底: 按修改时间找最新文件
        files = sorted(output_dir.iterdir(), key=lambda f: f.stat().st_mtime, reverse=True)
        if files:
            return files[0]
        raise FileNotFoundError(f"未找到音频文件: {video_id}")

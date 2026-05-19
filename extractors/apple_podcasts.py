"""Apple Podcasts / RSS Feed 提取器"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from .base import BaseExtractor, EpisodeInfo


class ApplePodcastsExtractor(BaseExtractor):
    """Apple Podcasts & RSS Feed 提取器

    支持:
    - Apple Podcasts 链接 → iTunes Lookup API → RSS
    - 直接 RSS feed URL
    """

    _APPLE_PATTERN = re.compile(r"podcasts\.apple\.com")
    _RSS_PATTERN = re.compile(r"\.(xml|rss)(\?|$)", re.IGNORECASE)
    _RSS_CONTENT_PATTERN = re.compile(r"<rss|<feed", re.IGNORECASE)

    def can_handle(self, url: str) -> bool:
        if self._APPLE_PATTERN.search(url):
            return True
        if self._RSS_PATTERN.search(url):
            return True
        # 可能是 RSS 但没有 .xml 后缀
        return False

    def extract(self, url: str, output_dir: str | Path) -> EpisodeInfo:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        if self._APPLE_PATTERN.search(url):
            return self._extract_from_apple(url, output_dir)
        else:
            return self._extract_from_rss(url, output_dir)

    # ── Apple Podcasts ───────────────────────────

    def _extract_from_apple(self, url: str, output_dir: Path) -> EpisodeInfo:
        """通过 iTunes Lookup API 获取 RSS feed URL"""
        import requests

        # 从 Apple URL 提取 podcast ID
        match = re.search(r"/id(\d+)", url)
        if not match:
            raise ValueError(f"无法从 Apple Podcasts 链接提取 ID: {url}")

        podcast_id = match.group(1)

        # iTunes Lookup API
        lookup_url = f"https://itunes.apple.com/lookup?id={podcast_id}&entity=podcast"
        resp = requests.get(lookup_url, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        results = data.get("results", [])
        if not results:
            raise ValueError(f"iTunes Lookup 未找到播客: {podcast_id}")

        feed_url = results[0].get("feedUrl", "")
        if not feed_url:
            raise ValueError(f"未找到 RSS feed URL: {podcast_id}")

        # 如果 URL 包含单集 ID，提取特定单集
        episode_match = re.search(r"i=(\d+)", url)
        if episode_match:
            return self._extract_specific_episode(feed_url, episode_match.group(1), output_dir)

        # 获取最新一集
        return self._extract_latest_episode(feed_url, output_dir)

    # ── RSS Feed ─────────────────────────────────

    def _extract_latest_episode(self, feed_url: str, output_dir: Path) -> EpisodeInfo:
        """从 RSS feed 获取最新一集"""
        import feedparser

        feed = feedparser.parse(feed_url)
        if not feed.entries:
            raise ValueError(f"RSS feed 无内容: {feed_url}")

        entry = feed.entries[0]
        return self._entry_to_episode(entry, feed.feed, output_dir)

    def _extract_specific_episode(self, feed_url: str, episode_id: str, output_dir: Path) -> EpisodeInfo:
        """从 RSS feed 获取特定单集"""
        import feedparser

        feed = feedparser.parse(feed_url)

        for entry in feed.entries:
            # 尝试匹配 episode_id
            entry_id = entry.get("id", "")
            link = entry.get("link", "")
            if episode_id in entry_id or episode_id in link:
                return self._entry_to_episode(entry, feed.feed, output_dir)

        # 未找到特定单集，返回最新一集
        print(f"[Apple Podcasts] 未找到指定单集 {episode_id}，返回最新一集")
        return self._extract_latest_episode(feed_url, output_dir)

    def _entry_to_episode(self, entry, feed_info, output_dir: Path) -> EpisodeInfo:
        """feedparser entry → EpisodeInfo"""
        # 提取音频 URL (enclosure)
        audio_url = ""
        for enclosure in entry.get("enclosures", []):
            if enclosure.get("type", "").startswith("audio/"):
                audio_url = enclosure.get("href", "")
                break

        if not audio_url:
            raise ValueError("RSS entry 中未找到音频 enclosure")

        # 下载音频
        episode_id = entry.get("id", "episode")
        safe_id = re.sub(r"[^\w\-]", "_", str(episode_id))[:50]
        ext = self._guess_ext(audio_url)
        save_path = output_dir / f"{safe_id}{ext}"
        self.download_file(audio_url, save_path)
        save_path = self._convert_to_wav(save_path)

        # 解析时长
        itunes_duration = entry.get("itunes_duration", "0")
        try:
            duration = int(itunes_duration)
        except (ValueError, TypeError):
            duration = 0

        return EpisodeInfo(
            title=entry.get("title", ""),
            podcast_name=feed_info.get("title", ""),
            host=feed_info.get("itunes_author", ""),
            description=entry.get("summary", "") or entry.get("description", ""),
            publish_date=entry.get("published", ""),
            duration_seconds=duration,
            audio_url=audio_url,
            audio_local_path=str(save_path),
            source_platform="Apple Podcasts",
        )

    # ── 工具 ─────────────────────────────────────

    @staticmethod
    def _guess_ext(url: str) -> str:
        for ext in (".mp3", ".m4a", ".wav", ".ogg", ".aac"):
            if ext in url.lower():
                return ext
        return ".mp3"

    @staticmethod
    def _convert_to_wav(audio_path: Path) -> Path:
        """如果非 WAV 格式，转换为 WAV (Whisper 推荐)"""
        if audio_path.suffix.lower() == ".wav":
            return audio_path

        try:
            from faster_whisper import WhisperModel  # noqa: 仅检测 ffmpeg
            import subprocess
            wav_path = audio_path.with_suffix(".wav")
            subprocess.run(
                ["ffmpeg", "-i", str(audio_path), "-ar", "16000", "-ac", "1",
                 "-y", str(wav_path)],
                capture_output=True,
                timeout=300,
            )
            if wav_path.exists():
                audio_path.unlink(missing_ok=True)
                return wav_path
        except Exception:
            pass

        return audio_path

"""小宇宙播客提取器 — 多策略"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from .base import BaseExtractor, EpisodeInfo


class XiaoYuZhouExtractor(BaseExtractor):
    """小宇宙 FM 播客提取器

    支持链接格式:
    - https://www.xiaoyuzhoufm.com/episode/xxx
    - https://xiaoyuzhoufm.com/episode/xxx
    - 分享短链 (需重定向解析)
    """

    _EPISODE_PATTERN = re.compile(
        r"xiaoyuzhoufm\.com/episode/([a-f0-9]+)"
    )
    _DOMAIN_PATTERN = re.compile(
        r"xiaoyuzhoufm\.com"
    )
    _API_BASE = "https://api.xiaoyuzhoufm.com/v1"
    _HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://www.xiaoyuzhoufm.com",
    }

    def can_handle(self, url: str) -> bool:
        return bool(self._DOMAIN_PATTERN.search(url))

    def extract(self, url: str, output_dir: str | Path) -> EpisodeInfo:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # 1. 解析 episode_id
        episode_id = self._resolve_episode_id(url)

        # 2. 获取播客信息
        info = self._fetch_episode_info(episode_id)

        # 3. 下载音频
        audio_url = info.audio_url
        if not audio_url:
            raise ValueError(f"未找到音频 URL: {episode_id}")

        ext = self._guess_ext(audio_url)
        save_path = output_dir / f"{episode_id}{ext}"
        self.download_file(audio_url, save_path, headers=self._HEADERS)
        info.audio_local_path = str(save_path)
        info.source_platform = "小宇宙"

        return info

    # ── episode_id 解析 ──────────────────────────

    def _resolve_episode_id(self, url: str) -> str:
        """从 URL 提取 episode_id，分享链接需先重定向"""
        match = self._EPISODE_PATTERN.search(url)
        if match:
            return match.group(1)

        # 分享链接 → 跟随重定向
        resolved_url = self._follow_redirects(url)
        match = self._EPISODE_PATTERN.search(resolved_url)
        if match:
            return match.group(1)

        raise ValueError(f"无法从小宇宙链接中提取 episode ID: {url}")

    @staticmethod
    def _follow_redirects(url: str) -> str:
        import requests

        try:
            resp = requests.get(url, allow_redirects=True, timeout=15,
                                headers={"User-Agent": "Mozilla/5.0"})
            return resp.url
        except Exception:
            return url

    # ── 信息获取 ─────────────────────────────────

    def _fetch_episode_info(self, episode_id: str) -> EpisodeInfo:
        """多策略获取播客信息"""
        # 策略1: 公开 API
        try:
            return self._fetch_via_api(episode_id)
        except Exception as e:
            print(f"[小宇宙] API 获取失败 ({e})，尝试页面解析...")

        # 策略2: HTML 页面 __NEXT_DATA__
        try:
            return self._fetch_via_html(episode_id)
        except Exception as e:
            print(f"[小宇宙] HTML 解析失败 ({e})")

        raise ValueError(f"无法获取小宇宙播客信息: {episode_id}")

    def _fetch_via_api(self, episode_id: str) -> EpisodeInfo:
        """调用公开 API"""
        import requests

        resp = requests.get(
            f"{self._API_BASE}/episodes/{episode_id}",
            headers=self._HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("episode", resp.json())

        return EpisodeInfo(
            title=data.get("title", ""),
            podcast_name=data.get("podcast", {}).get("title", ""),
            host=data.get("podcast", {}).get("author", ""),
            description=data.get("shownotes", "") or data.get("description", ""),
            publish_date=data.get("pubDate", "") or data.get("publishedAt", ""),
            duration_seconds=int(data.get("duration", 0) or 0),
            audio_url=data.get("enclosure", {}).get("url", "")
            if isinstance(data.get("enclosure"), dict)
            else data.get("mediaKey", ""),
        )

    def _fetch_via_html(self, episode_id: str) -> EpisodeInfo:
        """解析页面 __NEXT_DATA__ JSON"""
        import requests
        from bs4 import BeautifulSoup

        url = f"https://www.xiaoyuzhoufm.com/episode/{episode_id}"
        resp = requests.get(url, headers=self._HEADERS, timeout=15)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        script = soup.find("script", id="__NEXT_DATA__")
        if not script:
            raise ValueError("未找到 __NEXT_DATA__")

        data = json.loads(script.string)
        episode = data.get("props", {}).get("pageProps", {}).get("episode", {})

        return EpisodeInfo(
            title=episode.get("title", ""),
            podcast_name=episode.get("podcast", {}).get("title", ""),
            host=episode.get("podcast", {}).get("author", ""),
            description=episode.get("shownotes", "") or episode.get("description", ""),
            publish_date=episode.get("pubDate", "") or episode.get("publishedAt", ""),
            duration_seconds=int(episode.get("duration", 0) or 0),
            audio_url=episode.get("enclosure", {}).get("url", "")
            if isinstance(episode.get("enclosure"), dict)
            else episode.get("mediaKey", ""),
        )

    # ── 工具 ─────────────────────────────────────

    @staticmethod
    def _guess_ext(url: str) -> str:
        for ext in (".mp3", ".m4a", ".wav", ".ogg"):
            if ext in url.lower():
                return ext
        return ".mp3"

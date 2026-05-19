"""Whisper 转录引擎 — faster-whisper + GPU 自检测 + 懒加载"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from config import get_settings


@dataclass
class Segment:
    start: float  # 秒
    end: float    # 秒
    text: str


@dataclass
class TranscriptionResult:
    language: str = ""
    segments: list[Segment] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "".join(s.text for s in self.segments).strip()


def _resolve_device(device: str) -> str:
    """auto → 运行时检测 CUDA 可用性"""
    if device != "auto":
        return device
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _resolve_compute_type(device: str) -> str:
    """GPU → float16, CPU → int8"""
    return "float16" if device == "cuda" else "int8"


class WhisperEngine:
    """faster-whisper 封装 — 懒加载模型"""

    def __init__(self):
        self._model = None
        self._model_name = ""
        self._device = ""

    def _load_model(self, model_name: str, device: str):
        """按需加载模型，GPU 失败自动降级 CPU"""
        from faster_whisper import WhisperModel

        resolved_device = _resolve_device(device)
        compute_type = _resolve_compute_type(resolved_device)

        try:
            self._model = WhisperModel(
                model_name,
                device=resolved_device,
                compute_type=compute_type,
            )
            self._device = resolved_device
        except Exception as e:
            print(f"[Whisper] GPU 加载失败 ({e})，降级到 CPU...")
            self._model = WhisperModel(
                model_name,
                device="cpu",
                compute_type="int8",
            )
            self._device = "cpu"

        self._model_name = model_name

    def transcribe(
        self,
        audio_path: str | Path,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        language: Optional[str] = None,
    ) -> TranscriptionResult:
        """转录音频文件"""
        settings = get_settings()
        model_name = model_name or settings.whisper_model
        device = device or settings.whisper_device

        # 懒加载
        if self._model is None or self._model_name != model_name:
            self._load_model(model_name, device)

        # 转录
        kwargs = dict(
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
        )
        if language:
            kwargs["language"] = language

        segments_iter, info = self._model.transcribe(str(audio_path), **kwargs)

        segments = [
            Segment(start=s.start, end=s.end, text=s.text)
            for s in segments_iter
        ]

        return TranscriptionResult(
            language=info.language,
            segments=segments,
        )

    @property
    def device(self) -> str:
        return self._device

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

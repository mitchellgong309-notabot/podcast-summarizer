"""播客转录 & AI 总结工具 — Gradio 主入口"""

import os
import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 加载 .env
from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

import gradio as gr

from config import get_settings
from extractors import extract_audio
from transcriber import WhisperEngine
from summarizer.llm_client import summarize
from utils.helpers import segments_to_srt, segments_to_text

# ── 全局引擎 ──────────────────────────────────────
whisper_engine = WhisperEngine()


# ── 处理管线 ──────────────────────────────────────


def process_podcast(
    url: str,
    whisper_size: str,
    language: str,
    llm_provider: str,
    llm_model: str,
    progress=gr.Progress(),
):
    """完整处理管线: 提取 → 转录 → 总结"""
    if not url or not url.strip():
        raise gr.Error("请输入播客链接")

    url = url.strip()
    settings = get_settings()

    # ── Step 1: 提取音频 ────────────────────────
    progress(0.05, desc="正在提取音频...")
    try:
        episode = extract_audio(url, output_dir=str(PROJECT_ROOT / "downloads"))
    except Exception as e:
        raise gr.Error(f"音频提取失败: {e}")

    progress(0.15, desc=f"已提取: {episode.title or '未知标题'}")

    # ── Step 2: 语音转录 ────────────────────────
    progress(0.2, desc="正在加载 Whisper 模型 & 转录中...")
    try:
        lang = language if language and language != "auto" else None
        result = whisper_engine.transcribe(
            episode.audio_local_path,
            model_name=whisper_size,
            language=lang,
        )
    except Exception as e:
        raise gr.Error(f"转录失败: {e}")

    progress(0.7, desc=f"转录完成 ({len(result.segments)} 段)")

    # ── Step 3: 构建 SRT & 文本 ─────────────────
    srt_content = segments_to_srt(result.segments)
    text_content = segments_to_text(result.segments)

    # ── Step 4: AI 总结 ─────────────────────────
    progress(0.75, desc="正在生成 AI 总结...")
    try:
        summary = summarize(
            transcript=result.full_text,
            episode_title=episode.title,
            provider=llm_provider,
            model=llm_model,
        )
    except Exception as e:
        summary = f"AI 总结失败: {e}"

    progress(1.0, desc="完成!")

    # ── 构建输出 ─────────────────────────────────
    info_md = _build_info_md(episode, result)

    return (
        info_md,           # 播客信息
        text_content,      # 完整逐字稿
        summary,           # AI 总结
        srt_content,       # SRT 下载
        text_content,      # TXT 下载
        summary,           # MD 下载
    )


def _build_info_md(episode, transcription_result) -> str:
    """构建播客信息 Markdown"""
    lines = [
        f"### {episode.title or '未知标题'}",
        "",
        f"- **播客**: {episode.podcast_name or '未知'}",
        f"- **主播**: {episode.host or '未知'}",
        f"- **日期**: {episode.publish_date or '未知'}",
        f"- **时长**: {episode.duration_seconds // 60} 分钟",
        f"- **平台**: {episode.source_platform or '未知'}",
        f"- **语言**: {transcription_result.language}",
        f"- **转录段数**: {len(transcription_result.segments)}",
    ]
    if episode.description:
        lines.append("")
        lines.append(f"**简介**: {episode.description[:500]}")
    return "\n".join(lines)


# ── Gradio UI ─────────────────────────────────────


def _get_gpu_info() -> str:
    """检测 GPU 状态"""
    try:
        import torch
        if torch.cuda.is_available():
            name = torch.cuda.get_device_name(0)
            mem = torch.cuda.get_device_properties(0).total_mem / 1024**3
            return f"可用 — {name} ({mem:.1f} GB)"
        return "不可用 (将使用 CPU)"
    except ImportError:
        return "torch 未安装"


def _default_llm_model(provider: str) -> str:
    settings = get_settings()
    if provider == "minimax":
        return settings.minimax_model
    return settings.openrouter_model


def create_ui() -> gr.Blocks:
    settings = get_settings()

    with gr.Blocks(title="播客转录 & AI 总结") as app:
        gr.Markdown("# 播客转录 & AI 总结工具")
        gr.Markdown("粘贴播客链接 → 自动提取音频 → 逐字稿转录 → AI 结构化总结")

        # ── 输入区 ───────────────────────────────
        with gr.Row():
            url_input = gr.Textbox(
                label="播客链接",
                placeholder="支持: YouTube / 小宇宙 / Apple Podcasts / RSS / 直链音频",
                scale=4,
            )
            submit_btn = gr.Button("开始处理", variant="primary", scale=1)

        # ── 设置面板 ─────────────────────────────
        with gr.Accordion("高级设置", open=False):
            with gr.Row():
                whisper_size = gr.Dropdown(
                    choices=["tiny", "base", "small", "medium", "large-v3"],
                    value=settings.whisper_model,
                    label="ASR 模型",
                )
                language = gr.Dropdown(
                    choices=["auto", "zh", "en", "ja", "ko", "fr", "de", "es"],
                    value="auto",
                    label="转录语言",
                )
                llm_provider = gr.Dropdown(
                    choices=["openrouter", "minimax"],
                    value=settings.llm_provider,
                    label="LLM 提供商",
                )
                llm_model = gr.Textbox(
                    value=_default_llm_model(settings.llm_provider),
                    label="LLM 模型",
                )
            gpu_status = gr.Markdown(f"**GPU**: {_get_gpu_info()}")

        # LLM 提供商切换 → 更新默认模型
        def _on_provider_change(provider: str):
            return _default_llm_model(provider)

        llm_provider.change(
            fn=_on_provider_change,
            inputs=llm_provider,
            outputs=llm_model,
        )

        # ── 输出区 ───────────────────────────────
        with gr.Tabs():
            with gr.Tab("播客信息"):
                info_output = gr.Markdown()
            with gr.Tab("完整逐字稿"):
                transcript_output = gr.Textbox(
                    label="逐字稿 (带时间戳)",
                    lines=20,
                    max_lines=50,
                )
            with gr.Tab("AI 总结"):
                summary_output = gr.Markdown()

        # ── 下载按钮 ─────────────────────────────
        gr.Markdown("### 下载")
        with gr.Row():
            srt_file = gr.File(label="SRT 字幕文件", visible=True)
            txt_file = gr.File(label="TXT 逐字稿", visible=True)
            md_file = gr.File(label="Markdown 总结", visible=True)

        # ── 绑定事件 ─────────────────────────────
        submit_btn.click(
            fn=process_podcast,
            inputs=[
                url_input,
                whisper_size,
                language,
                llm_provider,
                llm_model,
            ],
            outputs=[
                info_output,
                transcript_output,
                summary_output,
                srt_file,
                txt_file,
                md_file,
            ],
        )

    return app


# ── 入口 ──────────────────────────────────────────

if __name__ == "__main__":
    settings = get_settings()
    app = create_ui()
    app.launch(
        server_name=settings.server_name,
        server_port=settings.server_port,
        theme=gr.themes.Soft(),
    )

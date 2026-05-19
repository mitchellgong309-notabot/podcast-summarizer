"""LLM 总结客户端 — OpenRouter / Minimax 统一封装 (openai SDK)"""

from __future__ import annotations

from openai import OpenAI

from config import get_settings
from utils.helpers import SYSTEM_PROMPT, truncate_transcript


def _build_client(provider: str) -> tuple[OpenAI, str]:
    """根据 provider 构造 OpenAI 客户端和模型名"""
    settings = get_settings()

    if provider == "minimax":
        return (
            OpenAI(
                base_url="https://api.minimax.chat/v1",
                api_key=settings.minimax_api_key,
            ),
            settings.minimax_model,
        )
    else:  # openrouter (default)
        return (
            OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=settings.openrouter_api_key,
            ),
            settings.openrouter_model,
        )


def summarize(
    transcript: str,
    episode_title: str = "",
    provider: str | None = None,
    model: str | None = None,
) -> str:
    """调用 LLM 生成播客结构化总结"""
    settings = get_settings()
    provider = provider or settings.llm_provider

    client, default_model = _build_client(provider)
    model = model or default_model

    # 截断超长逐字稿
    transcript = truncate_transcript(transcript)

    # 构建用户消息
    user_content = f"## 播客单集: {episode_title}\n\n## 逐字稿:\n{transcript}"

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        temperature=0.3,
        max_tokens=4096,
    )

    return response.choices[0].message.content or ""

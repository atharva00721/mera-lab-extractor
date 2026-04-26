from __future__ import annotations
import os
from typing import Any
from openai import OpenAI

DEFAULT_BASE_URL = "https://ai-gateway.vercel.sh/v1"
DEFAULT_MODEL = "openai/gpt-5.4-nano"


def build_client(
    *,
    api_key: str | None = None,
    base_url: str | None = None,
) -> OpenAI:
    """Create an OpenAI client configured for Vercel AI Gateway."""
    resolved_api_key = api_key or os.getenv("AI_GATEWAY_API_KEY")
    if not resolved_api_key:
        raise ValueError(
            "Missing AI_GATEWAY_API_KEY. Set it to your Vercel AI Gateway key."
        )

    resolved_base_url = base_url or os.getenv("AI_GATEWAY_BASE_URL", DEFAULT_BASE_URL)
    return OpenAI(api_key=resolved_api_key, base_url=resolved_base_url)


def chat_completion(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    **kwargs: Any,
):
    client = build_client(api_key=api_key, base_url=base_url)
    resolved_model = model or os.getenv("AI_GATEWAY_MODEL", DEFAULT_MODEL)
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    return client.chat.completions.create(
        model=resolved_model,
        messages=messages,
        **kwargs,
    )


def chat_messages(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    **kwargs: Any,
):
    client = build_client(api_key=api_key, base_url=base_url)
    resolved_model = model or os.getenv("AI_GATEWAY_MODEL", DEFAULT_MODEL)
    return client.chat.completions.create(
        model=resolved_model,
        messages=messages,
        **kwargs,
    )

"""Небольшая обёртка над OpenAI-совместимыми API (LM Studio и OpenRouter)."""
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

LAB_DIR = Path(__file__).resolve().parents[1]
# сначала .env рядом с лабораторной, потом общий в корне репозитория
load_dotenv(LAB_DIR / ".env")
load_dotenv(LAB_DIR.parent / ".env")

_clients = {}


def get_client(provider: str) -> OpenAI:
    if provider not in _clients:
        if provider == "local":
            _clients[provider] = OpenAI(
                base_url=os.getenv("LLM_BASE_URL", "http://127.0.0.1:1234/v1"),
                api_key=os.getenv("LLM_API_KEY", "lm-studio"),
                timeout=600,
            )
        elif provider == "cloud":
            _clients[provider] = OpenAI(
                base_url=os.getenv("CLOUD_BASE_URL", "https://openrouter.ai/api/v1"),
                api_key=os.environ["CLOUD_API_KEY"],
                timeout=300,
            )
        else:
            raise ValueError(f"неизвестный провайдер: {provider}")
    return _clients[provider]


def ask(provider: str, model: str, prompt: str, system: str | None = None, **params) -> dict:
    """Один запрос к модели. Возвращает текст, время и счётчики токенов."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    started = time.perf_counter()
    resp = get_client(provider).chat.completions.create(model=model, messages=messages, **params)
    latency = time.perf_counter() - started

    msg = resp.choices[0].message
    usage = resp.usage
    extra = msg.model_extra or {}
    # рассуждение модели: LM Studio кладёт его в reasoning_content, OpenRouter — в reasoning
    reasoning = extra.get("reasoning_content") or extra.get("reasoning") or ""
    details = getattr(usage, "completion_tokens_details", None) if usage else None
    return {
        "answer": msg.content or "",
        "latency_s": round(latency, 3),
        "prompt_tokens": getattr(usage, "prompt_tokens", None) if usage else None,
        "completion_tokens": getattr(usage, "completion_tokens", None) if usage else None,
        "reasoning_tokens": getattr(details, "reasoning_tokens", None) if details else None,
        "reasoning_chars": len(reasoning),
        "cost_usd": (usage.model_extra or {}).get("cost") if usage else None,
        "finish_reason": resp.choices[0].finish_reason,
        "model_reported": resp.model,
    }

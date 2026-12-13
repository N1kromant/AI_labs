"""Клиент локальной модели через REST API LM Studio.

Используется эндпоинт /api/v0/chat/completions: кроме ответа он возвращает статистику
генерации (токены/с, время до первого токена), которой нет в OpenAI-совместимом /v1.

Пример: python src/client.py "Объясни принцип наименьших привилегий в ИБ."
"""
import sys
import time

import requests

BASE = "http://127.0.0.1:1234"
DEFAULT_MODEL = "qwen3.5-4b"


def chat(prompt: str, model: str = DEFAULT_MODEL, system: str | None = None,
         temperature: float | None = None, max_tokens: int = 1000, think: bool = False,
         timeout: int = 900) -> dict:
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    payload = {"model": model, "messages": messages, "max_tokens": max_tokens, "stream": False}
    if temperature is not None:
        payload["temperature"] = temperature
    if not think:
        payload["reasoning_effort"] = "none"  # у Qwen3.5 иначе включается режим рассуждений
    t0 = time.perf_counter()
    r = requests.post(f"{BASE}/api/v0/chat/completions", json=payload, timeout=timeout)
    r.raise_for_status()
    total = time.perf_counter() - t0
    data = r.json()
    stats, usage = data.get("stats", {}), data.get("usage", {})
    return {
        "answer": data["choices"][0]["message"].get("content", ""),
        "latency_s": round(total, 3),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "tokens_per_second": stats.get("tokens_per_second"),
        "time_to_first_token_s": stats.get("time_to_first_token"),
        "generation_time_s": stats.get("generation_time"),
        "model_info": data.get("model_info"),
        "runtime": data.get("runtime"),
    }


if __name__ == "__main__":
    res = chat(" ".join(sys.argv[1:]) or "Объясни принцип наименьших привилегий в ИБ.")
    print(res["answer"])
    print(f"\nВремя: {res['latency_s']} с, токенов: {res['completion_tokens']}, "
          f"скорость: {res['tokens_per_second']} ток/с")

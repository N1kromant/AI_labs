"""Единый клиент для локальной (LM Studio) и облачной (OpenRouter) моделей.

Запрос идёт в потоковом режиме: так можно засечь время до первого токена (TTFT).
"""
import os
import json
import requests
import time
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

LAB = Path(__file__).resolve().parents[1]
load_dotenv(LAB / ".env")
load_dotenv(LAB.parent / ".env")

SYSTEM = "Отвечай точно и структурированно, на русском языке. Соблюдай требуемый формат ответа."

BACKENDS = {
    "local": {"client": lambda: OpenAI(base_url=os.getenv("LLM_BASE_URL", "http://localhost:1234/v1"),
                                       api_key=os.getenv("LLM_API_KEY", "lm-studio"), timeout=600, max_retries=0),
              "model": os.getenv("LOCAL_MODEL", "qwen3.5-4b"),
              # рассуждения у Qwen3.5 выключены, иначе локальная модель тратит сотни токенов на «размышления»
              "extra": {"reasoning_effort": "none"}},
    "cloud": {"client": lambda: OpenAI(base_url=os.getenv("CLOUD_BASE_URL", "https://openrouter.ai/api/v1"),
                                       api_key=os.environ["CLOUD_API_KEY"], timeout=180, max_retries=0),
              "model": os.getenv("CLOUD_MODEL", "z-ai/glm-5.3-flash"),
              # у GLM-5.3-Flash рассуждения отключить нельзя (API отвечает 400), оставляем по умолчанию
              "extra": {"extra_body": {"reasoning": {"effort": "low"}}}},
}
_clients = {}


def ask(backend: str, prompt: str, temperature: float = 0.2, max_tokens: int = 1500) -> dict:
    b = BACKENDS[backend]
    if backend == "local":
        return ask_local(prompt, temperature, max_tokens)
    if backend not in _clients:
        _clients[backend] = b["client"]()
    client = _clients[backend]
    t0 = time.perf_counter()
    ttft, parts, usage, reasoning_seen = None, [], None, False
    first_event, finish_reason, request_id = None, None, None
    stream = client.chat.completions.create(
        model=b["model"], temperature=temperature, max_tokens=max_tokens, stream=True,
        stream_options={"include_usage": True},
        messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], **b["extra"])
    for chunk in stream:
        request_id = chunk.id or request_id
        if chunk.usage:
            usage = chunk.usage
        if not chunk.choices:
            continue
        finish_reason = chunk.choices[0].finish_reason or finish_reason
        delta = chunk.choices[0].delta
        extra = delta.model_extra or {}
        if extra.get("reasoning") or extra.get("reasoning_content"):
            reasoning_seen = True
        if (delta.content or extra.get("reasoning") or extra.get("reasoning_content")) and first_event is None:
            first_event = time.perf_counter() - t0
        if delta.content:
            if ttft is None:
                ttft = time.perf_counter() - t0  # первый токен именно ответа, а не рассуждения
            parts.append(delta.content)
    total = time.perf_counter() - t0
    u = usage.model_extra if usage else {}
    details = getattr(usage, "completion_tokens_details", None) if usage else None
    out_tok = usage.completion_tokens if usage else None
    reasoning_tok = getattr(details, "reasoning_tokens", None) if details else None
    # скорость считаем по токенам самого ответа: рассуждение идёт до первого токена ответа
    answer_tok = out_tok - (reasoning_tok or 0) if out_tok else None
    return {"answer": "".join(parts), "ttft_s": round(ttft, 3) if ttft else None, "latency_s": round(total, 3),
            "prompt_tokens": usage.prompt_tokens if usage else None, "completion_tokens": out_tok,
            "reasoning_tokens": reasoning_tok, "reasoning_seen": reasoning_seen,
            "tokens_per_s": round(answer_tok / (total - ttft), 1) if answer_tok and ttft and total > ttft else None,
            "cost_usd": (u or {}).get("cost"), "model": b["model"],
            "first_event_s": round(first_event, 3) if first_event is not None else None,
            "finish_reason": finish_reason, "request_id": request_id}


def ask_local(prompt, temperature=0.2, max_tokens=1500):
    """Direct SSE transport: avoids observed SDK local connection stall; same prompts."""
    model=BACKENDS["local"]["model"]
    base=os.getenv("LLM_BASE_URL","http://127.0.0.1:1234/v1").rstrip("/").replace("http://localhost:", "http://127.0.0.1:")
    if not base.startswith(("http://127.0.0.1:","http://localhost:")):
        raise ValueError("Local benchmark accepts loopback only")
    payload={"model":model,"messages":[{"role":"system","content":SYSTEM},{"role":"user","content":prompt}],"temperature":temperature,"max_tokens":max_tokens,"stream":True,"stream_options":{"include_usage":True},"reasoning_effort":"none"}
    start=time.perf_counter(); ttft=None; first=None; parts=[]; usage={}; finish=None; rid=None; reasoning=False
    with requests.post(base+"/chat/completions",json=payload,stream=True,timeout=(10,180)) as response:
        response.raise_for_status()
        for line in response.iter_lines(chunk_size=1):
            if not line.startswith(b"data: "):continue
            raw=line[6:]
            if raw==b"[DONE]":break
            chunk=json.loads(raw);rid=chunk.get("id",rid)
            if chunk.get("usage"):usage=chunk["usage"]
            for choice in chunk.get("choices",[]):
                delta=choice.get("delta",{}); content=delta.get("content")
                has_reason=bool(delta.get("reasoning_content") or delta.get("reasoning"))
                reasoning=reasoning or has_reason
                if (content or has_reason) and first is None:first=time.perf_counter()-start
                if content:
                    if ttft is None:ttft=time.perf_counter()-start
                    parts.append(content)
                finish=choice.get("finish_reason") or finish
    elapsed=time.perf_counter()-start;out=usage.get("completion_tokens"); rt=usage.get("completion_tokens_details",{}).get("reasoning_tokens",0)
    return {"answer":"".join(parts),"ttft_s":round(ttft,3) if ttft is not None else None,"first_event_s":round(first,3) if first is not None else None,"latency_s":round(elapsed,3),"prompt_tokens":usage.get("prompt_tokens"),"completion_tokens":out,"reasoning_tokens":rt,"reasoning_seen":reasoning,"tokens_per_s":round((out-rt)/(elapsed-ttft),1) if out is not None and ttft is not None and elapsed>ttft else None,"cost_usd":None,"model":model,"finish_reason":finish,"request_id":rid}

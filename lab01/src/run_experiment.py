"""ЛР1: прогон одного набора запросов через несколько моделей.

Запуск: python src/run_experiment.py
Результаты: results/raw_results.json, results/raw_results.csv,
            results/stability.json (повторы для проверки стабильности).
"""
import csv
import json
import time
from datetime import datetime
from pathlib import Path

import openai

from llm_client import ask
from lmstudio import ensure_only

LAB = Path(__file__).resolve().parents[1]
CONFIG = json.loads((LAB / "config" / "experiment.json").read_text(encoding="utf-8"))
PROMPTS = json.loads((LAB / "data" / "prompts.json").read_text(encoding="utf-8"))
RESULTS = LAB / "results"

# ошибки, при которых имеет смысл повторить запрос: сеть, таймаут, 429, 5xx
RETRYABLE = (openai.APIConnectionError, openai.APITimeoutError,
             openai.RateLimitError, openai.InternalServerError)


def ask_with_retry(m: dict, prompt: str) -> dict:
    last_exc = None
    for attempt in range(1, CONFIG["max_attempts"] + 1):
        try:
            res = ask(m["provider"], m["model"], prompt, system=CONFIG["system"],
                      **CONFIG["params"], **m.get("extra", {}))
            res["attempts"] = attempt
            res["error"] = None
            return res
        except RETRYABLE as exc:
            last_exc = exc
            time.sleep(2 * attempt)
        except Exception as exc:  # неверный параметр, нет модели и т.п. — повтор не поможет
            last_exc = exc
            break
    return {"answer": None, "latency_s": None, "prompt_tokens": None, "completion_tokens": None,
            "reasoning_tokens": None, "reasoning_chars": None, "cost_usd": None,
            "finish_reason": None, "model_reported": None, "attempts": attempt,
            "error": f"{type(last_exc).__name__}: {last_exc}"}


def save(rows, stab, started_at):
    meta = {"started_at": started_at, "finished_at": datetime.now().isoformat(timespec="seconds"),
            "system": CONFIG["system"], "params": CONFIG["params"]}
    (RESULTS / "raw_results.json").write_text(
        json.dumps({"meta": meta, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(RESULTS / "raw_results.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (RESULTS / "stability.json").write_text(json.dumps(stab, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    started_at = datetime.now().isoformat(timespec="seconds")
    rows, stab = [], []
    for m in CONFIG["models"]:
        if m["provider"] == "local":
            ensure_only(m["model"])
        # этап 1: проверка подключения коротким запросом (заодно прогревает модель)
        check = ask_with_retry(m, "Ответь одним словом: какой протокол использует порт 443?")
        print(f"[{m['label']}] проверка: {check['error'] or check['answer'][:60]!r}, {check['latency_s']} c, "
              f"модель по ответу API: {check['model_reported']}")

        for p in PROMPTS:
            res = ask_with_retry(m, p["prompt"])
            rows.append({"model": m["label"], "model_id": m["model"], "provider": m["provider"],
                         "prompt_id": p["id"], "type": p["type"], **res})
            print(f"  #{p['id']:>2} {res['latency_s']} c, tokens={res['completion_tokens']}, err={res['error']}")

        # доп. задание: 3 запроса по 5 раз, чтобы посмотреть на стабильность
        for pid in CONFIG["stability_prompts"]:
            p = next(x for x in PROMPTS if x["id"] == pid)
            for rep in range(1, CONFIG["stability_repeats"] + 1):
                res = ask_with_retry(m, p["prompt"])
                stab.append({"model": m["label"], "prompt_id": pid, "repeat": rep, **res})
        print(f"[{m['label']}] повторы готовы")
        save(rows, stab, started_at)  # сохраняем после каждой модели, чтобы сбой не съел всё


if __name__ == "__main__":
    main()

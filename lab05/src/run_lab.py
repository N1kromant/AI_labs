"""ЛР5: исследование локальной модели в LM Studio.

Запуск: python src/run_lab.py <этап> [модель]
  info        — сведения о компьютере и моделях              -> results/system_info.json
  prompts     — пять тестовых запросов                       -> results/five_prompts_<модель>.json
  bench       — 5 одинаковых запросов + замер ресурсов       -> results/benchmark_<модель>.csv, resources_<модель>.json
  temperature — творческий запрос при трёх температурах      -> results/temperature.json
Модель по умолчанию — qwen3.5-4b. Нужен запущенный сервер LM Studio и CLI lms.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import requests

from client import chat
from monitor import Sampler, snapshot, system_info

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
DATA = json.loads((LAB / "data" / "prompts.json").read_text(encoding="utf-8"))
LMS = os.getenv("LMS_PATH", str(Path.home() / ".lmstudio" / "bin" / "lms.exe"))
LOAD_ARGS = {}  # модели, которым нужны особые параметры загрузки


def lms(*args) -> str:
    out = subprocess.run([LMS, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return out.stdout + out.stderr


def save(name, obj):
    (RES / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=float), encoding="utf-8")


def tag(model):
    return model.replace("/", "_")


def stage_info(_model):
    models = requests.get("http://localhost:1234/api/v0/models", timeout=10).json()["data"]
    info = {"system": system_info(), "lms_version": lms("version").strip().splitlines()[-1],
            "models": [{k: m.get(k) for k in ("id", "type", "arch", "quantization", "max_context_length", "state")}
                       for m in models],
            "lms_ls": lms("ls")}
    save("system_info.json", info)
    print(json.dumps(info["system"], ensure_ascii=False, indent=1))


def stage_prompts(model):
    rows = []
    with Sampler() as s:
        for p in DATA["five_prompts"]:
            res = chat(p["prompt"], model=model, temperature=0.2, max_tokens=1500)
            rows.append({**p, **res})
            print(p["id"], res["latency_s"], "c", res["tokens_per_second"], "ток/с")
    save(f"five_prompts_{tag(model)}.json", {"model": model, "resources": s.summary(), "rows": rows})


def stage_bench(model):
    lms("unload", "--all")
    time.sleep(3)
    before = snapshot()
    rows = []
    # первый запрос загружает модель «на лету» (JIT), поэтому его время включает загрузку
    for i in range(1, 6):
        with Sampler() as s:
            res = chat(DATA["benchmark_prompt"], model=model, temperature=0.2, max_tokens=600)
        if i == 1:
            time.sleep(2)
            after_load = snapshot()  # модель в памяти, генерации нет
        rows.append({"run": i, "kind": "первый (с загрузкой)" if i == 1 else "повторный",
                     "latency_s": res["latency_s"], "completion_tokens": res["completion_tokens"],
                     "tokens_per_second": res["tokens_per_second"],
                     "time_to_first_token_s": res["time_to_first_token_s"],
                     "generation_time_s": res["generation_time_s"], **s.summary()})
        print(rows[-1]["kind"], res["latency_s"], "c", res["tokens_per_second"], "ток/с")
    pd.DataFrame(rows).to_csv(RES / f"benchmark_{tag(model)}.csv", index=False, encoding="utf-8-sig")
    gen = pd.DataFrame(rows[1:])
    save(f"resources_{tag(model)}.json", {
        "model": model, "before_load": before, "after_load_idle": after_load,
        "during_generation_max": {k: gen[f"{k}_max"].max() for k in before},
        "lms_ps": lms("ps")})


def stage_temperature(model):
    rows = []
    for t in DATA["temperatures"]:
        for rep in range(1, DATA["temperature_repeats"] + 1):
            res = chat(DATA["creative_prompt"], model=model, temperature=t, max_tokens=600)
            rows.append({"temperature": t, "repeat": rep, "answer": res["answer"],
                         "completion_tokens": res["completion_tokens"], "latency_s": res["latency_s"]})
            print(t, rep, res["completion_tokens"])
    save("temperature.json", {"model": model, "rows": rows})


if __name__ == "__main__":
    stage, model = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "qwen3.5-4b")
    if model in LOAD_ARGS and stage != "info":
        lms("unload", "--all")
        print(lms("load", model, *LOAD_ARGS[model], "-y").strip().splitlines()[-1])
    globals()[f"stage_{stage}"](model)

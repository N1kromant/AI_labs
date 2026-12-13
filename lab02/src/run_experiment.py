"""ЛР2: влияние system prompt, temperature, top_p, seed и лимита длины.

Запуск: python src/run_experiment.py [этап ...]
Этапы: baseline system temperature length top_p seed unsupported scenario
Без аргументов выполняются все. Каждая запись дописывается в results/runs.jsonl.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from llm_client import ask
from lmstudio import ensure_only

LAB = Path(__file__).resolve().parents[1]
CFG = json.loads((LAB / "config" / "experiment.json").read_text(encoding="utf-8"))
RUNS = LAB / "results" / "runs.jsonl"
MAIN = CFG["main_model"]


def run(experiment: str, m: dict, prompt: str, system: str | None = None,
        system_id: str | None = None, repeat: int = 1, **params) -> dict:
    """Один вызов модели + запись результата вместе со всеми параметрами."""
    if m["provider"] == "local" and "reasoning_effort" not in params:
        # у Qwen3.5 рассуждения выключаем везде, кроме этапа reasoning, где их сравниваем
        params["reasoning_effort"] = "none"
    rec = {"ts": datetime.now().isoformat(timespec="seconds"), "experiment": experiment,
           "model": m["label"], "model_id": m["model"], "system_id": system_id,
           "repeat": repeat,
           **{k: params.get(k) for k in ("temperature", "top_p", "max_tokens", "seed", "reasoning_effort")},
           "prompt": prompt}
    try:
        rec.update(ask(m["provider"], m["model"], prompt, system=system, **params))
        rec["error"] = None
    except Exception as exc:
        # неподдерживаемый параметр — тоже результат, его нужно сохранить
        rec.update({"answer": None, "latency_s": None, "error": f"{type(exc).__name__}: {exc}"})
    with open(RUNS, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{experiment:<12} {m['label']:<14} {system_id or '':<7} t={params.get('temperature')} "
          f"top_p={params.get('top_p')} max={params.get('max_tokens')} #{repeat}: "
          f"{rec['latency_s']} c, tok={rec.get('completion_tokens')}, err={rec['error']}")
    return rec


def stage_baseline():
    # параметры не передаём — модель работает со значениями по умолчанию сервера
    for i, p in enumerate(CFG["baseline_prompts"], start=1):
        run("baseline", MAIN, p, repeat=i)


def stage_system():
    for sid, text in CFG["system_prompts"].items():
        for rep in range(1, CFG["system_repeats"] + 1):
            run("system", MAIN, CFG["system_user_prompt"], system=text, system_id=sid, repeat=rep,
                temperature=CFG["system_temperature"])


def stage_temperature():
    for t in CFG["temperatures"]:
        for rep in range(1, CFG["temperature_repeats"] + 1):
            run("temperature", MAIN, CFG["temperature_prompt"], repeat=rep, temperature=t)


def stage_length():
    for limit in CFG["length_limits"]:
        run("length", MAIN, CFG["length_prompt"], temperature=CFG["length_temperature"], max_tokens=limit)


def stage_top_p():
    for p in CFG["top_p_values"]:
        for rep in range(1, CFG["top_p_repeats"] + 1):
            run("top_p", MAIN, CFG["temperature_prompt"], repeat=rep,
                temperature=CFG["top_p_temperature"], top_p=p)


def stage_seed():
    # одинаковый seed при высокой температуре: совпадут ли ответы?
    for m in (MAIN, CFG["second_model"]):
        for rep in range(1, CFG["seed_repeats"] + 1):
            run("seed", m, CFG["temperature_prompt"], repeat=rep,
                temperature=CFG["seed_temperature"], seed=CFG["seed_value"])


def stage_unsupported():
    # проверяем, как API реагирует на нестандартные и некорректные значения
    probe = "Назови столицу Франции одним словом."
    for m in (MAIN, CFG["second_model"]):
        run("unsupported", m, probe, system_id="temp_5", temperature=5.0)
        run("unsupported", m, probe, system_id="top_k", extra_body={"top_k": 1})
        run("unsupported", m, probe, system_id="logprobs", logprobs=True, top_logprobs=3, max_tokens=50)
        run("unsupported", m, probe, system_id="n_3", n=3, max_tokens=50)


def stage_reasoning():
    # доп. задание: режим рассуждений Qwen3.5 (reasoning_effort) — влияние на время и токены
    for effort in ("none", "low", "high"):
        for rep in range(1, 4):
            run("reasoning", MAIN, CFG["system_user_prompt"], system=CFG["system_prompts"]["sys_03"],
                system_id=effort, repeat=rep, temperature=CFG["system_temperature"],
                max_tokens=4000, reasoning_effort=effort)


def stage_scenario():
    sc = CFG["scenario"]
    tests = json.loads((LAB / "data" / "extraction_tests.json").read_text(encoding="utf-8"))
    for m in (MAIN, CFG["second_model"]):
        for t in sc["temperatures"]:
            for case in tests:
                run("scenario", m, case["text"], system=sc["system"], system_id=case["id"],
                    temperature=t, max_tokens=sc["max_tokens"])


STAGES = {name[6:]: fn for name, fn in globals().items() if name.startswith("stage_")}

if __name__ == "__main__":
    ensure_only(MAIN["model"])
    for name in (sys.argv[1:] or STAGES):
        STAGES[name]()

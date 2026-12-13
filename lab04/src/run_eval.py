"""ЛР4, шаг 1: прогон тестового набора через обе модели + повторные прогоны.

Запуск: python src/run_eval.py
Результат: results/raw_results.csv (основной прогон), results/repeats.csv (повторы),
           results/run_config.json (что именно запускали и когда).
"""
import json
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

from llm_client import ask
from lmstudio import ensure_only

LAB = Path(__file__).resolve().parents[1]
CFG = json.loads((LAB / "config" / "experiment.json").read_text(encoding="utf-8"))
RES = LAB / "results"


def parse_answer(text: str):
    """Строгий разбор: ответ должен быть JSON с label из допустимого набора."""
    try:
        obj = json.loads(text.strip())
        label = obj["label"]
        if label not in ("phishing", "legitimate"):
            return "invalid_label", False, obj
        return label, True, obj
    except Exception:
        return "parse_error", False, None


def classify(m: dict, row: dict) -> dict:
    user = CFG["user_template"].format(input=row["input"])
    try:
        res = ask(m["provider"], m["model"], user, system=CFG["system"], **CFG["params"], **m.get("extra", {}))
        res["error"] = None
    except Exception as exc:
        res = {"answer": "", "latency_s": None, "error": f"{type(exc).__name__}: {exc}"}
    predicted, format_ok, obj = parse_answer(res["answer"])
    return {"id": row["id"], "difficulty": row["difficulty"], "expected": row["expected_label"],
            "predicted": predicted, "format_ok": format_ok,
            "confidence": (obj or {}).get("confidence"), "reason": (obj or {}).get("reason"),
            "model": m["label"], **res}


def main():
    tests = pd.read_csv(LAB / "data" / "tests.csv")
    started = datetime.now().isoformat(timespec="seconds")
    rows, reps = [], []
    for m in CFG["models"]:
        ensure_only(m["model"])
        for row in tests.to_dict("records"):
            r = classify(m, row)
            rows.append(r)
            print(f"{m['label']} #{row['id']:>2}: {r['expected']:<10} -> {r['predicted']:<12} {r['latency_s']} c")
        for rid in CFG["repeat_ids"]:
            row = tests[tests["id"] == rid].iloc[0].to_dict()
            for k in range(1, CFG["repeats"] + 1):
                r = classify(m, row)
                r["repeat"] = k
                reps.append(r)
        print(f"{m['label']}: повторы готовы")

    pd.DataFrame(rows).to_csv(RES / "raw_results.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(reps).to_csv(RES / "repeats.csv", index=False, encoding="utf-8-sig")
    # фиксируем конфигурацию запуска рядом с результатами
    shutil.copy(LAB / "config" / "experiment.json", RES / "run_config.json")
    (RES / "run_meta.json").write_text(json.dumps(
        {"started": started, "finished": datetime.now().isoformat(timespec="seconds"),
         "n_tests": len(tests)}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

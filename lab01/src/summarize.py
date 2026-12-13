"""ЛР1: сводные таблицы по результатам прогона и ручным оценкам.

Запуск: python src/summarize.py
Нужны results/raw_results.json, results/stability.json и results/manual_scores.csv
(оценки 0-2 по критериям: correctness, completeness, instruction, usefulness).
Результат: results/summary.csv, results/per_prompt.csv, results/stability_summary.csv
"""
import json
import re
from pathlib import Path

import pandas as pd

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
CRIT = ["correctness", "completeness", "instruction", "usefulness"]


def is_pure_json(text: str) -> bool:
    try:
        return isinstance(json.loads(text.strip()), dict)
    except (json.JSONDecodeError, AttributeError):
        return False


def is_table_only(text: str) -> bool:
    lines = [l for l in text.strip().splitlines() if l.strip()]
    return bool(lines) and all(l.strip().startswith("|") for l in lines)


def first_word_category(text: str) -> str:
    m = re.search(r"(норма|подозрительно|критично)", text.lower())
    return m.group(1) if m else "нет"


def main():
    raw = pd.DataFrame(json.loads((RES / "raw_results.json").read_text(encoding="utf-8"))["rows"])
    man = pd.read_csv(RES / "manual_scores.csv")
    df = raw.merge(man, on=["model", "prompt_id"], how="left")
    df["total"] = df[CRIT].sum(axis=1)
    df["answer_chars"] = df["answer"].fillna("").str.len()
    df[["model", "prompt_id", "type", "latency_s", "completion_tokens", "answer_chars", *CRIT, "total", "comment"]] \
        .to_csv(RES / "per_prompt.csv", index=False, encoding="utf-8-sig")

    summary = df.groupby("model", sort=False).agg(
        avg_total=("total", "mean"), **{f"avg_{c}": (c, "mean") for c in CRIT},
        avg_latency_s=("latency_s", "mean"), median_latency_s=("latency_s", "median"),
        max_latency_s=("latency_s", "max"), avg_completion_tokens=("completion_tokens", "mean"),
        avg_answer_chars=("answer_chars", "mean"), api_errors=("error", lambda s: s.notna().sum()),
    ).round(2)
    summary.to_csv(RES / "summary.csv", encoding="utf-8-sig")
    print(summary.T.to_string())

    st = pd.DataFrame(json.loads((RES / "stability.json").read_text(encoding="utf-8")))
    out = []
    for (model, pid), g in st.groupby(["model", "prompt_id"], sort=False):
        answers = g["answer"].fillna("")
        row = {"model": model, "prompt_id": pid, "repeats": len(g), "distinct_answers": answers.nunique(),
               "latency_mean_s": round(g["latency_s"].mean(), 2), "latency_std_s": round(g["latency_s"].std(), 2)}
        if pid == 2:
            row["check"] = "категория: " + ", ".join(answers.map(first_word_category))
        elif pid == 4:
            row["check"] = f"чистый JSON: {answers.map(is_pure_json).sum()}/{len(g)}"
        elif pid == 10:
            row["check"] = f"только таблица: {answers.map(is_table_only).sum()}/{len(g)}"
        out.append(row)
    stab = pd.DataFrame(out)
    stab.to_csv(RES / "stability_summary.csv", index=False, encoding="utf-8-sig")
    print(stab.to_string())


if __name__ == "__main__":
    main()

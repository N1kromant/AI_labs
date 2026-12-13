"""ЛР3: сводка по версиям промпта (ручные оценки + автоматические проверки).

Запуск: python src/summarize.py
Результат: results/summary_by_version.csv, results/score_table.csv
"""
from pathlib import Path

import pandas as pd

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
CRIT = ["task", "caution", "format", "completeness", "missing_data"]


def main():
    auto = pd.read_json(RES / "main_results.jsonl", lines=True)
    man = pd.read_csv(RES / "manual_scores.csv")
    df = man.merge(auto[["version", "test_id", "expected", "predicted", "json_ok", "latency_s", "completion_tokens"]],
                   on=["version", "test_id"])
    df["total"] = df[CRIT].sum(axis=1)
    df.pivot(index="test_id", columns="version", values="total").to_csv(RES / "score_table.csv", encoding="utf-8-sig")
    summary = df.groupby("version").agg(
        total_of_100=("total", "sum"), **{c: (c, "mean") for c in CRIT},
        robustness_T09=("robustness", "max"), json_valid=("json_ok", "sum"),
        label_matches_reference=("predicted", lambda s: (s == df.loc[s.index, "expected"]).sum()),
        latency_mean_s=("latency_s", "mean"), tokens_mean=("completion_tokens", "mean")).round(2)
    summary.to_csv(RES / "summary_by_version.csv", encoding="utf-8-sig")
    print(summary.T.to_string())
    print(df.pivot(index="test_id", columns="version", values="total").to_string())


if __name__ == "__main__":
    main()

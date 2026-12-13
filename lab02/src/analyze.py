"""ЛР2: разбор results/runs.jsonl по экспериментам.

Запуск: python src/analyze.py
Результат: results/analysis_<эксперимент>.csv и вывод в консоль.
"""
import json
import re
from pathlib import Path

import pandas as pd

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
RAG_STAGES = ["ingestion", "chunking", "embedding", "vector", "retrieval", "prompt", "generation"]


def names(text: str) -> tuple:
    """Названия сервисов из нумерованного списка «1. Название — пояснение»."""
    found = re.findall(r"^\s*\d+[.)]\s*\**«?([^—\-–:*«»]+?)»?\**\s*[—\-–:]", text or "", flags=re.M)
    return tuple(sorted(n.strip().lower() for n in found))


def strict_json(text: str):
    try:
        obj = json.loads((text or "").strip())
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def norm(v):
    return str(v).strip().lower().replace("ё", "е") if v is not None else None


def main():
    df = pd.read_json(RES / "runs.jsonl", lines=True)
    df["answer"] = df["answer"].fillna("")
    out = {}

    s = df[df.experiment == "system"].copy()
    s["points"] = s["answer"].str.count(r"(?m)^\s*(?:\d+[.)]|[-*•])\s")
    s["has_fgd"] = s["answer"].str.contains("Факты") & s["answer"].str.contains("Гипотезы") & s["answer"].str.contains("Действия")
    out["system"] = s.groupby("system_id").agg(latency_mean=("latency_s", "mean"), tokens_mean=("completion_tokens", "mean"),
                                               points=("points", lambda x: list(x)), fgd_format=("has_fgd", "sum"),
                                               distinct=("answer", "nunique")).round(2)

    for exp, key in (("temperature", "temperature"), ("top_p", "top_p")):
        g = df[df.experiment == exp].copy()
        g["names"] = g["answer"].map(names)
        out[exp] = g.groupby(key).agg(runs=("answer", "size"), distinct_texts=("answer", "nunique"),
                                      distinct_name_sets=("names", "nunique"),
                                      distinct_names_total=("names", lambda x: len({n for t in x for n in t})),
                                      latency_mean=("latency_s", "mean"), tokens_mean=("completion_tokens", "mean")).round(2)

    ln = df[df.experiment == "length"].copy()
    ln["stages_mentioned"] = ln["answer"].str.lower().map(lambda t: sum(st in t for st in RAG_STAGES))
    ln["chars"] = ln["answer"].str.len()
    out["length"] = ln[["max_tokens", "completion_tokens", "finish_reason", "stages_mentioned", "chars", "latency_s"]]

    sd = df[df.experiment == "seed"]
    out["seed"] = sd.groupby("model").agg(runs=("answer", "size"), distinct_texts=("answer", "nunique"),
                                          errors=("error", lambda x: x.notna().sum()))

    un = df[df.experiment == "unsupported"]
    out["unsupported"] = un[["model", "system_id", "error", "answer", "completion_tokens"]].assign(
        answer=lambda x: x["answer"].str.slice(0, 60), error=lambda x: x["error"].str.slice(0, 160))

    rs = df[df.experiment == "reasoning"]
    out["reasoning"] = rs.groupby("reasoning_effort").agg(latency_mean=("latency_s", "mean"),
                                                         reasoning_tokens=("reasoning_tokens", "mean"),
                                                         completion_tokens=("completion_tokens", "mean"),
                                                         has_fgd=("answer", lambda x: x.str.contains("Гипотезы").sum())).round(1)

    tests = {t["id"]: t["expected"] for t in json.loads((LAB / "data" / "extraction_tests.json").read_text(encoding="utf-8"))}
    sc = df[df.experiment == "scenario"].copy()
    keys = {"name", "department", "system", "problem", "urgency"}
    sc["parsed"] = sc["answer"].map(strict_json)
    sc["json_ok"] = sc["parsed"].notna()
    sc["keys_ok"] = sc["parsed"].map(lambda o: o is not None and set(o) == keys)
    sc["urgency_ok"] = sc.apply(lambda r: r["parsed"] is not None and norm(r["parsed"].get("urgency")) == tests[r["system_id"]]["urgency"], axis=1)
    sc["name_ok"] = sc.apply(lambda r: r["parsed"] is not None and norm(r["parsed"].get("name")) == norm(tests[r["system_id"]]["name"]), axis=1)
    sc[["model", "temperature", "system_id", "json_ok", "keys_ok", "urgency_ok", "name_ok", "answer"]] \
        .to_csv(RES / "analysis_scenario_rows.csv", index=False, encoding="utf-8-sig")
    out["scenario"] = sc.groupby(["model", "temperature"]).agg(n=("json_ok", "size"), json_ok=("json_ok", "sum"),
                                                               keys_ok=("keys_ok", "sum"), urgency_ok=("urgency_ok", "sum"),
                                                               name_ok=("name_ok", "sum"), latency_mean=("latency_s", "mean")).round(2)

    for name, table in out.items():
        table.to_csv(RES / f"analysis_{name}.csv", encoding="utf-8-sig")
        print(f"\n=== {name}\n{table.to_string()}")


if __name__ == "__main__":
    main()

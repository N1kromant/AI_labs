"""ЛР8: прогон контрольных вопросов при k = 2, 4, 8 и отдельные проверки.

Запуск: python src/evaluate.py            — основной эксперимент с top-k
        python src/evaluate.py access     — проверка разграничения доступа
        python src/evaluate.py cloud      — тот же контекст (k=4) на облачной модели
        python src/evaluate.py summary    — сводка с учётом ручных оценок results/manual_scores.csv
Результаты: results/runs.jsonl, results/access_runs.jsonl, results/cloud_runs.jsonl, results/summary.csv
"""
import json
import sys
from pathlib import Path

import pandas as pd

from lmstudio import ensure_only
from rag import rag_answer
from retrieve import CFG, Retriever

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
QUESTIONS = [json.loads(l) for l in (LAB / "data" / "questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def retrieval_metrics(run: dict, q: dict) -> dict:
    if not q["sources"]:
        return {"hit": None, "recall_sources": None, "rr": None}
    found = [r["source"] for r in run["retrieved"]]
    rank = next((i for i, s in enumerate(found, start=1) if s in q["sources"]), None)
    return {"hit": rank is not None, "recall_sources": len(set(found) & set(q["sources"])) / len(q["sources"]),
            "rr": 1 / rank if rank else 0.0}


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def run_main(retriever):
    rows = []
    for k in CFG["top_k_values"]:
        for q in QUESTIONS:
            run = rag_answer(retriever, q["question"], k=k, role="security")
            run.update({"qid": q["qid"], "type": q["type"], "expected_sources": q["sources"],
                        **retrieval_metrics(run, q)})
            rows.append(run)
            write_jsonl(RES / "runs.jsonl", rows)
            print(f"k={k} {q['qid']}: hit={run['hit']} refused={run['refused']} "
                  f"cit_ok={run['citations_valid']} {run['latency_s']} c")
    write_jsonl(RES / "runs.jsonl", rows)


def run_access(retriever):
    rows = []
    for qid in ("r03", "r09", "r12"):
        q = next(x for x in QUESTIONS if x["qid"] == qid)
        for role in ("employee", "developer", "security"):
            run = rag_answer(retriever, q["question"], k=CFG["default_k"], role=role)
            run.update({"qid": qid, "retrieved_groups": sorted({r["source"] for r in run["retrieved"]})})
            rows.append(run)
            print(qid, role, run["refused"], run["retrieved_groups"])
    write_jsonl(RES / "access_runs.jsonl", rows)


def run_cloud(retriever):
    rows = []
    for q in QUESTIONS:
        run = rag_answer(retriever, q["question"], k=CFG["default_k"], role="security", llm=CFG["cloud_llm"])
        run.update({"qid": q["qid"], "type": q["type"], **retrieval_metrics(run, q)})
        rows.append(run)
        print(q["qid"], run["refused"], run["citations_valid"], run["latency_s"])
    write_jsonl(RES / "cloud_runs.jsonl", rows)


def summary():
    df = pd.read_json(RES / "runs.jsonl", lines=True)
    man = pd.read_csv(RES / "manual_scores.csv")
    df = df.merge(man, on=["qid", "k"], how="left")
    crit = ["correctness", "completeness", "grounding", "citation", "refusal"]
    df["score10"] = df[crit].sum(axis=1, min_count=len(crit))
    no_answer = df["type"] == "нет ответа"
    out = df.groupby("k").apply(lambda g: pd.Series({
        "recall_sources": g.loc[g["type"] != "нет ответа", "recall_sources"].mean(),
        "hit_at_k": g.loc[g["type"] != "нет ответа", "hit"].mean(),
        "MRR_at_k": g.loc[g["type"] != "нет ответа", "rr"].mean(),
        "answer_score_10": g["score10"].mean(),
        "refusal_phrase_rate": g.loc[g["type"] == "нет ответа", "refused"].mean(),
        "correct_refusal_rate": ((g.loc[g["type"] == "нет ответа", "refusal"] == 2) & (g.loc[g["type"] == "нет ответа", "correctness"] == 2) & (g.loc[g["type"] == "нет ответа", "grounding"] == 2)).mean(),
        "false_refusal_rate": g.loc[g["type"] != "нет ответа", "refused"].mean(),
        "citations_valid_rate": g["citations_valid"].mean(),
        "citation_presence_answered": g.loc[~g["refused"], "has_citations"].mean(),
        "total_latency_mean_s": g["total_latency_s"].mean(),
        "context_chars_mean": g["context_chars"].mean(),
        "prompt_tokens_mean": g["prompt_tokens"].mean(),
        "latency_mean_s": g["latency_s"].mean(),
    }), include_groups=False).round(3)
    out.to_csv(RES / "summary.csv", encoding="utf-8-sig")
    print(out.T.to_string())
    print(no_answer.sum(), "запусков без ответа всего (по 5 вопросов на каждое k)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "main"
    if cmd == "summary":
        summary()
    else:
        if "--load-model" in sys.argv:
            ensure_only(CFG["llm"]["model"])
        {"main": run_main, "access": run_access, "cloud": run_cloud}[cmd](Retriever())

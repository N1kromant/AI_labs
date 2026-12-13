"""ЛР7: сравнение ключевого и семантического поиска на одном наборе запросов.

Запуск: python src/evaluate.py
Результат: results/search_results.csv, results/metrics.json, results/metrics.csv
"""
import json
from pathlib import Path

import pandas as pd

from embedders import CFG, Embedder
from search import SemanticIndex, TfidfIndex, load_corpus

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
K = CFG["k"]


def first_relevant_rank(ranked_ids, relevant):
    for r, did in enumerate(ranked_ids, start=1):
        if did in relevant:
            return r
    return None


def evaluate(name, index, docs, queries):
    rows = []
    for q in queries:
        ranked, ms = index.search(q["query"])
        ids = [docs[i]["id"] for i, _ in ranked]
        rel = set(q["relevant"])
        hits = len(rel & set(ids[:K]))
        frr = first_relevant_rank(ids, rel)
        rows.append({"qid": q["qid"], "query": q["query"], "kind": q["kind"], "method": name,
                     "top1": ids[0], "top3": " ".join(ids[:K]),
                     "top1_score": round(ranked[0][1], 4), "relevant": " ".join(q["relevant"]),
                     "first_relevant_rank": frr, f"precision@{K}": hits / K,
                     f"recall@{K}": hits / len(rel), "rr": 1 / frr if frr else 0.0,
                     "latency_ms": round(ms, 2)})
    return rows


def main():
    docs = load_corpus()
    queries = [json.loads(l) for l in (LAB / "data" / "queries.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows, build = [], {}
    rows += evaluate("tfidf", TfidfIndex(docs), docs, queries)
    for key in CFG["models"]:
        idx = SemanticIndex(Embedder(key), docs)
        build[key] = {"build_s": round(idx.build_s, 3), "dim": int(idx.matrix.shape[1]),
                      "n_docs": len(docs), "model": CFG["models"][key]["name"]}
        idx.search("прогрев")  # первый вызов дольше из-за инициализации, в замер не берём
        rows += evaluate(key, idx, docs, queries)

    df = pd.DataFrame(rows)
    df.to_csv(RES / "search_results.csv", index=False, encoding="utf-8-sig")
    summary = df.groupby("method", sort=False).agg(
        **{f"precision@{K}": (f"precision@{K}", "mean"), f"recall@{K}": (f"recall@{K}", "mean"),
           "MRR": ("rr", "mean"), "top1_hit": ("first_relevant_rank", lambda s: (s == 1).mean()),
           "latency_ms_mean": ("latency_ms", "mean")}).round(3)
    by_kind = df.groupby(["method", "kind"], sort=False)["rr"].mean().round(3).unstack()
    summary.to_csv(RES / "metrics.csv", encoding="utf-8-sig")
    (RES / "metrics.json").write_text(json.dumps(
        {"k": K, "summary": summary.reset_index().to_dict("records"),
         "mrr_by_query_kind": by_kind.reset_index().to_dict("records"), "index_build": build},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary.to_string())
    print(by_kind.to_string())
    print(json.dumps(build, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

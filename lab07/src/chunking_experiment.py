"""ЛР7: как размер фрагмента влияет на поиск по длинным документам.

Запуск: python src/chunking_experiment.py
Фрагмент считается релевантным, если он покрывает середину эталонной фразы-ответа.
Результат: results/chunking_results.csv, results/chunking_metrics.csv
"""
import json
from pathlib import Path

import pandas as pd

from chunking import make_chunks
from embedders import CFG, Embedder
from search import SemanticIndex, TfidfIndex

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"
K = CFG["k"]


def main():
    doc_dir = LAB / CFG["chunking"]["documents_dir"]
    texts = {p.name: p.read_text(encoding="utf-8") for p in doc_dir.glob("*.md")}
    queries = [json.loads(l) for l in (LAB / "data" / "chunk_queries.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    emb = Embedder(CFG["main_model"])
    rows, stats = [], []
    for scheme_name, scheme in CFG["chunking"]["schemes"].items():
        chunks = make_chunks(doc_dir, scheme)
        indexes = {"tfidf": TfidfIndex(chunks), CFG["main_model"]: SemanticIndex(emb, chunks)}
        stats.append({"scheme": scheme_name, "n_chunks": len(chunks),
                      "avg_chunk_chars": round(sum(len(c["text"]) for c in chunks) / len(chunks)),
                      "build_s": round(indexes[CFG["main_model"]].build_s, 3)})
        for q in queries:
            pos = texts[q["doc"]].index(q["key"])
            mid = pos + len(q["key"]) // 2
            relevant = {i for i, c in enumerate(chunks) if c["source"] == q["doc"] and c["start"] <= mid < c["end"]}
            for method, idx in indexes.items():
                ranked, ms = idx.search(q["query"])
                order = [i for i, _ in ranked]
                rank = next((r for r, i in enumerate(order, start=1) if i in relevant), None)
                rows.append({"scheme": scheme_name, "method": method, "qid": q["qid"],
                             "first_relevant_rank": rank, "hit@3": bool(rank and rank <= K),
                             "rr": 1 / rank if rank else 0.0,
                             "doc_hit@3": any(chunks[i]["source"] == q["doc"] for i in order[:K]),
                             "context_chars@3": sum(len(chunks[i]["text"]) for i in order[:K]),
                             "top1": chunks[order[0]]["chunk_id"], "latency_ms": round(ms, 2)})
    df = pd.DataFrame(rows)
    df.to_csv(RES / "chunking_results.csv", index=False, encoding="utf-8-sig")
    summary = df.groupby(["scheme", "method"], sort=False).agg(
        hit_at_3=("hit@3", "mean"), MRR=("rr", "mean"), doc_hit_at_3=("doc_hit@3", "mean"),
        context_chars_at_3=("context_chars@3", "mean")).round(3).reset_index()
    summary = summary.merge(pd.DataFrame(stats), on="scheme")
    summary.to_csv(RES / "chunking_metrics.csv", index=False, encoding="utf-8-sig")
    print(summary.to_string())


if __name__ == "__main__":
    main()

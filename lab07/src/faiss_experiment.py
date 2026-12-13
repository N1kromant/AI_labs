"""ЛР7, доп. эксперимент: перенос эмбеддингов в FAISS и проверка на большем числе векторов.

Запуск: python src/faiss_experiment.py
1) на учебном корпусе: совпадают ли top-3 у NumPy и FAISS и какое время поиска;
2) на 10 000 случайных векторов той же размерности: точный поиск NumPy и FAISS Flat
   против приближённого HNSW (время и доля совпавших соседей).
Результат: results/faiss_metrics.json
"""
import json
import time
from pathlib import Path

import faiss
import numpy as np

from embedders import CFG, Embedder
from search import load_corpus

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"


def timed(fn, n=1):
    t0 = time.perf_counter()
    for _ in range(n):
        out = fn()
    return out, (time.perf_counter() - t0) / n * 1000


def main():
    docs = load_corpus()
    queries = [json.loads(l)["query"] for l in (LAB / "data" / "queries.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    emb = Embedder(CFG["main_model"])
    X = emb.docs([d["title"] + ". " + d["text"] for d in docs]).astype(np.float32)
    Q = np.stack([emb.query(q) for q in queries]).astype(np.float32)

    index = faiss.IndexFlatIP(X.shape[1])  # скалярное произведение = косинус для нормированных
    index.add(X)
    same, t_np, t_fs = 0, [], []
    for q in Q:
        np_top, ms1 = timed(lambda: np.argsort(-(X @ q))[:3], 200)
        (_, fs_top), ms2 = timed(lambda: index.search(q[None, :], 3), 200)
        same += list(np_top) == list(fs_top[0])
        t_np.append(ms1)
        t_fs.append(ms2)
    small = {"n_vectors": len(X), "dim": int(X.shape[1]), "top3_identical_queries": f"{same}/{len(Q)}",
             "numpy_ms": round(float(np.mean(t_np)), 4), "faiss_flat_ms": round(float(np.mean(t_fs)), 4)}

    # масштабный тест на синтетических векторах
    rng = np.random.default_rng(42)
    N, d = 10_000, X.shape[1]
    big = rng.standard_normal((N, d)).astype(np.float32)
    big /= np.linalg.norm(big, axis=1, keepdims=True)
    qs = rng.standard_normal((50, d)).astype(np.float32)
    qs /= np.linalg.norm(qs, axis=1, keepdims=True)

    exact, t_numpy = timed(lambda: np.argsort(-(qs @ big.T), axis=1)[:, :10])
    flat = faiss.IndexFlatIP(d)
    flat.add(big)
    (_, flat_ids), t_flat = timed(lambda: flat.search(qs, 10))
    hnsw = faiss.IndexHNSWFlat(d, 32, faiss.METRIC_INNER_PRODUCT)
    _, t_build = timed(lambda: hnsw.add(big))
    hnsw.hnsw.efSearch = 64
    (_, hnsw_ids), t_hnsw = timed(lambda: hnsw.search(qs, 10))
    recall = np.mean([len(set(exact[i]) & set(hnsw_ids[i])) / 10 for i in range(len(qs))])
    large = {"n_vectors": N, "dim": d, "n_queries": len(qs),
             "numpy_exact_ms_per_query": round(t_numpy / len(qs), 3),
             "faiss_flat_ms_per_query": round(t_flat / len(qs), 3),
             "faiss_hnsw_ms_per_query": round(t_hnsw / len(qs), 3),
             "hnsw_build_s": round(t_build / 1000, 2),
             "hnsw_recall@10_vs_exact": round(float(recall), 3),
             "flat_matches_numpy": bool(all(set(flat_ids[i]) == set(exact[i]) for i in range(len(qs))))}
    out = {"corpus": small, "synthetic_10k": large}
    (RES / "faiss_metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

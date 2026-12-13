"""Семантический поиск (косинус по нормированным векторам) и базовая линия TF-IDF.

Пример: python src/search.py "что делать если украли пароль"
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

LAB = Path(__file__).resolve().parents[1]


def load_corpus():
    return [json.loads(l) for l in (LAB / "data" / "corpus.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


class SemanticIndex:
    def __init__(self, embedder, docs: list[dict], text_key: str = "text"):
        self.embedder, self.docs = embedder, docs
        t0 = time.perf_counter()
        self.matrix = embedder.docs([d.get("title", "") + ". " + d[text_key] if "title" in d else d[text_key]
                                     for d in docs])
        self.build_s = time.perf_counter() - t0

    def search(self, query: str, k: int | None = None):
        if k is not None and k <= 0:
            raise ValueError("k must be positive")
        t0 = time.perf_counter()
        q = self.embedder.query(query)
        scores = self.matrix @ q  # косинус, т.к. векторы нормированы
        order = np.argsort(-scores)
        ms = (time.perf_counter() - t0) * 1000
        return [(int(i), float(scores[i])) for i in (order if k is None else order[:k])], ms


class TfidfIndex:
    """Ключевой поиск: TF-IDF по словам, без лемматизации."""

    def __init__(self, docs: list[dict], text_key: str = "text"):
        self.docs = docs
        self.vec = TfidfVectorizer(lowercase=True, token_pattern=r"(?u)\b\w\w+\b")
        self.matrix = self.vec.fit_transform([d.get("title", "") + ". " + d[text_key] for d in docs])

    def search(self, query: str, k: int | None = None):
        if k is not None and k <= 0:
            raise ValueError("k must be positive")
        t0 = time.perf_counter()
        scores = (self.matrix @ self.vec.transform([query]).T).toarray().ravel()
        # при равных оценках (например, все нули) порядок по номеру документа
        order = np.lexsort((np.arange(len(scores)), -scores))
        ms = (time.perf_counter() - t0) * 1000
        return [(int(i), float(scores[i])) for i in (order if k is None else order[:k])], ms


if __name__ == "__main__":
    from embedders import Embedder, CFG
    docs = load_corpus()
    idx = SemanticIndex(Embedder(CFG["main_model"]), docs)
    query = " ".join(sys.argv[1:]) or "что делать если украли пароль"
    ranked, ms = idx.search(query)
    print(f"Запрос: {query}  ({ms:.1f} мс)")
    for rank, (i, s) in enumerate(ranked[:5], start=1):
        print(f"{rank}. {docs[i]['id']} {s:.3f}  {docs[i]['title']}")

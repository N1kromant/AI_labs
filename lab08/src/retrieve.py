"""ЛР8, шаг 2: семантический поиск по фрагментам с фильтрацией по правам доступа."""
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

LAB = Path(__file__).resolve().parents[1]
CFG = json.loads((LAB / "config" / "config.json").read_text(encoding="utf-8"))
ACCESS = json.loads((LAB / "data" / "access.json").read_text(encoding="utf-8"))


class Retriever:
    def __init__(self):
        self.chunks = [json.loads(l) for l in (LAB / "data" / "corpus.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        self.model = SentenceTransformer(CFG["embedding_model"], device="cpu", revision=CFG.get("embedding_revision"), trust_remote_code=False)
        self.matrix = self.model.encode([CFG["doc_prefix"] + c["text"] for c in self.chunks],
                                        normalize_embeddings=True)

    def retrieve(self, query: str, k: int = 4, role: str | None = None) -> list[dict]:
        if k <= 0:
            raise ValueError("k must be positive")
        role = role or "employee"
        if role not in ACCESS["roles"]:
            raise ValueError("unknown role")
        q = self.model.encode([CFG["query_prefix"] + query], normalize_embeddings=True)[0]
        scores = self.matrix @ q
        # фильтр прав применяется ДО отбора top-k: недоступный фрагмент
        # не попадает ни в контекст LLM, ни в список источников
        allowed = set(ACCESS["roles"][role])
        out = []
        for i in np.argsort(-scores):
            c = self.chunks[i]
            if allowed is not None and c["access_group"] not in allowed:
                continue
            out.append({"chunk_id": c["chunk_id"], "source": c["source"], "section": c["section"],
                        "access_group": c["access_group"], "text": c["text"], "score": round(float(scores[i]), 4)})
            if len(out) == k:
                break
        return out

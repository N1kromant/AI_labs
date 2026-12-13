"""Получение эмбеддингов: локально через sentence-transformers или через LM Studio."""
import json
import os
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
CFG = json.loads((LAB / "config" / "config.json").read_text(encoding="utf-8"))


class Embedder:
    def __init__(self, key: str):
        self.key = key
        self.spec = CFG["models"][key]
        if self.spec["backend"] == "sentence-transformers":
            from sentence_transformers import SentenceTransformer
            # модель работает на CPU: корпус маленький, а видеокарта занята LLM
            self.model = SentenceTransformer(self.spec["name"], device="cpu", revision=self.spec.get("revision"), trust_remote_code=False)
        else:
            from openai import OpenAI
            self.client = OpenAI(base_url=os.getenv("LLM_BASE_URL", "http://localhost:1234/v1"),
                                 api_key=os.getenv("LLM_API_KEY", "lm-studio"))

    def _encode(self, texts: list[str]) -> np.ndarray:
        if self.spec["backend"] == "sentence-transformers":
            return self.model.encode(texts, normalize_embeddings=True, batch_size=16)
        resp = self.client.embeddings.create(model=self.spec["name"], input=texts)
        vecs = np.array([d.embedding for d in resp.data], dtype=np.float32)
        # LM Studio возвращает ненормированные векторы — нормируем сами,
        # чтобы скалярное произведение было косинусным сходством
        return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)

    def docs(self, texts: list[str]) -> np.ndarray:
        return self._encode([self.spec["doc_prefix"] + t for t in texts])

    def query(self, text: str) -> np.ndarray:
        return self._encode([self.spec["query_prefix"] + text])[0]

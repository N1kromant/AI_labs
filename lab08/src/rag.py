"""ЛР8: полный RAG-конвейер — поиск, контекст, генерация, проверка ссылок.

Пример: python src/rag.py "Сколько аппрувов нужно для MR в main?" --role developer --k 4
"""
import argparse
import json
import re
from pathlib import Path

from llm_client import ask
from prompt import SYSTEM_PROMPT, build_context, build_user_message
from retrieve import CFG, Retriever

LAB = Path(__file__).resolve().parents[1]


def check_citations(answer: str, n_context: int) -> dict:
    """Все ли [S#] из ответа реально были в контексте."""
    cited = sorted({int(x) for x in re.findall(r"\[S(\d+)\]", answer)})
    return {"cited": cited, "has_citations": bool(cited), "citations_valid": all(1 <= c <= n_context for c in cited)}


def rag_answer(retriever: Retriever, question: str, k: int = 4, role: str | None = None,
               llm: dict | None = None) -> dict:
    import time
    from datetime import datetime, timezone
    started = time.perf_counter()
    role = role or "employee"
    llm = llm or CFG["llm"]
    retrieved = retriever.retrieve(question, k=k, role=role)
    context = build_context(retrieved)
    res = ask(llm["provider"], llm["model"], build_user_message(question, context),
              system=SYSTEM_PROMPT, **llm["params"])
    return {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "question": question, "k": k, "role": role, "llm": llm["model"],
            "retrieved": [{x: r[x] for x in ("chunk_id", "source", "section", "access_group", "text", "score")} for r in retrieved],
            "context": context, "system_prompt": SYSTEM_PROMPT, "generation_params": llm["params"],
            "total_latency_s": round(time.perf_counter()-started,3),
            "finish_reason": res["finish_reason"], "model_reported": res["model_reported"],
            "context_chars": len(context), "answer": res["answer"], "latency_s": res["latency_s"],
            "prompt_tokens": res["prompt_tokens"], "completion_tokens": res["completion_tokens"],
            "refused": CFG["refusal_phrase"].lower() in res["answer"].lower(),
            **check_citations(res["answer"], len(retrieved))}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--k", type=int, default=CFG["default_k"])
    ap.add_argument("--role", default="employee", choices=[ "employee", "developer", "security"])
    a = ap.parse_args()
    out = rag_answer(Retriever(), a.question, k=a.k, role=a.role)
    print(out["answer"], "\n\nИсточники:")
    for i, r in enumerate(out["retrieved"], start=1):
        print(f"  [S{i}] {r['source']} / {r['section']} (score {r['score']})")

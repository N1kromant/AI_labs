"""ЛР8, шаг 1: документы -> фрагменты с метаданными -> data/corpus.jsonl.

Запуск: python src/ingest.py
Каждый фрагмент — один раздел регламента. Группа доступа берётся из data/access.json.
"""
import json
import re
from pathlib import Path

from chunking import make_chunks

LAB = Path(__file__).resolve().parents[1]
CFG = json.loads((LAB / "config" / "config.json").read_text(encoding="utf-8"))
ACCESS = json.loads((LAB / "data" / "access.json").read_text(encoding="utf-8"))


def main():
    chunks = make_chunks(LAB / "data" / "documents", CFG["chunking"])
    with open(LAB / "data" / "corpus.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            body = c["text"].split("\n", 1)[1] if "\n" in c["text"] else c["text"]
            m = re.match(r"##\s*(.+)", body)
            c["section"] = m.group(1).strip() if m else "Вводная часть"
            c["access_group"] = ACCESS["documents"][c["source"]]
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"{len(chunks)} фрагментов из {len(set(c['source'] for c in chunks))} документов")


if __name__ == "__main__":
    main()

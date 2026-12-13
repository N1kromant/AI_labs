"""Разбиение длинных документов на фрагменты: по размеру с перекрытием или по разделам."""
import re
from pathlib import Path


def chunk_by_size(text: str, size: int, overlap: int) -> list[tuple[int, int]]:
    """Возвращает границы фрагментов (start, end). Конец по возможности
    переносится на ближайший конец предложения или строки, чтобы не резать слова."""
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("require size > 0 and 0 <= overlap < size")
    spans, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[start + size // 2:end]
            cut = max(window.rfind(". "), window.rfind("\n"))
            if cut != -1:
                end = start + size // 2 + cut + 1
        spans.append((start, end))
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return spans


def chunk_by_section(text: str) -> list[tuple[int, int]]:
    """Один фрагмент = один раздел «## ...» (вводная часть до первого раздела — отдельно)."""
    starts = [m.start() for m in re.finditer(r"^## ", text, flags=re.M)]
    bounds = ([0] if not starts or starts[0] > 0 else []) + starts + [len(text)]
    return [(a, b) for a, b in zip(bounds, bounds[1:]) if text[a:b].strip()]


def make_chunks(doc_dir: Path, scheme: dict) -> list[dict]:
    chunks = []
    for path in sorted(doc_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        spans = chunk_by_section(text) if scheme.get("by_section") else \
            chunk_by_size(text, scheme["size"], scheme["overlap"])
        for n, (a, b) in enumerate(spans, start=1):
            chunks.append({"chunk_id": f"{path.stem}#{n}", "source": path.name, "start": a, "end": b,
                           # название документа добавляем к фрагменту: без него кусок теряет контекст
                           "text": f"{title}\n{text[a:b].strip()}"})
    return chunks

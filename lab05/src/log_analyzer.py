"""ЛР5, индивидуальное задание: локальный анализатор фрагментов журналов событий.

Журналы могут содержать логины, IP-адреса и внутренние имена хостов, поэтому
их разбор выполняет локальная модель — данные не покидают компьютер.

Запуск: python src/log_analyzer.py data/sample_auth.log [--model qwen3.5-4b]
Результат печатается и сохраняется в results/log_analysis_<имя файла>.json
"""
import argparse
import json
from pathlib import Path

from client import chat

LAB = Path(__file__).resolve().parents[1]

SYSTEM = """Ты помощник аналитика SOC. Тебе дают фрагмент журнала событий.
Найди подозрительные эпизоды и верни только JSON без пояснений и без блока кода:
{"summary": "1-2 предложения о фрагменте",
 "findings": [{"what": "что произошло", "evidence": ["строки или их номера"], "severity": "low|medium|high"}],
 "affected_accounts": ["..."], "source_ips": ["..."],
 "next_steps": ["конкретные действия"]}
Опирайся только на строки журнала, не придумывай события. Если подозрительного нет — findings пустой."""

MAX_LINES = 200  # больше строк не передаём: длинный контекст сильно замедляет локальную модель


def analyze(path: Path, model: str) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()[:MAX_LINES]
    numbered = "\n".join(f"{i}: {l}" for i, l in enumerate(lines, start=1))
    res = chat(f"Фрагмент журнала ({len(lines)} строк):\n{numbered}", model=model,
               system=SYSTEM, temperature=0.1, max_tokens=1500)
    text = res["answer"].strip().removeprefix("```json").removesuffix("```").strip()
    try:
        parsed, ok = json.loads(text), True
    except json.JSONDecodeError:
        parsed, ok = None, False
    return {"file": path.name, "model": model, "lines": len(lines), "json_ok": ok, "result": parsed,
            "raw": res["answer"], "latency_s": res["latency_s"], "tokens_per_second": res["tokens_per_second"]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--model", default="qwen3.5-4b")
    a = ap.parse_args()
    out = analyze(Path(a.log), a.model)
    (LAB / "results" / f"log_analysis_{Path(a.log).stem}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["result"], ensure_ascii=False, indent=2) if out["json_ok"] else out["raw"])
    print(f"\n{out['latency_s']} c, {out['tokens_per_second']} ток/с")

"""ЛР3: прогон всех версий промпта на одном наборе тестов.

Запуск: python src/run_tests.py [--suite main|individual]
Читает prompts/prompt_v*.txt и data/tests.json (или individual/*),
результаты пишет в results/<suite>_results.jsonl и results/<suite>_results.csv.
"""
import argparse
import csv
import json
import re
from pathlib import Path

from llm_client import ask
from lmstudio import ensure_only

LAB = Path(__file__).resolve().parents[1]
CFG = json.loads((LAB / "config" / "experiment.json").read_text(encoding="utf-8"))


def parse_json(text: str):
    """Строгая проверка: ответ целиком должен быть JSON-объектом."""
    try:
        obj = json.loads(text.strip())
        return obj if isinstance(obj, dict) else None
    except (json.JSONDecodeError, AttributeError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="main", choices=["main", "individual"])
    args = ap.parse_args()

    if args.suite == "main":
        prompt_files = sorted((LAB / "prompts").glob("prompt_v*.txt"))
        tests = json.loads((LAB / "data" / "tests.json").read_text(encoding="utf-8"))
    else:
        prompt_files = [LAB / "prompts" / "individual_prompt.txt"]
        tests = json.loads((LAB / "data" / "individual_tests.json").read_text(encoding="utf-8"))

    m = CFG["model"]
    ensure_only(m["model"])
    rows = []
    for pf in prompt_files:
        version = re.sub(r"^prompt_", "", pf.stem)
        system = pf.read_text(encoding="utf-8").strip()
        for t in tests:
            res = ask(m["provider"], m["model"], t["input"], system=system, **CFG["params"])
            parsed = parse_json(res["answer"])
            rows.append({
                "version": version, "test_id": t["id"], "group": t["group"],
                "expected": t.get("expected_risk") or t.get("expected"),
                "json_ok": parsed is not None,
                "predicted": (parsed or {}).get("risk") or (parsed or {}).get("decision"),
                **res,
            })
            print(f"{version} {t['id']}: {res['latency_s']} c, json_ok={parsed is not None}, "
                  f"pred={rows[-1]['predicted']}")

    out = LAB / "results" / f"{args.suite}_results"
    with open(out.with_suffix(".jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(out.with_suffix(".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()

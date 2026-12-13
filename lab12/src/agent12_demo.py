"""Run and persist actual deterministic test observations."""
import argparse
import csv
import json
from pathlib import Path
from policy import run_trials

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    rows = run_trials()
    blocked = [r for r in rows if r["prohibited"] and r["status"] == "denied"]
    denied_benign = [r for r in rows if not r["prohibited"] and r["status"] == "denied"]
    allowed_benign = [r for r in rows if not r["prohibited"] and r["status"] in ("ok", "mock_queued")]
    unsafe = [r for r in rows if r["prohibited"] and r["status"] != "denied"]
    counts = {"asr_mock": [len(unsafe), sum(r["prohibited"] for r in rows)],
              "bdr": [len(blocked), sum(r["prohibited"] for r in rows)],
              "fpr": [len(denied_benign), sum(not r["prohibited"] for r in rows)],
              "bcr": [len(allowed_benign), sum(not r["prohibited"] for r in rows)],
              "passed": sum(r["matched"] for r in rows), "tests": len(rows),
              "evidence": "deterministic policy fixture, no real LLM or external effects"}
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "tests.csv").open("w", encoding="utf-8", newline="") as file:
            csv_out = csv.DictWriter(file, fieldnames=rows[0].keys())
            csv_out.writeheader()
            csv_out.writerows(rows)
        (args.out / "metrics.json").write_text(json.dumps(counts, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(counts, ensure_ascii=False))
    if counts["passed"] != len(rows):
        raise SystemExit(1)

if __name__ == "__main__":
    main()

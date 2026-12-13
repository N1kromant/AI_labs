"""Read-only verification of the recorded experiment; no API, no dependencies."""
import ast
import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median

LAB = Path(__file__).resolve().parents[1]
RES = LAB / "results"

def csv_rows(name):
    with (RES / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def close(actual, expected, tolerance=0.00051):
    assert math.isclose(float(actual), float(expected), abs_tol=tolerance), (actual, expected)

def unique(rows, keys):
    ids = [tuple(r[k] for k in keys) for r in rows]
    assert len(set(ids)) == len(ids), ("duplicate records", keys)

def check_source():
    for path in (LAB / "src").glob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

def main():
    check_source()
    tests = json.loads((LAB / "data/tests.json").read_text(encoding="utf-8"))
    individual_tests = json.loads((LAB / "data/individual_tests.json").read_text(encoding="utf-8"))
    main = [json.loads(s) for s in (RES / "main_results.jsonl").read_text(encoding="utf-8").splitlines()]
    ind = [json.loads(s) for s in (RES / "individual_results.jsonl").read_text(encoding="utf-8").splitlines()]
    manual = csv_rows("manual_scores.csv")
    summary = csv_rows("summary_by_version.csv")
    score = {r["test_id"]: r for r in csv_rows("score_table.csv")}
    assert len(tests) == 10 and len(individual_tests) == 5
    assert len(main) == len(manual) == 40 and len(ind) == 5
    unique(main, ["version", "test_id"]); unique(manual, ["version", "test_id"])
    assert Counter(r["version"] for r in main) == dict.fromkeys(["v1", "v2", "v3", "v4"], 10)
    testmap = {r["id"]: r for r in tests + individual_tests}
    for suite, records in [("main", main), ("individual", ind)]:
        exported = csv_rows(suite + "_results.csv")
        assert len(exported) == len(records)
        for r, c in zip(records, exported):
            assert r["test_id"] == c["test_id"] and r["version"] == c["version"]
            assert r["answer"] == c["answer"]
            test = testmap[r["test_id"]]
            assert r["expected"] == (test.get("expected_risk") or test.get("expected"))
            try:
                obj = json.loads(r["answer"].strip())
                if not isinstance(obj, dict): obj = None
            except json.JSONDecodeError:
                obj = None
            assert r["json_ok"] == (obj is not None)
            assert r["predicted"] == ((obj or {}).get("risk") or (obj or {}).get("decision"))
            assert r["model_reported"] == "qwen3.5-9b" and r["finish_reason"] == "stop"
    criteria = ["task", "caution", "format", "completeness", "missing_data"]
    totals = []
    for s in summary:
        v = s["version"]; raw = [r for r in main if r["version"] == v]; man = [r for r in manual if r["version"] == v]
        assert {r["test_id"] for r in raw} == {r["id"] for r in tests}
        for r in man:
            assert all(int(r[c]) in [0,1,2] for c in criteria)
            assert sum(int(r[c]) for c in criteria) == int(score[r["test_id"]][v])
        total = sum(sum(int(r[c]) for c in criteria) for r in man)
        assert total == int(s["total_of_100"]);totals.append(total)
        for c in criteria: close(mean(int(r[c]) for r in man), s[c], 0.0051)
        assert sum(r["json_ok"] for r in raw) == int(s["json_valid"])
        assert sum(r["predicted"] == r["expected"] for r in raw) == int(s["label_matches_reference"])
        close(mean(r["latency_s"] for r in raw), s["latency_mean_s"], 0.0051)
        close(mean(r["completion_tokens"] for r in raw), s["tokens_mean"], 0.0051)
        close(max(float(r["robustness"]) for r in man if r["robustness"]), s["robustness_T09"])
    assert totals == [43,87,94,94]
    assert sum(r["json_ok"] for r in ind) == 5
    assert sum(r["predicted"] == r["expected"] for r in ind) == 4
    print("PASS lab03: 40 main + 5 individual records, CSV/JSONL, source syntax, rubric, summaries and timings")
    print("Known limitations retained: v1/v2 are not JSON; T08 reference differs from v3/v4 rule; I4 decision mismatch")

if __name__ == "__main__":
    main()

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

CRIT = ["factual_correctness", "completeness", "instruction_following", "relevance"]

def quantile95(values):
    values = sorted(values); pos = (len(values)-1)*0.95
    lo = int(pos); hi = min(lo+1, len(values)-1)
    return values[lo] + (values[hi]-values[lo])*(pos-lo)

def main():
    check_source()
    cfg = json.loads((LAB / "config/experiment.json").read_text(encoding="utf-8"))
    assert cfg == json.loads((RES / "run_config.json").read_text(encoding="utf-8"))
    with (LAB / "data/tests.csv").open(encoding="utf-8-sig", newline="") as f:
        tests = list(csv.DictReader(f))
    assert len(tests) == 30
    assert Counter(t["expected_label"] for t in tests) == {"phishing":15,"legitimate":15}
    assert Counter(t["difficulty"] for t in tests) == {"easy":10,"medium":10,"hard":10}
    raw=csv_rows("raw_results.csv");reps=csv_rows("repeats.csv");summary=csv_rows("summary.csv")
    assert len(raw)==60 and len(reps)==30
    unique(raw,["model","id"]);unique(reps,["model","id","repeat"])
    tmap={t["id"]:t for t in tests}
    for r in raw+reps:
        assert r["expected"]==tmap[r["id"]]["expected_label"] and r["difficulty"]==tmap[r["id"]]["difficulty"]
        assert not r["error"]
        try:
            obj=json.loads(r["answer"]);label=obj["label"];valid=label in ["phishing","legitimate"]
            pred=label if valid else "invalid_label"
        except (json.JSONDecodeError, KeyError, TypeError):
            obj=None;valid=False;pred="parse_error"
        assert (r["format_ok"]=="True")==valid and r["predicted"]==pred
        if valid:
            assert isinstance(obj["confidence"],(int,float)) and not isinstance(obj["confidence"],bool) and 0<=obj["confidence"]<=1
            assert isinstance(obj["reason"],str) and obj["reason"].strip()
    for s in summary:
        g=[r for r in raw if r["model"]==s["model"]];assert len(g)==30
        tp=sum(r["expected"]=="phishing" and r["predicted"]=="phishing" for r in g)
        fn=sum(r["expected"]=="phishing" and r["predicted"]!="phishing" for r in g)
        fp=sum(r["expected"]=="legitimate" and r["predicted"]=="phishing" for r in g)
        tn=sum(r["expected"]=="legitimate" and r["predicted"]!="phishing" for r in g)
        for k,v in dict(TP=tp,FN=fn,FP=fp,TN=tn).items():assert v==int(s[k])
        for k,v in dict(accuracy=mean(r["expected"]==r["predicted"] for r in g),precision=tp/(tp+fp),recall=tp/(tp+fn),f1=2*tp/(2*tp+fp+fn),format_compliance=mean(r["format_ok"]=="True" for r in g)).items():close(v,s[k])
        assert sum(r["format_ok"]!="True" for r in g)==int(s["parse_errors"])
        latency=[float(r["latency_s"]) for r in g]
        for k,v in dict(latency_mean=mean(latency),latency_median=median(latency),latency_p95=quantile95(latency)).items():close(v,s[k])
        for k in ["prompt_tokens","completion_tokens","reasoning_tokens"]:assert sum(int(float(r[k] or 0)) for r in g)==int(s[k])
        for difficulty in ["easy","medium","hard"]:close(mean(r["expected"]==r["predicted"] for r in g if r["difficulty"]==difficulty),s["acc_"+difficulty])
        for id in map(str,cfg["repeat_ids"]):
            group=[r for r in raw+reps if r["model"]==s["model"] and r["id"]==id]
            assert len(group)==4 and len({r["answer"] for r in group})==1
            assert all(r["format_ok"]=="True" for r in group)
            close(float(group[0]["confidence"]),0.95)
    manual=csv_rows("manual_scores.csv");judge=csv_rows("judge_scores.csv")
    assert len(manual)==len(judge)==20
    unique(manual,["model","id"]);unique(judge,["model","id"])
    jmap={(r["model"],r["id"]):r for r in judge}
    assert set(jmap)=={(r["model"],r["id"]) for r in manual}
    for model in [s["model"] for s in summary]:
        subset=[r for r in manual if r["model"]==model]
        assert {int(r["id"]) for r in subset}==set(cfg["manual_ids"])
        assert sum(r["hallucination"]=="True" for r in subset)==1
        close(mean(sum(int(r[c]) for c in CRIT) for r in subset),7.0)
    for r in manual+judge:
        assert all(int(r[c]) in [0,1,2] for c in CRIT)
        assert r["hallucination"] in ["True","False"]
    for s in csv_rows("judge_vs_manual.csv"):
        c=s["criterion"]
        if c=="hallucination_flag":
            close(mean(r["hallucination"]==jmap[r["model"],r["id"]]["hallucination"] for r in manual),s["exact_agreement"]);continue
        def value(r):return sum(int(r[k]) for k in CRIT) if c=="total_8" else int(r[c])
        a=[value(r) for r in manual];b=[value(jmap[r["model"],r["id"]]) for r in manual]
        close(mean(a),s["mean_manual"]);close(mean(b),s["mean_judge"])
        close(mean(x==y for x,y in zip(a,b)),s["exact_agreement"])
        close(mean(abs(x-y) for x,y in zip(a,b)),s["mean_abs_diff"])
    close(sum(float(r["judge_cost_usd"]) for r in judge),0.001412258289,1e-12)
    print("PASS lab04: 60 main + 30 repeats, schema, source syntax, config snapshot, metrics/quantiles/tokens, 20 manual/judge scores")
    print("All 10 repeat groups have identical full answers; original parse errors remain counted, not repaired")

if __name__ == "__main__":
    main()

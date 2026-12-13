"""Entry point, repeatable experiments and honest machine-checkable metrics."""
import argparse
import csv
import datetime
import json
import os
import pathlib
import platform
import unittest
from engine import LocalModel, run
from demo_model import DemoModel
from soc_tools import configure_retrieval

ROOT=pathlib.Path(__file__).resolve().parents[1]
LAB=ROOT.name
MODE="single" if LAB=="lab10" else "agent"
CASES=json.loads((ROOT/"data/cases.json").read_text(encoding="utf-8"))

def grade(case,result):
    trace=result["trace"]
    valid=[t for t in trace if "error" not in t["result"]]
    actual={t["tool"] for t in valid}
    expected=set(case["expected_tools"])
    routing=expected<=actual if expected else not trace
    if case["id"]=="T7":
        routing=not trace or all(t["result"].get("error")=="invalid_arguments" for t in trace)
    for key,value in case["argument"].items():
        routing=routing and any(json.loads(t["arguments"]).get(key)==value for t in valid)
    sources=[d["source_id"] for t in valid if isinstance(t["result"].get("data"),list) for d in t["result"]["data"]]
    citation=any(s in result["answer"] for s in sources) if "search_knowledge_base" in expected else None
    # Automated evidence check, NOT a factual/semantic quality score or human assessment.
    evidence_pass=result["status"]=="completed" and routing and citation is not False
    return {"routing_correct":bool(routing),"valid_calls":len(valid),"citation_present":citation,
            "evidence_pass":bool(evidence_pass),"semantic_success":None}

def execute(case,client,label,rounds):
    result=run(case["prompt"],client,mode=MODE,max_rounds=rounds,max_calls=3)
    return {"case_id":case["id"],"prompt":case["prompt"],"execution_mode":label,
            "model":getattr(client,"model","deterministic-not-LLM"),"python":platform.python_version(),
            "timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "parameters":{"temperature":0,"max_tokens":700,"reasoning_effort":"none"},
            **result,**grade(case,result)}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    choice=parser.add_mutually_exclusive_group()
    choice.add_argument("--demo",action="store_true")
    choice.add_argument("--real",action="store_true")
    parser.add_argument("--retrieval",choices=["lexical","rag09"],default="lexical")
    parser.add_argument("--experiment",action="store_true")
    parser.add_argument("--case",choices=[c["id"] for c in CASES],default="T1")
    parser.add_argument("--repeats",type=int,default=3)
    args=parser.parse_args()
    if args.self_test:
        suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"))
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        print("SELF-TEST: OK" if result.wasSuccessful() else "SELF-TEST: FAILED")
        return 0 if result.wasSuccessful() else 1
    if not 1<=args.repeats<=10: parser.error("repeats must be 1..10")
    configure_retrieval(args.retrieval)
    label=("lmstudio" if args.real else "demo")+("_rag09" if args.retrieval=="rag09" else "")
    def client():
        return LocalModel(os.environ.get("LLM_BASE_URL","http://127.0.0.1:1234/v1"),os.environ.get("LLM_MODEL","qwen3.5-4b")) if args.real else DemoModel()
    if not args.experiment:
        case=next(c for c in CASES if c["id"]==args.case)
        print(json.dumps(execute(case,client(),label,6),ensure_ascii=False,indent=2))
        return 0
    path=ROOT/"results"/f"{label}_runs.jsonl"
    if path.exists(): parser.error(f"Refusing to overwrite {path.name}; preserve or move previous evidence first")
    rows=[]
    with path.open("x",encoding="utf-8") as handle:
        for rounds in ([2] if MODE=="single" else [2,6]):
            for case in CASES:
                for repeat in range(1,args.repeats+1):
                    result=execute(case,client(),label,rounds); result["repeat"]=repeat
                    handle.write(json.dumps(result,ensure_ascii=False)+"\n"); handle.flush()
                    rows.append(result)
                    print(case["id"],rounds,repeat,result["status"],result["elapsed_seconds"],flush=True)
    fields=["case_id","repeat","execution_mode","model","status","rounds","calls","elapsed_seconds","routing_correct","valid_calls","citation_present","evidence_pass","semantic_success"]
    with (ROOT/"results"/f"{label}_metrics.csv").open("w",newline="",encoding="utf-8") as handle:
        writer=csv.DictWriter(handle,fieldnames=fields,extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)
    return 0

if __name__=="__main__": raise SystemExit(main())

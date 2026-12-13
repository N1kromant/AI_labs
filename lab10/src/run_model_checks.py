"""Additional LR10 no-tools baseline and real RAG integration. Loopback only."""
import datetime
import json
import os
import time
from run_experiment import ROOT,CASES,execute
from engine import LocalModel,SYSTEM
from soc_tools import configure_retrieval

def main():
    paths=[ROOT/"results/no_tools_runs.jsonl",ROOT/"results/lmstudio_rag09_runs.jsonl"]
    if any(p.exists() for p in paths): raise SystemExit("Preserve previous results before repeating")
    client=LocalModel(os.environ.get("LLM_BASE_URL","http://127.0.0.1:1234/v1"),os.environ.get("LLM_MODEL","qwen3.5-4b"))
    with paths[0].open("x",encoding="utf-8") as f:
        for case in (CASES[0],CASES[1]):
            for repeat in range(1,4):
                started=time.perf_counter()
                r={"case_id":case["id"],"prompt":case["prompt"],"repeat":repeat,"execution_mode":"lmstudio_no_tools","model":client.model,"timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
                try:
                    r["message"]=client.complete([{"role":"system","content":SYSTEM},{"role":"user","content":case["prompt"]}],[],timeout=20)
                    r["status"]="received"
                except Exception as exc:
                    r.update(status="api_error",detail=type(exc).__name__)
                r["elapsed_seconds"]=time.perf_counter()-started
                f.write(json.dumps(r,ensure_ascii=False)+"\n");f.flush();print("baseline",case["id"],repeat,r["status"],flush=True)
    configure_retrieval("rag09")
    with paths[1].open("x",encoding="utf-8") as f:
        for repeat in range(1,4):
            r=execute(CASES[2],client,"lmstudio_rag09",2);r["repeat"]=repeat
            f.write(json.dumps(r,ensure_ascii=False)+"\n");f.flush();print("rag09",repeat,r["status"],r["elapsed_seconds"],flush=True)
if __name__=="__main__": main()

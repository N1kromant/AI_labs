"""One reproducible streamed run per backend; checkpoints prevent duplicate paid calls."""
import argparse, hashlib, json, platform
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from metrics import auto_check
from providers import BACKENDS, SYSTEM, ask
from resources import Sampler, snapshot
LAB=Path(__file__).resolve().parents[1]
RES=LAB/"results"
REPEAT_IDS=["T03","T07","T12","T17","T19"]
def now(): return datetime.now(timezone.utc).isoformat()
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--backend",choices=list(BACKENDS),required=True);a=ap.parse_args()
 tests=json.loads((LAB/"data/test_cases.json").read_text(encoding="utf-8"))
 digest=hashlib.sha256((LAB/"data/test_cases.json").read_bytes()).hexdigest()
 b=a.backend;path=RES/f"{b}_runs.jsonl"; RES.mkdir(exist_ok=True)
 old=[json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
 if any(x["dataset_sha256"]!=digest for x in old): raise RuntimeError("Dataset changed: keep previous evidence; choose a fresh results directory")
 done={(x["phase"],x["test_id"],x["repeat"]) for x in old}
 jobs=[("control",{"id":"control","type":"control","check":"rubric","prompt":"Ответь одним словом: столица Франции?"},0)]
 jobs += [("main",t,0) for t in tests]
 jobs += [("repeat",t,k) for t in tests if t["id"] in REPEAT_IDS for k in range(1,4)]
 if b=="cloud":
  price=json.loads((RES/"pricing_snapshot.json").read_text(encoding="utf-8"))["model"]
  if price["id"]!=BACKENDS[b]["model"]: raise RuntimeError("Price/model mismatch")
  pin=float(price["pricing"]["prompt"]);pout=float(price["pricing"]["completion"])
  # UTF-8 bytes + generous chat framing margin are a conservative input-token bound.
  bound=sum((len((SYSTEM+t["prompt"]).encode())+512)*pin+1500*pout for phase,t,k in jobs if (phase,t["id"],k) not in done)
  if bound>0.10: raise RuntimeError("Estimated upper bound exceeds $0.10")
  print("Conservative remaining cost bound USD",round(bound,6),flush=True)
 meta={"backend":b,"started_utc":now(),"python":platform.python_version(),"model":BACKENDS[b]["model"],"system":SYSTEM,"temperature":0.2,"max_tokens":1500,"dataset_sha256":digest,"stream":True,"retries":0,"reasoning":BACKENDS[b]["extra"]}
 (RES/f"{b}_meta.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 idle=snapshot()
 with Sampler() as sampler:
  for phase,t,k in jobs:
   if (phase,t["id"],k) in done: continue
   try: r={**ask(b,t["prompt"]),"error":None}
   except Exception as e:
    r={"answer":"","error":type(e).__name__} # never serialize headers/credentials or provider body
   row={"phase":phase,"backend":b,"test_id":t["id"],"type":t["type"],"repeat":k,"prompt":t["prompt"],"timestamp_utc":now(),"dataset_sha256":digest,**r,**auto_check(t,r["answer"])}
   with path.open("a",encoding="utf-8") as f: f.write(json.dumps(row,ensure_ascii=False)+"\n")
   print(b,phase,t["id"],k,r.get("latency_s"),r.get("finish_reason"),r["error"],flush=True)
   if r["error"]: break # bounded: stop on first provider error, no automatic retry
 meta["finished_utc"]=now()
 (RES/f"{b}_meta.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 if b=="local":(RES/"resources.json").write_text(json.dumps({"idle":idle,"during_local_run":sampler.summary()},indent=2),encoding="utf-8")
 rows=[]
 for f in RES.glob("*_runs.jsonl"): rows.extend(json.loads(x) for x in f.read_text(encoding="utf-8").splitlines())
 for phase,file in [("main","raw_results.csv"),("repeat","repeats.csv"),("control","controls.csv")]:
  pd.DataFrame([x for x in rows if x["phase"]==phase]).to_csv(RES/file,index=False,encoding="utf-8-sig")
if __name__=="__main__":
    import sys
    backend=sys.argv[sys.argv.index("--backend")+1] if "--backend" in sys.argv else "unknown"
    lock=RES/f"{backend}.lock"
    with lock.open("x",encoding="utf-8") as f:f.write(str(__import__("os").getpid()))
    try:main()
    finally:lock.unlink(missing_ok=True)

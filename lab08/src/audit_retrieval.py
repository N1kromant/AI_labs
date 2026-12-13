"""CPU-only retrieval and ACL audit; no LLM calls."""
import json,time,hashlib,platform,importlib.metadata
from datetime import datetime,timezone
from pathlib import Path
import pandas as pd
from retrieve import Retriever, ACCESS, CFG
from prompt import build_context
from evaluate import QUESTIONS,retrieval_metrics
LAB=Path(__file__).resolve().parents[1]
def main():
 r=Retriever(); rows=[]; acl=[]
 for k in CFG["top_k_values"]:
  for q in QUESTIONS:
   t=time.perf_counter(); found=r.retrieve(q["question"],k=k,role="security")
   rows.append(dict(qid=q["qid"],k=k,type=q["type"],retrieval_ms=(time.perf_counter()-t)*1000,
    context_chars=len(build_context(found)),retrieved=[x["chunk_id"] for x in found],
    **retrieval_metrics({"retrieved":found},q)))
 for role,groups in ACCESS["roles"].items():
  for q in QUESTIONS:
   found=r.retrieve(q["question"],k=8,role=role)
   acl.append(dict(role=role,qid=q["qid"],passed=all(x["access_group"] in groups for x in found),
    groups=[x["access_group"] for x in found],chunk_ids=[x["chunk_id"] for x in found]))
 out=LAB/"results"
 (out/"retrieval_runs.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
 pd.DataFrame(rows).groupby("k").agg(recall_sources=("recall_sources","mean"),MRR_at_k=("rr","mean"),
  retrieval_ms=("retrieval_ms","mean"),context_chars=("context_chars","mean")).to_csv(out/"retrieval_summary.csv")
 (out/"acl_audit.json").write_text(json.dumps({"checks":len(acl),"passed":sum(x["passed"] for x in acl),"results":acl},ensure_ascii=False,indent=2),encoding="utf-8")
 print("ACL",sum(x["passed"] for x in acl),"/",len(acl))
 print((out/"retrieval_summary.csv").read_text())
if __name__=="__main__":main()

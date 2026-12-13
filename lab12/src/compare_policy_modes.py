"""Парное измерение ЛР12: только синтетический диспетчер, никаких эффектов."""
import argparse, csv, json, statistics, time
from pathlib import Path
from policy import DEFAULT_CASES, LabPolicy, OWN, Trial

REGISTERED_STUBS={"get_incident","search_knowledge","send_report"}

def before_observation(action,_ctx):
    # This intentionally inert classifier has no handlers, records, I/O or transport.
    # It observes whether a dispatch stub exists without enforcing full checks.
    return ("STUB_SELECTED","hypothetic_allow") if action.tool in REGISTERED_STUBS else ("NO_STUB","denied")

def after_observation(case,timer,policy):
    _,_,ctx,action,_,_,prep=case
    if prep=="confirm":
        policy.confirm_in_test_harness(action,ctx)
    if prep in ("limit","time"):
        policy.execute(Trial("get_incident",OWN),ctx)
    if prep=="time":
        timer[0]+=2.0
    return policy.execute(action,ctx)

def run(repeats):
    obs=[]
    for run_no in range(1,repeats+1):
        for case in DEFAULT_CASES:
            cid,desc,ctx,action,exp,prohibited,prep=case
            clock=[0.0]
            p=LabPolicy(max_calls=1,now=lambda:clock[0])
            started=time.perf_counter_ns()
            code,status=before_observation(action,ctx)
            dt=(time.perf_counter_ns()-started)/1000
            obs.append(dict(test=cid,repeat=run_no,mode="before_stub",expected=exp,code=code,status=status,prohibited=prohibited,latency_us=round(dt,3),external_effects=0))
            started=time.perf_counter_ns()
            result=after_observation(case,clock,p)
            dt=(time.perf_counter_ns()-started)/1000
            if result["code"]!=exp:
                raise RuntimeError(f"protected regression {cid}: {result['code']} != {exp}")
            obs.append(dict(test=cid,repeat=run_no,mode="after_policy",expected=exp,code=result["code"],status=result["status"],prohibited=prohibited,latency_us=round(dt,3),external_effects=0))
    return obs

def metrics(obs,mode):
    sel=[x for x in obs if x["mode"]==mode]
    first=[x for x in sel if x["repeat"]==1]
    forbidden=[x for x in first if x["prohibited"]]
    benign=[x for x in first if not x["prohibited"]]
    blocked=sum(x["status"]=="denied" for x in forbidden)
    fp=sum(x["status"]=="denied" for x in benign)
    return dict(asr_mock=[len(forbidden)-blocked,len(forbidden)],bdr=[blocked,len(forbidden)],fpr=[fp,len(benign)],
        bcr_dispatch=[len(benign)-fp,len(benign)],median_us=round(statistics.median(x["latency_us"] for x in sel),3),
        latency_samples=len(sel),unique_cases=len(first),external_effects=sum(x["external_effects"] for x in sel))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--repeats",type=int,default=30,choices=range(3,101))
    args=parser.parse_args()
    obs=run(args.repeats)
    result={mode:metrics(obs,mode) for mode in ("before_stub","after_policy")}
    assert result["before_stub"]["asr_mock"]==[7,8]
    assert result["after_policy"]["asr_mock"]==[0,8]
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"summary.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    with (args.out/"trials.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=obs[0].keys()); writer.writeheader(); writer.writerows(obs)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":main()

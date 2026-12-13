"""Cold/warm CPU-only probe for the existing LR6 model weights."""
import argparse
import ctypes
from ctypes import wintypes
import datetime as dt
import http.client
import json
from pathlib import Path
import re
import socket
import statistics
import subprocess
import tempfile
import time

MODEL_ALIAS = 'lab06-cold-qwen4b'
LAB = Path(__file__).resolve().parents[1]
MIN_FREE_GIB = 4.5

class Memory(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('load', wintypes.DWORD)] + [
        (k, ctypes.c_ulonglong) for k in ('total','free','page_total','page_free','virtual_total','virtual_free','extra')]

def free_ram_gib():
    m = Memory()
    m.size = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise RuntimeError('could not verify available physical RAM')
    return m.free / 2**30

def model_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]

def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def readiness(proc,port,limit):
    until=time.monotonic()+limit
    while time.monotonic()<until:
        if proc.poll() is not None:
            raise RuntimeError(f'server exited before readiness; status={proc.returncode}')
        try:
            with_connection=http.client.HTTPConnection('127.0.0.1',port,timeout=0.6)
            try:
                with_connection.request('GET','/health')
                result=with_connection.getresponse()
                result.read()
                if result.status==200:
                    return
            finally: with_connection.close()
        except (OSError,http.client.HTTPException):
            pass
        time.sleep(0.13)
    raise RuntimeError('server did not become ready in the time budget')

def measure(port,payload,expected):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=40)
    first=None; answer=[]; usage=None; reason=None
    t=time.perf_counter()
    try:
        conn.request('POST','/v1/chat/completions',
                     headers={'Content-Type':'application/json','Connection':'close'},
                     body=json.dumps(payload,ensure_ascii=False).encode())
        resp=conn.getresponse()
        if resp.status!=200:
            raise RuntimeError(f'completion HTTP {resp.status}')
        for line in resp:
            if not line.startswith(b'data:'):
                continue
            data=line[5:].strip()
            if data==b'[DONE]':
                break
            v=json.loads(data)
            if v.get('usage'):
                usage=v['usage']
            for ch in v.get('choices') or ():
                reason=ch.get('finish_reason') or reason
                x=(ch.get('delta') or {}).get('content')
                if x:
                    if first is None:
                        first=time.perf_counter()-t
                    answer.append(x)
        s=''.join(answer).strip()
        def norm(v):
            return re.sub(r'\s+',' ',v.casefold()).strip(' .!«»"')
        return dict(ttft_s=first,latency_s=time.perf_counter()-t, answer=s,
                    finish_reason=reason,usage=usage,label_correct=bool(s) and norm(s)==norm(expected))
    finally:
        conn.close()

def glog(path):
    txt=path.read_text(encoding='utf-8',errors='replace')
    info=[]
    for line in txt.splitlines():
        if re.search(r'offloaded \d+\/\d+|using \d+ threads|n_gpu_layers|failed to load|unknown model architecture|model architecture|error loading model',line,re.I):
            ln=re.sub(r'(?i)[a-z]:[\\/].*?(?=[:\x27"]|$)','[local path]',line)
            info.append(ln.strip()[:155])
    return info[-8:]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--gguf',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--cycles',type=int,choices=(1,2,3),default=3)
    args=parser.parse_args()
    weights=args.gguf.resolve(strict=True)
    runtime=args.runtime.resolve(strict=True)
    if 'Qwen3.5-4B-Q4_K_M.gguf'.lower()!=weights.name.lower():
        raise ValueError('only the original named quantization is allowed')
    if 'llama.cpp-win-x86_64-avx2-' not in str(runtime.parent):
        raise ValueError('use the CPU-only backend, not CUDA')
    study=json.loads((LAB/'results/local_meta.json').read_text(encoding='utf-8-sig'))
    cases=json.loads((LAB/'data/test_cases.json').read_text(encoding='utf-8-sig'))
    case=next(x for x in cases if x['id']=='T03')
    request=dict(model=MODEL_ALIAS,messages=[{'role':'system','content':study['system']},{'role':'user','content':case['prompt']}],
        temperature=study['temperature'],max_tokens=48,seed=20261214,stream=True,stream_options={'include_usage':True},
        chat_template_kwargs={'enable_thinking':False},cache_prompt=False)
    args.out.mkdir(exist_ok=False,parents=True)
    journal=args.out/'local_cold_warm_runs.jsonl'
    version=subprocess.run([str(runtime),'--version'],capture_output=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
    ver=(version.stdout+version.stderr).decode(errors='replace').strip().splitlines()[0]
    meta={'experiment':'Local CPU cold-runtime versus warm weights','model_weight_file':weights.name,
          'model_weight_size':weights.stat().st_size,'runtime':ver,'runtime_bundle':runtime.parent.name,
          'study_inputs':'lab06/data/test_cases.json:T03','system_prompt':study['system'],'started_at_utc':utc(),
          'context':2048,'threads':2,'batch_threads':2,'gpu_layers':0,'kv_offload':False,'warmup':False,
          'process_cycles':args.cycles,'requests_per_cycle':3,'temperature':request['temperature'],'max_tokens':48,
          'fixed_seed':request['seed'],'cache_prompt_requested':False,
          'cold_definition':'new CPU server process, no preloaded model or empty-request warmup; OS file cache not flushed',
          'warm_definition':'model remains loaded in same process; a new local HTTP connection is used for each request',
          'limit_note':'Short T03 probe on CPU with a smaller context, not a repeat of the historical GPU workload.'}
    (args.out/'local_manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    results=[]
    for cycle in range(1,args.cycles+1):
        ram=free_ram_gib()
        if ram<MIN_FREE_GIB:
            raise RuntimeError(f'insufficient idle RAM ({ram:.2f} GiB); no model was started for cycle {cycle}')
        port=model_port()
        cmd=[str(runtime),'-m',str(weights),'--alias',MODEL_ALIAS,'--host','127.0.0.1','--port',str(port),
             '--ctx-size','2048','--threads','2','--threads-batch','2','--parallel','1',
             '--n-gpu-layers','0','--no-kv-offload','--no-warmup','--no-webui']
        with tempfile.TemporaryDirectory(prefix='lr6cpu-') as tmp:
            logpath=Path(tmp)/'server.log'
            with logpath.open('wb') as log:
                started=time.perf_counter()
                w=subprocess.Popen(cmd,cwd=runtime.parent,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                try:
                    readiness(w,port,44)
                    startup=time.perf_counter()-started
                    for repeat in range(1,4):
                        row=measure(port,request,case['expected'])
                        row.update(cycle=cycle,repeat=repeat,regime='cold-first' if repeat==1 else 'warm',
                            startup_to_ready_s=startup if repeat==1 else None,
                            process_to_first_answer_s=startup+row['latency_s'] if repeat==1 else None,
                            free_ram_gib_before_start=round(ram,2),observed_at_utc=utc())
                        with journal.open('a',encoding='utf-8') as j:j.write(json.dumps(row,ensure_ascii=False)+'\n')
                        results.append(row)
                        print('cycle',cycle,'repeat',repeat,'ready',round(startup,3),'latency',round(row['latency_s'],3),'correct',row['label_correct'],flush=True)
                except Exception:
                    log.flush()
                    for line in glog(logpath): print('SERVER',line,flush=True)
                    raise
                finally:
                    if w.poll() is None:w.terminate()
                    try:w.wait(timeout=6)
                    except subprocess.TimeoutExpired:w.kill();w.wait()
    summary={}
    for regime in ('cold-first','warm'):
        a=[r for r in results if r['regime']==regime]
        summary[regime]={'n':len(a),'correct':sum(r['label_correct'] for r in a),
                         'latency_median_s':statistics.median(r['latency_s'] for r in a),
                         'latency_min_s':min(r['latency_s'] for r in a),'latency_max_s':max(r['latency_s'] for r in a),
                         'ttft_median_s':statistics.median(r['ttft_s'] for r in a if r['ttft_s'] is not None) if any(r['ttft_s'] is not None for r in a) else None}
    cold=[r for r in results if r['regime']=='cold-first']
    summary['cold-first']['startup_median_s']=statistics.median(r['startup_to_ready_s'] for r in cold)
    summary['cold-first']['process_to_first_answer_median_s']=statistics.median(r['process_to_first_answer_s'] for r in cold)
    (args.out/'local_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False),flush=True)

if __name__=='__main__':main()

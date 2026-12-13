"""Run immutable retrieval experiments; generation is a separate command."""
import csv,json,hashlib,time,platform,importlib.metadata as md
from pathlib import Path
import numpy as np
from core import metrics,build_context
from search import Index,get_model,MODEL,REVISION
ROOT=Path(__file__).resolve().parents[1]
def read_jsonl(path):return [json.loads(x) for x in Path(path).read_text(encoding='utf-8-sig').splitlines() if x.strip()]
def write_csv(path,rows):
    with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def run():
    docs=read_jsonl(ROOT/'data/corpus.jsonl');questions=read_jsonl(ROOT/'data/questions.jsonl')
    configs=json.loads((ROOT/'configs/experiments.json').read_text(encoding='utf-8-sig'))
    model=get_model();vectors=model.encode(['query: '+q['question'] for q in questions],normalize_embeddings=True,show_progress_bar=False)
    cache={};rows=[];details=[]
    for cfg in configs:
        key=(cfg['chunk_size_chars'],cfg['overlap_chars'])
        if key not in cache:
            start=time.perf_counter();index=Index(docs,*key);build_s=time.perf_counter()-start;cache[key]=(index,build_s)
        index,build_s=cache[key];batch=[]
        for qi,q in enumerate(questions):
            found=index.search(q['question'],cfg['top_k'],cfg['search_mode'],cfg['candidate_n'],q_vector=vectors[qi])
            timing=dict(index.last_timing);candidates=index.last_candidates
            # Query encoding is measured separately; three repeats, CPU and warm model.
            ts=[]
            for _ in range(3):
                t=time.perf_counter();model.encode(['query: '+q['question']],normalize_embeddings=True,show_progress_bar=False);ts.append((time.perf_counter()-t)*1000)
            context,refs=build_context(found,cfg['context_budget_chars']);selected=list(refs.values())
            m=metrics(selected,q['gold_doc_ids']);candidate_m=metrics(candidates,q['gold_doc_ids'])
            row=dict(cfg,question_id=q['id'],question=q['question'],answerable=q['answerable'],gold_doc_ids=q['gold_doc_ids'],expected_facts=q['expected_facts'],found=found,selected=selected,candidates=candidates,context=context,sources=refs,context_chars=len(context),unique_docs=len(set(c['doc_id'] for c in selected)),metrics=m,candidate_metrics=candidate_m,query_encode_ms=float(np.median(ts)),**timing)
            details.append(row)
            if m is not None:batch.append(row)
        out=dict(cfg,n_chunks=len(index.chunks),index_build_s=build_s,n_answerable=len(batch),hit_at_k=np.mean([r['metrics']['hit'] for r in batch]),recall_at_k=np.mean([r['metrics']['recall'] for r in batch]),mrr_at_k=np.mean([r['metrics']['rr'] for r in batch]),candidate_hit_at_12=np.mean([r['candidate_metrics']['hit'] for r in batch]),avg_context_chars=np.mean([r['context_chars'] for r in batch]),avg_unique_docs=np.mean([r['unique_docs'] for r in batch]),mean_query_encode_ms=np.mean([r['query_encode_ms'] for r in batch]),mean_retrieval_ms=np.mean([r['retrieval_ms'] for r in batch]),mean_rerank_ms=np.mean([r['rerank_ms'] for r in batch]))
        rows.append(out);print(cfg['experiment_id'],{x:round(float(out[x]),4) for x in ['hit_at_k','recall_at_k','mrr_at_k','avg_context_chars']},flush=True)
    write_csv(ROOT/'results/summary.csv',rows)
    (ROOT/'results/search_runs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in details),encoding='utf-8')
    manifest={'timestamp_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'python':platform.python_version(),'platform':platform.platform(),'embedding_model':MODEL,'embedding_revision':REVISION,'embedding_device':'cpu','embedding_threads':2,'embedding_max_seq_length':model.max_seq_length,'dependencies':{p:md.version(p) for p in ['numpy','scikit-learn','sentence-transformers','torch','matplotlib','python-docx']},'sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'data/corpus.jsonl',ROOT/'data/questions.jsonl',ROOT/'configs/experiments.json']},'timing_note':'query encoding: median of 3 warm runs; retrieval excludes query encoding, rerank separately; index building per chunk config; no GPU; not an isolated performance benchmark'}
    (ROOT/'results/manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':run()

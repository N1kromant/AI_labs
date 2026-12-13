"""Validate deliverable contracts and frozen input hashes (no model/API calls)."""
import json,csv,hashlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def jl(p):return [json.loads(s) for s in p.read_text(encoding='utf-8-sig').splitlines() if s.strip()]
def run():
    m=json.loads((ROOT/'results/manifest.json').read_text(encoding='utf-8'))
    for rel,want in m['sha256'].items():assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==want,rel
    docs=jl(ROOT/'data/corpus.jsonl');qs=jl(ROOT/'data/questions.jsonl');runs=jl(ROOT/'results/search_runs.jsonl')
    assert len(docs)==8 and len(qs)==20 and len(runs)==260
    assert sum(q['answerable'] for q in qs)==15
    corpus={d['doc_id']:d['text'] for d in docs}
    for r in runs:
        assert len(r['context'])==r['context_chars']<=r['context_budget_chars']
        for c in r['found']+r['selected']+r['candidates']:
            assert c['text']==corpus[c['doc_id']][c['start']:c['end']]
        assert r['answerable']==(r['metrics'] is not None)
        assert set(c['chunk_id'] for c in r['selected'])<=set(c['chunk_id'] for c in r['found'])
        if r['search_mode']=='rerank':assert set(c['chunk_id'] for c in r['found'])<=set(c['chunk_id'] for c in r['candidates'])
    gp=ROOT/'results/generation_runs.jsonl'
    if gp.exists():
        gen=jl(gp);assert len(gen)==90 and not any('error' in r for r in gen)
        assert len(set((r['experiment_id'],r['question_id'],r['repeat']) for r in gen))==90
        with (ROOT/'results/answer_review.csv').open(encoding='utf-8-sig',newline='') as f:rev=list(csv.DictReader(f))
        assert len(rev)==90
        bykey={(r['experiment_id'],r['question_id'],str(r['repeat'])):r for r in gen}
        for v in rev:
            r=bykey[(v['experiment_id'],v['question_id'],v['repeat'])]
            assert v['answer_sha256']==hashlib.sha256(r['answer'].encode()).hexdigest()
            for e in json.loads(v['evidence']):
                c=r['sources'][e['source_id']]
                assert e['quote']==c['text'][e['chunk_offset_start']:e['chunk_offset_end']]
                assert c['doc_id']==e['doc_id']
        assert (ROOT/'figures/quality_vs_context.png').exists()
        print('GENERATION: 90 real runs, 90 reviews, hashes and evidence spans valid')
    else:print('GENERATION: pending (not a completed lab)')
    print('RETRIEVAL: 260 records, 20 questions, frozen inputs, context budgets, offsets and candidate restriction valid')
if __name__=='__main__':run()

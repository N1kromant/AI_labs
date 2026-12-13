"""Offline GEO metrics; adapted from LR13 methodology. No network calls.
Citation flags mean verified own-source support in SAVED evidence, a lower bound.
Claim ratios cover the explicitly enumerated claims.csv sample, not all prose.
"""
import csv,sys
from pathlib import Path
from collections import defaultdict
REQUIRED={'query_id','intent','system','run','status','brand_mentioned','brand_cited','claims_true','claims_false','claims_unknown'}
def read_rows(path):
 with open(path,encoding='utf-8-sig',newline='') as f:
  reader=csv.DictReader(f);missing=REQUIRED-set(reader.fieldnames or [])
  if missing:raise ValueError('Missing columns: '+','.join(sorted(missing)))
  rows=list(reader)
 if not rows:raise ValueError('Empty table')
 for i,r in enumerate(rows,2):
  if not all(r.get(k) for k in ('query_id','intent','system','run')):raise ValueError(f'Row {i}: empty key')
  if r['status'] not in {'ok','error','unavailable'}:raise ValueError(f'Row {i}: bad status')
  if not r['run'].isdigit() or int(r['run'])<1:raise ValueError(f'Row {i}: invalid run')
  if r['status']=='ok':
   for k in ('brand_mentioned','brand_cited'):
    if r[k] not in {'0','1'}:raise ValueError(f'Row {i}: invalid {k}')
   for k in ('claims_true','claims_false','claims_unknown'):
    if not r[k].isdigit():raise ValueError(f'Row {i}: invalid {k}')
 return rows
def safe_pct(n,d):return round(100*n/d,1) if d else 'н/д'
def calculate(rows):
 groups=defaultdict(list);seen=set()
 for r in rows:
  key=(r['query_id'],r['system'],r['run'])
  if key in seen:raise ValueError('duplicate: '+str(key))
  seen.add(key)
  segments={r['intent'],'ИТОГО','БРЕНДОВЫЕ' if r['intent']=='брендовый' else 'НЕБРЕНДОВЫЕ'}
  for seg in segments:groups[(r['system'],r['run'],seg)].append(r)
 result=[]
 for (system,run,intent),block in sorted(groups.items()):
  ok=[r for r in block if r['status']=='ok']; c={k:sum(int(r[k]) for r in ok) for k in ('claims_true','claims_false','claims_unknown')}; n=sum(c.values())
  result.append(dict(system=system,run=run,intent=intent,attempts=len(block),answered=len(ok),completion_pct=safe_pct(len(ok),len(block)),**{'completion_%':safe_pct(len(ok),len(block)),'mention_%':safe_pct(sum(int(r['brand_mentioned']) for r in ok),len(ok)),'own_citation_lower_bound_%':safe_pct(sum(int(r['brand_cited']) for r in ok),len(ok)),'verified_claim_%':safe_pct(c['claims_true'],n),'false_claim_%':safe_pct(c['claims_false'],n),'claims_inspected':n,**c}))
 return result
def main():
 root=Path(__file__).resolve().parents[1]
 src=Path(sys.argv[1]) if len(sys.argv)>1 else root/'data/responses.csv'
 dest=Path(sys.argv[2]) if len(sys.argv)>2 else root/'results/summary.csv'
 rows=calculate(read_rows(src));dest.parent.mkdir(parents=True,exist_ok=True)
 with dest.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 for r in rows:
  if r['intent'] in {'ИТОГО','НЕБРЕНДОВЫЕ'}:print(r)
if __name__=='__main__':main()

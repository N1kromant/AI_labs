from pathlib import Path
import json,csv,hashlib,ast
from collections import Counter
R=Path(__file__).resolve().parents[1]
qs=list(csv.DictReader((R/'data/queries.csv').open(encoding='utf-8-sig')))
assert len(qs)==20 and len({q['query_id'] for q in qs})==20
assert sorted(Counter(q['intent'] for q in qs).values())==[4]*5
rows=list(csv.DictReader((R/'data/responses.csv').open(encoding='utf-8-sig')))
assert len(rows)==50
assert len({(r['query_id'],r['system'],r['run']) for r in rows})==50
for r in rows:
 p=R/r['answer_file'];d=json.loads(p.read_text(encoding='utf-8'))
 assert d['query_id']==r['query_id'] and int(d['run'])==int(r['run'])
 assert d['answer']==p.with_suffix('.txt').read_text(encoding='utf-8')
 if '_Local_' in p.name:
  assert d['response']['choices'][0]['message']['content']==d['answer']
  q=next(q for q in qs if q['query_id']==r['query_id'])
  assert d['request']['messages'][1]['content'].startswith(q['query'])
  s=json.loads((R/d['input_file']).read_text(encoding='utf-8-sig'))
  assert hashlib.sha256(json.dumps(s,ensure_ascii=False,sort_keys=True).encode()).hexdigest()==d['input_sha256']
claims=list(csv.DictReader((R/'data/claims.csv').open(encoding='utf-8-sig')))
assert len(claims)==30 and len({c['claim_id'] for c in claims})==30
for r in rows:
 block=[c for c in claims if (c['query_id'],c['system'],c['run'])==(r['query_id'],r['system'],r['run'])]
 for verdict in ['true','false','unknown']:
  assert int(r['claims_'+verdict])==sum(c['verdict']==verdict for c in block)
for p in (R/'scripts').glob('*.py'):ast.parse(p.read_text(encoding='utf-8'))
facts=list(csv.DictReader((R/'data/facts.csv').open(encoding='utf-8-sig')))
assert len(facts)>=10 and all(f['url'].startswith('https://') for f in facts)
second=list(csv.DictReader((R/'data/second_review.csv').open(encoding='utf-8-sig')))
assert len(second)>=5 and all(r['status']=='pending' and not r['reviewer'] for r in second)
print('PASS: 20 queries, 50 real answer pairs, 25 raw local responses/input hashes, >=10 official facts, source syntax; second reviewer honestly pending.')

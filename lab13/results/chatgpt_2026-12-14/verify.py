from collections import Counter
import hashlib
import json
from pathlib import Path
import urllib.parse

p = Path(__file__).parent
rows = [json.loads(line) for line in (p / 'chatgpt_transcripts.jsonl').read_text(encoding='utf-8').splitlines()]
expected = {i: (n, h) for i, n, h in json.loads((p / 'browser-text-integrity.json').read_text(encoding='utf-8'))}
queries = {r['query_id']: r for r in json.loads((p / 'query_protocol.json').read_text(encoding='utf-8'))['queries']}
assert len(rows) == len(expected) == 25
assert {r['id'] for r in rows} == set(expected)
assert len({r['id'] for r in rows}) == 25
base = [r for r in rows if not r['repeat']]
repeat = [r for r in rows if r['repeat']]
assert len(base) == 20 and len(repeat) == 5
assert {r['query_id'] for r in repeat} == {i for i,q in queries.items() if q['repeat'] == '1'}
for r in rows:
    a = r['answer']
    assert (len(a), hashlib.sha256(a.encode('utf-8')).hexdigest()[:20]) == expected[r['id']], r['id']
    assert r['prompt'] == queries[r['query_id']]['query']
    for k in ('answer_inline_hyperlinks', 'citation_popover_urls_observed'):
        assert all(urllib.parse.urlsplit(u).scheme in ('https','http') for u in r[k])
    if not r['web_evidence_observed']:
        assert not r['citation_popover_urls_observed'] and not r['visible_citation_badge_labels']
nonbrand = [r for r in base if r['intent'] != 'брендовый']
w = lambda rs: sum(r['web_evidence_observed'] for r in rs)
m = lambda rs: sum(r['brand_mentioned_in_prose'] for r in rs)
assert w(base) == 9 and w(repeat) == 2 and w(nonbrand) == 5
assert (m(base), m(nonbrand), m([x for x in nonbrand if x['web_evidence_observed']])) == (7,3,3)
direct = lambda u: urllib.parse.urlsplit(u).hostname == 'reg.ru' or urllib.parse.urlsplit(u).hostname.endswith('.reg.ru')
verified_reg = [r['id'] for r in base if any(direct(u) for u in r['answer_inline_hyperlinks'] + r['citation_popover_urls_observed'])]
print(json.dumps({
    'complete_record_hash_checks': len(rows),
    'unique_prompts': len(base), 'repeats': len(repeat),
    'web_evidence_unique': w(base), 'web_evidence_repeats': w(repeat),
    'mentions_in_prose_unique': m(base), 'mentions_unbranded': m(nonbrand),
    'mentions_unbranded_with_web_evidence': m([x for x in nonbrand if x['web_evidence_observed']]),
    'unbranded_with_web_evidence': w(nonbrand),
    'base_answers_with_observed_reg_ru_url': verified_reg
},ensure_ascii=False,indent=2))

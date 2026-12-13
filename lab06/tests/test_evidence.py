import json,unittest,csv,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class EvidenceTests(unittest.TestCase):
 def test_each_backend_has_36_unique_successful_records(self):
  for b in ['local','cloud']:
   rows=[json.loads(s) for s in (ROOT/f'results/{b}_runs.jsonl').read_text(encoding='utf-8').splitlines()]
   self.assertEqual(len(rows),36)
   self.assertEqual(len({(r['phase'],r['test_id'],r['repeat']) for r in rows}),36)
   self.assertTrue(all(not r['error'] for r in rows))
   self.assertTrue(all(r['answer'] for r in rows))
   self.assertTrue(all(0 <= r['ttft_s'] <= r['latency_s'] for r in rows))
 def test_dataset_hash_matches(self):
  digest=hashlib.sha256((ROOT/'data/test_cases.json').read_bytes()).hexdigest()
  for b in ['local','cloud']:
   for s in (ROOT/f'results/{b}_runs.jsonl').read_text(encoding='utf-8').splitlines():self.assertEqual(json.loads(s)['dataset_sha256'],digest)
 def test_summary_excludes_diagnostic_rows(self):
  with (ROOT/'results/raw_results.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
  self.assertEqual(len(rows),40)
  self.assertEqual(len({(r['backend'],r['test_id']) for r in rows}),40)
 def test_paid_total_under_budget(self):
  d=json.loads((ROOT/'results/cost.json').read_text(encoding='utf-8'));self.assertEqual(d['all_requests'],36);self.assertLess(d['all_reported_usd'],.10)
if __name__=='__main__':unittest.main()

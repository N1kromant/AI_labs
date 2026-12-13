import unittest,json,csv
from pathlib import Path
R=Path(__file__).resolve().parents[1]/'results'
class EvidenceTests(unittest.TestCase):
 def test_temperature_design(self):
  d=json.loads((R/'temperature.json').read_text(encoding='utf-8'));self.assertEqual(len(d['rows']),9);self.assertEqual({r['temperature'] for r in d['rows']},{.1,.7,1.3});self.assertTrue(all(r['answer'] for r in d['rows']))
 def test_same_five_prompts(self):
  a=json.loads((R/'five_prompts_qwen3.5-4b.json').read_text(encoding='utf-8'));b=json.loads((R/'five_prompts_lab05-qwen9b.json').read_text(encoding='utf-8'));self.assertEqual([x['prompt'] for x in a['rows']],[x['prompt'] for x in b['rows']]);self.assertEqual(len(a['rows']),5)
 def test_five_timing_runs(self):
  with (R/'benchmark_qwen3.5-4b.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
  self.assertEqual(len(rows),5);self.assertTrue(all(float(r['latency_s'])>0 for r in rows))
if __name__=='__main__':unittest.main()

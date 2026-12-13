import sys,unittest,tempfile,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from geo_audit import read_rows,calculate,safe_pct
FIELDS=['query_id','intent','system','run','status','brand_mentioned','brand_cited','claims_true','claims_false','claims_unknown']
def row(q='N01',system='A',status='ok',**kw):
 d=dict(zip(FIELDS,[q,'брендовый',system,'1',status,'1','1','2','0','0']));d.update(kw);return d
class Tests(unittest.TestCase):
 def test_demo_two_totals(self):
  self.assertEqual(len([r for r in calculate([row(),row(system='B')]) if r['intent']=='ИТОГО']),2)
 def test_missing_query_id(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.csv';p.write_text('intent,system\nбрендовый,A\n',encoding='utf-8')
   with self.assertRaisesRegex(ValueError,'query_id'): read_rows(p)
 def test_duplicate(self):
  with self.assertRaisesRegex(ValueError,'duplicate'):calculate([row(),row()])
 def test_unavailable_excluded(self):
  s=next(r for r in calculate([row(),row('N02',status='unavailable')]) if r['intent']=='ИТОГО')
  self.assertEqual((s['attempts'],s['answered'],s['mention_%']),(2,1,100))
 def test_no_success(self):
  s=next(r for r in calculate([row(status='unavailable')]) if r['intent']=='ИТОГО')
  self.assertEqual(s['mention_%'],'н/д');self.assertEqual(s['completion_%'],0)
 def test_no_claims(self):self.assertEqual(safe_pct(0,0),'н/д')
 def test_main_repeat_separate(self):
  self.assertEqual(len({r['run'] for r in calculate([row(),row(run='2')])}),2)
if __name__=='__main__':unittest.main()

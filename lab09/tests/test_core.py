import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
try:
    import core
except ImportError:
    core=None
class CoreTests(unittest.TestCase):
    def test_module_exists(self): self.assertIsNotNone(core,'core implementation missing')
    @unittest.skipIf(core is None,'implementation missing')
    def test_chunks_cover_and_overlap(self):
        d={'doc_id':'a','text':'абвгд'*19}
        chunks=core.chunks_for(d,30,7)
        self.assertEqual(chunks[-1]['end'],95)
        self.assertTrue(all(c['text']==d['text'][c['start']:c['end']] for c in chunks))
        self.assertEqual(chunks[0]['end']-chunks[1]['start'],7)
    @unittest.skipIf(core is None,'implementation missing')
    def test_reject_bad_overlap(self):
        for size,overlap in [(0,0),(10,10),(10,-1)]:
            with self.assertRaises(ValueError): core.chunks_for({'doc_id':'x','text':'a'},size,overlap)
    @unittest.skipIf(core is None,'implementation missing')
    def test_document_metrics_deduplicate(self):
        m=core.metrics([{'doc_id':x} for x in ['a','a','b','c']],['b','d'])
        self.assertEqual(m,{'hit':1,'recall':0.5,'rr':0.5})
        self.assertIsNone(core.metrics([],[]))
    @unittest.skipIf(core is None,'implementation missing')
    def test_rrf_scores_are_rank_based(self):
        self.assertEqual(core.rrf([0,1],[1,0]),[1/61+1/62]*2)
    @unittest.skipIf(core is None,'implementation missing')
    def test_acl_deny_by_default(self):
        docs=[{'doc_id':'a','roles':['student']},{'doc_id':'b','roles':['admin']},{'doc_id':'c'}]
        self.assertEqual([x['doc_id'] for x in core.authorized(docs,'student')],['a'])
    @unittest.skipIf(core is None,'implementation missing')
    def test_context_budget_and_citations(self):
        chunks=[{'chunk_id':str(i),'doc_id':'a','text':'x'*50} for i in range(3)]
        ctx,refs=core.build_context(chunks,90)
        self.assertLessEqual(len(ctx),90)
        self.assertEqual(core.citations_valid('Факт [S1].',refs),True)
        self.assertEqual(core.citations_valid('Факт [S9].',refs),False)
        self.assertEqual(core.citations_valid('Без источника.',refs),False)
if __name__=='__main__': unittest.main()

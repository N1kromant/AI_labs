import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from search import Index
class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx=Index([{'doc_id':'public','text':'Учебный код TEST-17 означает проверку подписи.','roles':['student']},{'doc_id':'restricted','text':'Закрытая синтетическая оценка преподавателя.','roles':['instructor']}],size=80,overlap=10)
    def test_preindex_acl(self): self.assertEqual({x['doc_id'] for x in self.idx.chunks},{'public'})
    def test_all_modes_and_candidate_subset(self):
        for mode in ('dense','lexical','hybrid','rerank'):
            rows=self.idx.search('Что означает TEST-17?',k=1,mode=mode)
            self.assertEqual(rows[0]['doc_id'],'public')
            self.assertTrue({x['chunk_id'] for x in rows}<={x['chunk_id'] for x in self.idx.last_candidates})
    def test_empty_acl_fails(self):
        with self.assertRaises(ValueError):Index([{'doc_id':'secret','text':'Ничего','roles':['instructor']}])
    def test_bad_mode_fails(self):
        with self.assertRaises(ValueError):self.idx.search('Что?',mode='bogus')
if __name__=='__main__':unittest.main()

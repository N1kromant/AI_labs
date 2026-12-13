import sys
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from retrieve import Retriever
from rag import check_citations
from prompt import build_context
class Model:
 def encode(self,*a,**kw): return np.array([[1.,0.]])
class RagTests(unittest.TestCase):
 def setUp(self):
  self.r=Retriever.__new__(Retriever);self.r.model=Model()
  self.r.chunks=[dict(chunk_id=str(i),source=g,section="test",access_group=g,text=g) for i,g in enumerate(["security","dev","all"])]
  self.r.matrix=np.array([[1.,0.],[.9,.1],[.8,.2]])
 def test_default_is_least_privilege(self):
  self.assertEqual([x["access_group"] for x in self.r.retrieve("test")],["all"])
 def test_unknown_role_fails_closed(self):
  with self.assertRaises(ValueError):self.r.retrieve("test",role="root")
 def test_top_k_after_acl(self):
  self.assertEqual(self.r.retrieve("test",role="employee",k=1)[0]["access_group"],"all")
 def test_invalid_k(self):
  with self.assertRaises(ValueError):self.r.retrieve("test",k=0)
 def test_citation_presence_separate_from_validity(self):
  self.assertFalse(check_citations("no citations",2)["has_citations"])
  self.assertFalse(check_citations("claim [S3]",2)["citations_valid"])
  self.assertTrue(check_citations("claim [S1]",2)["has_citations"])
 def test_context_metadata(self):
  c=build_context(self.r.retrieve("test",role="employee",k=1))
  self.assertIn("[S1]",c);self.assertNotIn("security",c)

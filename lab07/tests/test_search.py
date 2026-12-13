import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from chunking import chunk_by_size
from search import TfidfIndex
from evaluate import first_relevant_rank

class SearchTests(unittest.TestCase):
 def test_invalid_chunk_parameters(self):
  for size,overlap in [(0,0),(10,-1),(10,10)]:
   with self.assertRaises(ValueError): chunk_by_size("abcdef",size,overlap)
 def test_chunk_coverage(self):
  text="alpha beta. gamma delta. "*20
  spans=chunk_by_size(text,80,10)
  self.assertEqual(spans[0][0],0);self.assertEqual(spans[-1][1],len(text))
  self.assertTrue(all(b>a for a,b in spans))
  self.assertTrue(all(spans[i+1][0]<=spans[i][1] for i in range(len(spans)-1)))
 def test_explicit_top_k(self):
  idx=TfidfIndex([{"text":"alpha beta"},{"text":"gamma delta"},{"text":"epsilon"}])
  result,_=idx.search("alpha",k=1)
  self.assertEqual(len(result),1);self.assertEqual(result[0][0],0)
 def test_rank(self):
  self.assertEqual(first_relevant_rank(["a","b","c"],{"b"}),2)
  self.assertIsNone(first_relevant_rank(["a"],{"b"}))

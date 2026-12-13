import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from metrics import auto_check
class QualityTests(unittest.TestCase):
 def test_json_array_is_invalid_not_exception(self):
  self.assertEqual(auto_check({"check":"json_fields","expected":{"x":1}}, "[]")["auto_score"],0)
 def test_json_types_are_strict(self):
  self.assertEqual(auto_check({"check":"json_fields","expected":{"x":True}}, '{"x":"True"}')["auto_score"],0)
 def test_fenced_valid_json_is_format_failure(self):
  self.assertFalse(auto_check({"check":"json_fields","expected":{"x":1}}, '```json\n{"x":1}\n```')["format_ok"])
 def test_label_is_exact(self):
  self.assertEqual(auto_check({"check":"label","expected":"норма"}, "норма")["auto_score"],2)
if __name__=="__main__":unittest.main()

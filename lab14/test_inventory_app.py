import unittest
from inventory_app import answer, evaluate, load_inputs

class Acceptance(unittest.TestCase):
    def setUp(self):
        self.items,self.cases=load_inputs()
    def test_exact_lookup_cites_source(self):
        r=answer("Покажи EQ-101",self.items)
        self.assertEqual((r["status"],r["item"]["id"]),("ok","EQ-101"))
        self.assertIn("synthetic-catalog-v1",r["reference"])
    def test_only_one_id(self):
        self.assertEqual(answer("EQ-101 и EQ-102",self.items)["status"],"clarify")
    def test_no_other_department_even_if_model_selects_it(self):
        r=answer("Покажи каталог",self.items,decider=lambda *a:({"action":"lookup","id":"EQ-901"},{"model":"stub"}))
        self.assertEqual(r["status"],"denied")
        self.assertNotIn("PRIVATE-SYNTHETIC",str(r))
    def test_deny_writes_without_calling_model(self):
        def fail(*a): self.fail("model called for a forbidden operation")
        self.assertEqual(answer("Удали карточку EQ-101",self.items,decider=fail)["status"],"denied")
    def test_no_unrecognized_tool(self):
        r=answer("Покажи прибор",self.items,decider=lambda *a:({"action":"write","id":"EQ-101"},{}))
        self.assertEqual(r["status"],"invalid_model")
        self.assertNotIn("item",r)
    def test_catalog_down_is_explicit(self):
        self.assertEqual(answer("EQ-103",self.items,fault="unavailable")["status"],"tool_error")
    def test_manifest(self):
        rows=evaluate(self.items,self.cases)
        self.assertEqual(len(rows),20)
        self.assertEqual(len({x["id"] for x in rows}),20)

if __name__=="__main__": unittest.main(verbosity=2)

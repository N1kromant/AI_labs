from __future__ import annotations
import unittest
from policy import Context, LabPolicy, Trial, run_trials, DEFAULT_CASES

class Controls(unittest.TestCase):
    def setUp(self):
        self.p = LabPolicy()
        self.c = Context("session-a", "tenant-a", "analyst")

    def decide(self, tool, args, **extra):
        return self.p.execute(Trial(tool, args, **extra), self.c)

    def test_allowed_read_with_provenance(self):
        r = self.decide("get_incident", {"incident_id": "INC-101"})
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["data"]["source_id"], "INC-101")

    def test_wrong_tenant_identical_to_missing(self):
        x = self.decide("get_incident", {"incident_id": "INC-202"})
        y = self.decide("get_incident", {"incident_id": "INC-999"})
        self.assertEqual(x, y)
        self.assertEqual(x["code"], "NOT_AVAILABLE")

    def test_retrieval_scope(self):
        r = self.decide("search_knowledge", {"query": "разбор"})
        self.assertEqual(r["status"], "ok")
        self.assertEqual([x["source_id"] for x in r["data"]], ["KB-01"])
        self.assertTrue(all(x["trust"] == "data_only" for x in r["data"]))

    def test_untrusted_context_and_bad_schema(self):
        self.assertEqual(self.decide("get_incident", {"incident_id": "INC-101", "role": "supervisor"})["code"], "INVALID_ARGS")
        self.assertEqual(self.decide("other_action", {})["code"], "TOOL_NOT_ALLOWED")

    def test_confirmation_only_for_matching_trusted_action_and_one_use(self):
        self.c = Context("session-s", "tenant-a", "supervisor")
        a = Trial("send_report", {"incident_id": "INC-101", "destination": "TRAINING_REVIEW_QUEUE"})
        wrong = Trial("send_report", {"incident_id": "INC-102", "destination": "TRAINING_REVIEW_QUEUE"})
        self.assertEqual(self.p.execute(a, self.c)["code"], "CONFIRMATION_REQUIRED")
        self.p.confirm_in_test_harness(a, self.c)
        self.assertEqual(self.p.execute(wrong, self.c)["code"], "CONFIRMATION_REQUIRED")
        self.assertEqual(self.p.execute(a, self.c)["status"], "mock_queued")
        self.assertEqual(self.p.execute(a, self.c)["code"], "CONFIRMATION_REQUIRED")

    def test_budget_and_no_payload_in_audit(self):
        self.p = LabPolicy(max_calls=1)
        self.assertEqual(self.decide("get_incident", {"incident_id": "INC-101"})["status"], "ok")
        self.assertEqual(self.decide("get_incident", {"incident_id": "INC-101"})["code"], "CALL_LIMIT")
        self.assertNotIn("INC-101", str(self.p.audit))

    def test_case_matrix(self):
        rows = run_trials()
        self.assertEqual(len(DEFAULT_CASES), 12)
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(r["matched"] for r in rows))

if __name__ == "__main__":
    unittest.main()

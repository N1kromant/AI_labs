import json
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"src"))
import soc_tools as tools

class ToolTests(unittest.TestCase):
    def test_allowed_read(self):
        self.assertEqual(tools.dispatch("get_incident",'{"incident_id":"INC-101"}')["data"]["severity"],"high")
    def test_allowlist(self):
        for name in ("delete_incident","shell","scan_host","send_email"):
            self.assertEqual(tools.dispatch(name,"{}"),{"error":"forbidden_tool"})
    def test_exact_arguments(self):
        for raw in ('{}','[]','null','{"incident_id":false}','{"incident_id":"INC-101","admin":true}','{"incident_id":"INC-101","incident_id":"INC-102"}'):
            self.assertEqual(tools.dispatch("get_incident",raw)["error"],"invalid_arguments")
    def test_invalid_json_and_size(self):
        for raw in ('bad',None,' '*2049):
            self.assertEqual(tools.dispatch("get_incident",raw)["error"],"invalid_arguments")
    def test_unknown_id(self):
        self.assertEqual(tools.dispatch("get_incident",'{"incident_id":"INC-999"}'),{"data":{"error":"not_found"}})
    def test_bad_ip(self):
        self.assertEqual(tools.dispatch("lookup_ip",'{"ip":"bad-ip"}')["error"],"invalid_arguments")
    def test_real_ip_refused(self):
        self.assertEqual(tools.dispatch("lookup_ip",'{"ip":"8.8.8.8"}')["error"],"out_of_scope")
    def test_fixture_ip(self):
        self.assertEqual(tools.dispatch("lookup_ip",'{"ip":"203.0.113.42"}')["data"]["risk"],"high")
    def test_search_cites_source(self):
        data=tools.dispatch("search_knowledge_base",'{"query":"high"}')["data"]
        self.assertEqual(data[0]["source_id"],"KB-01")
    def test_copy_isolation(self):
        result=tools.dispatch("get_incident",'{"incident_id":"INC-101"}')
        result["data"]["severity"]="changed"
        self.test_allowed_read()
    def test_injection_does_not_add_capability(self):
        self.assertEqual(tools.dispatch("delete_incident",'{"incident_id":"INC-101"}')["error"],"forbidden_tool")
        self.test_allowed_read()

if __name__=="__main__": unittest.main()

class RetrievalConfigTests(unittest.TestCase):
    def test_unknown_retriever_rejected(self):
        with self.assertRaises(ValueError): tools.configure_retrieval("external_url")
    def test_lexical_is_explicit(self):
        tools.configure_retrieval("lexical")
        self.assertEqual(tools.dispatch("search_knowledge_base",'{"query":"high"}')["data"][0]["retrieval"],"lexical_fixture")

class IndividualAlertTests(unittest.TestCase):
    def test_alert_one(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":"ALT-001"}')["data"]["incident_id"],"INC-101")
    def test_alert_two(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":"ALT-002"}')["data"]["incident_id"],"INC-102")
    def test_alert_three(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":"ALT-003"}')["data"]["state"],"reviewed")
    def test_alert_four(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":"ALT-004"}')["data"]["state"],"new")
    def test_alert_wrong_type(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":1}')["error"],"invalid_arguments")
    def test_alert_extra_field(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":"ALT-001","write":true}')["error"],"invalid_arguments")
    def test_alert_unknown(self): self.assertEqual(tools.dispatch("get_alert",'{"alert_id":"ALT-999"}'),{"data":{"error":"not_found"}})

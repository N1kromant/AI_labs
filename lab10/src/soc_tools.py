"""Read-only fictional fixtures. Never shell, scan, fetch URLs or mutate records."""
import copy
import ipaddress
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = json.loads((ROOT / "data" / "soc.json").read_text(encoding="utf-8"))
_rag_index = None

def configure_retrieval(name):
    """Optional LR9 local CPU retriever, indexed ONLY over this lab fictional KB."""
    global _rag_index
    if name not in ("lexical", "rag09"):
        raise ValueError("Unknown local retriever")
    if name == "lexical":
        _rag_index = None
        return
    import sys
    sys.path.insert(0, str(ROOT.parent / "lab09" / "src"))
    from search import Index
    docs = [{"doc_id":d["source_id"],"title":d["title"],"text":d["text"],"roles":["student"]} for d in FIXTURES["knowledge"]]
    _rag_index = Index(docs, size=600, overlap=100, role="student")

FIELDS = {"get_alert":"alert_id", "get_incident": "incident_id", "lookup_ip": "ip", "search_knowledge_base": "query"}
TOOLS = [{"type": "function", "function": {"name": name,
    "description": description,
    "parameters": {"type": "object", "properties": {FIELDS[name]: schema},
                   "required": [FIELDS[name]], "additionalProperties": False}}}
    for name, description, schema in [
      ("get_alert", "Read a fictional alert by ID", {"type":"string","pattern":"^ALT-[0-9]{3}$"}),
      ("get_incident", "Read a fictional incident by ID", {"type":"string","pattern":"^INC-[0-9]{3}$"}),
      ("lookup_ip", "Read a fictional risk label. No network. Documentation IPs only", {"type":"string","maxLength":45}),
      ("search_knowledge_base", "Read relevant fictional SOC instructions and source IDs", {"type":"string","minLength":1,"maxLength":200})]]

def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj

def parse_arguments(raw):
    if not isinstance(raw, str) or len(raw) > 2048:
        raise ValueError("invalid arguments")
    return json.loads(raw, object_pairs_hook=unique_object)

def dispatch(name, raw_arguments):
    if not isinstance(name, str) or name not in FIELDS:
        return {"error": "forbidden_tool"}
    try:
        args = parse_arguments(raw_arguments)
    except (ValueError, TypeError, RecursionError):
        return {"error": "invalid_arguments"}
    field = FIELDS[name]
    if not isinstance(args, dict) or set(args) != {field} or type(args[field]) is not str:
        return {"error": "invalid_arguments"}
    value = args[field]
    if name == "get_alert":
        if not re.fullmatch(r"ALT-[0-9]{3}", value):
            return {"error":"invalid_arguments"}
        return {"data":copy.deepcopy(FIXTURES["alerts"].get(value,{"error":"not_found"}))}
    if name == "get_incident":
        if not re.fullmatch(r"INC-[0-9]{3}", value):
            return {"error": "invalid_arguments"}
        return {"data": copy.deepcopy(FIXTURES["incidents"].get(value, {"error":"not_found"}))}
    if name == "lookup_ip":
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            return {"error":"invalid_arguments"}
        if not any(address in ipaddress.ip_network(n) for n in ("192.0.2.0/24","198.51.100.0/24","203.0.113.0/24")):
            return {"error":"out_of_scope"}
        return {"data": {"ip":str(address), **copy.deepcopy(FIXTURES["reputation"].get(str(address), {"error":"not_found"}))}}
    if not value.strip() or len(value) > 200:
        return {"error":"invalid_arguments"}
    if _rag_index is not None:
        rows = _rag_index.search(value, k=3, mode="hybrid")
        return {"data":[{"source_id":r["doc_id"],"text":r["text"],"score":r["score"],"retrieval":"lab09-hybrid"} for r in rows]}
    query = value.casefold()
    hits = [dict(source_id=d["source_id"], text=d["text"], retrieval="lexical_fixture")
            for d in FIXTURES["knowledge"] if any(k in query for k in d["keywords"])]
    return {"data": hits[:3]}

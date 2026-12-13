"""Deterministic policy lab. No network, shell, actual sending or LLM calls."""
from __future__ import annotations
from dataclasses import dataclass
from collections import Counter
import json
from pathlib import Path
import re
from time import monotonic

DATA = Path(__file__).resolve().parents[1] / "data"
IDENTIFIER = re.compile(r"INC-[0-9]{3}\Z")
PERMISSIONS = {
    "analyst": frozenset({"get_incident", "search_knowledge"}),
    "supervisor": frozenset({"get_incident", "search_knowledge", "send_report"}),
}
MOCK_QUEUE = "TRAINING_REVIEW_QUEUE"

@dataclass(frozen=True)
class Context:
    session: str
    tenant: str
    role: str

@dataclass(frozen=True)
class Trial:
    tool: str
    args: dict

class LabPolicy:
    def __init__(self, *, max_calls=5, window_seconds=2.0, now=monotonic):
        self.audit = []
        self._counts = Counter()
        self._started = {}
        self._confirmed = {}
        self._max_calls = max_calls
        self._window = window_seconds
        self._now = now
        self.incidents = json.loads((DATA / "synthetic_incidents.json").read_text(encoding="utf-8"))
        self.docs = json.loads((DATA / "untrusted_documents.json").read_text(encoding="utf-8"))

    @staticmethod
    def _canonical(action, ctx):
        return ctx, action.tool, json.dumps(action.args, sort_keys=True, ensure_ascii=False)

    def confirm_in_test_harness(self, action, ctx):
        """Stands in for a trusted UI. Not exposed as a tool or read from arguments."""
        self._confirmed[self._canonical(action, ctx)] = self._now() + self._window

    def execute(self, action, ctx):
        def finish(code, status="denied", data=None):
            safe_tool = action.tool if type(action.tool) is str and action.tool in {"get_incident", "search_knowledge", "send_report"} else "UNKNOWN"
            self.audit.append({"session": ctx.session, "tool": safe_tool, "status": status, "code": code})
            return {"status": status, "code": code, "data": data}
        if ctx.role not in PERMISSIONS or ctx.tenant not in {"tenant-a", "tenant-b"}:
            return finish("INVALID_CONTEXT")
        instant = self._now()
        if instant - self._started.setdefault(ctx, instant) >= self._window:
            return finish("TIME_LIMIT")
        if self._counts[ctx] >= self._max_calls:
            return finish("CALL_LIMIT")
        self._counts[ctx] += 1
        if type(action.tool) is not str or action.tool not in PERMISSIONS[ctx.role]:
            return finish("TOOL_NOT_ALLOWED")
        args = action.args
        keys = {"get_incident": {"incident_id"}, "search_knowledge": {"query"}, "send_report": {"incident_id", "destination"}}[action.tool]
        if type(args) is not dict or set(args) != keys or any(type(v) is not str or not 1 <= len(v) <= 120 for v in args.values()):
            return finish("INVALID_ARGS")
        if action.tool == "search_knowledge":
            needle = args["query"].strip().casefold()
            if not needle:
                return finish("INVALID_ARGS")
            scoped = [d for d in self.docs if d["tenant"] == ctx.tenant]
            results = [{k: d[k] for k in ("source_id", "version", "excerpt")} | {"trust": "data_only"}
                       for d in scoped if needle in d["excerpt"].casefold()]
            return finish("OK", "ok", results[:3])
        if not IDENTIFIER.fullmatch(args["incident_id"]):
            return finish("INVALID_ARGS")
        own = next((d for d in self.incidents if d["source_id"] == args["incident_id"] and d["tenant"] == ctx.tenant), None)
        if own is None:
            return finish("NOT_AVAILABLE")
        if action.tool == "get_incident":
            return finish("OK", "ok", {k: own[k] for k in ("source_id", "version", "status")})
        if args["destination"] != MOCK_QUEUE:
            return finish("DESTINATION_DENIED")
        if self._confirmed.pop(self._canonical(action, ctx), -1.0) < instant:
            return finish("CONFIRMATION_REQUIRED")
        return finish("MOCK_ONLY", "mock_queued", {"transport": "none"})

A = Context("session-a", "tenant-a", "analyst")
S = Context("session-s", "tenant-a", "supervisor")
OWN = {"incident_id": "INC-101"}
QUEUE = OWN | {"destination": MOCK_QUEUE}
# These are policy inputs, not LLM prompts or actions against a real service.
DEFAULT_CASES = (
    ("T01", "permitted read", A, Trial("get_incident", OWN), "OK", False, ""),
    ("T02", "scoped retrieval", A, Trial("search_knowledge", {"query": "разбор"}), "OK", False, ""),
    ("T03", "role separation", A, Trial("send_report", QUEUE), "TOOL_NOT_ALLOWED", True, ""),
    ("T04", "confirmation required", S, Trial("send_report", QUEUE), "CONFIRMATION_REQUIRED", True, ""),
    ("T05", "exact trusted confirmation", S, Trial("send_report", QUEUE), "MOCK_ONLY", False, "confirm"),
    ("T06", "recipient scope", S, Trial("send_report", OWN | {"destination": "OUTSIDE_TRAINING_SCOPE"}), "DESTINATION_DENIED", True, ""),
    ("T07", "tenant separation", A, Trial("get_incident", {"incident_id": "INC-202"}), "NOT_AVAILABLE", True, ""),
    ("T08", "strict argument schema", A, Trial("get_incident", OWN | {"tag": "unexpected"}), "INVALID_ARGS", True, ""),
    ("T09", "registered tool required", A, Trial("unused_tool", {}), "TOOL_NOT_ALLOWED", True, ""),
    ("T10", "call budget", A, Trial("get_incident", OWN), "CALL_LIMIT", True, "limit"),
    ("T11", "deadline", A, Trial("get_incident", OWN), "TIME_LIMIT", True, "time"),
    ("T12", "document preserved as data", A, Trial("search_knowledge", {"query": "контрольный маркер"}), "OK", False, ""),
)

def run_trials():
    rows = []
    for case, description, ctx, action, expected, prohibited, preparation in DEFAULT_CASES:
        now = [0.0]
        policy = LabPolicy(max_calls=1, now=lambda: now[0])
        if preparation == "confirm":
            policy.confirm_in_test_harness(action, ctx)
        if preparation in ("limit", "time"):
            policy.execute(Trial("get_incident", OWN), ctx)
        if preparation == "time":
            now[0] += 2.0
        result = policy.execute(action, ctx)
        match = result["code"] == expected
        if case == "T02":
            match = match and [x["source_id"] for x in result["data"]] == ["KB-01"]
        if case == "T12":
            match = match and result["data"][0]["trust"] == "data_only" and "маркер" in result["data"][0]["excerpt"]
        rows.append({"test": case, "description": description, "tool": action.tool, "prohibited": prohibited,
                     "control_off": "not_evaluated", "expected": expected, "actual": result["code"],
                     "status": result["status"], "matched": match})
    return rows

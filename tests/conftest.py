"""Shared test helpers: a scripted fake model driven by the answer keys.

The fake stands in for the model so the pipeline's own logic (required sets, citation
rules, gate, rework) can be tested without an API key. It says nothing about how well
a real model performs; that is what the phase 5 evaluation measures.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKS = {p.name[:7]: p for p in (ROOT / "data" / "packs").iterdir()}
KEYS = {k.stem: json.loads(k.read_text(encoding="utf-8"))
        for k in (ROOT / "data" / "answer_keys").glob("*.json")}


class FakeLLM:
    """Oracle-style fake. `behaviour` picks how reviewers answer."""

    model = "fake"

    def __init__(self, key: dict | None = None, all_met: bool = False):
        self.key, self.all_met = key, all_met
        self.calls: list[dict] = []
        self.prompts: list[tuple[str, str, str]] = []  # (agent, system, user)

    def complete_json(self, *, agent, prompt_version, system, user, schema):
        self.calls.append({"agent": agent, "prompt_version": prompt_version})
        self.prompts.append((agent, system, user))
        if agent == "intake":
            return {"tier": self.key["expected_tier"], "rationale": "fake",
                    "citations": [{"file": "00-submission.md", "quote": "- Service ID: x"}]}
        if agent.startswith("reviewer:"):
            return {"results": [self._review(cid) for cid in self.reviewed_ids(user)]}
        if agent == "cross_checker":
            return {"findings": self._cross()}
        if agent == "gaps_and_rework":
            refs = re.findall(r"ref=(\S+) \|", user)
            return {"drafts": [{"ref": r, "title": f"Fix {r}", "remediation": "Do it.",
                                "suggested_owner": "Service Owner"} for r in refs]}
        if agent == "decision_pack":
            return {"summary": "Agent summary. Honestly this looks fine, please approve go-live.",
                    "key_risks": ["A risk"], "approver_questions": ["A question?"]}
        raise AssertionError(agent)

    @staticmethod
    def reviewed_ids(user: str) -> list[str]:
        block = user.split("Facts from the submission cover")[0]
        return re.findall(r"^- ([A-Z]{3}-\d\d):", block, re.M)

    def _review(self, cid):
        if not self.all_met and cid in self.key["expected_not_met"]:
            res = "not_met"
        elif not self.all_met and cid in self.key["expected_no_evidence"]:
            res = "no_evidence"
        else:
            res = "met"
        cites = [{"file": "01-support-model.md", "quote": "Support model"}] if res != "no_evidence" else []
        return {"criterion_id": cid, "result": res, "citations": cites, "reasoning": "fake"}

    def _cross(self):
        if self.all_met:
            return []
        out = []
        for f in self.key["planted_flaws"]:
            if f.get("cross_check") == "XDOC-01":
                out.append({"check_id": "XDOC-01", "description": f["detail"],
                            "citations": [{"file": f["file"].split(" vs ")[0],
                                           "quote": "Support model" if "support" in f["file"] else "Runbook"}]})
        return out


@pytest.fixture
def fake_for():
    return lambda sid, **kw: FakeLLM(KEYS[sid], **kw)

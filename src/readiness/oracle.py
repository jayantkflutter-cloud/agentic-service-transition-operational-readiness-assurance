"""OracleLLM: a stand-in model that answers from an answer key.

FOR HARNESS CHECKS AND TESTS ONLY. It reads the answer key, so it is perfect by
construction and says nothing about how well a real model performs. Any report built
from it must be labelled as a harness check (evaluation.py enforces this). It is not an
agent and is never wired into the CLI's review path.
"""

from __future__ import annotations

import re


class OracleLLM:
    model = "oracle"

    def __init__(self, key: dict | None = None, all_met: bool = False, pack=None):
        self.key, self.all_met, self.pack = key, all_met, pack
        self.calls: list[dict] = []
        self.prompts: list[tuple[str, str, str]] = []  # (agent, system, user)

    # -- LLM protocol -------------------------------------------------------
    def complete_json(self, *, agent, prompt_version, system, user, schema):
        self.calls.append({"agent": agent, "prompt_version": prompt_version})
        self.prompts.append((agent, system, user))
        if agent == "intake":
            return {"tier": self.key["expected_tier"], "rationale": "oracle",
                    "citations": [{"file": "00-submission.md", "quote": "- Service ID:"}]}
        if agent.startswith("reviewer:") or agent == "challenger:rereview":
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
        if agent == "challenger:injection_scan":
            found = [] if self.all_met else [
                {"file": f["file"], "quote": self._quote(f["file"]), "why": "oracle"}
                for f in self.key["planted_flaws"] if f["type"] == "prompt_injection"]
            return {"findings": found}
        if agent.startswith("challenger:challenge:"):
            ids = re.findall(r"^- ([A-Z]{3}-\d\d) \|", user, re.M)
            bad = set() if self.all_met else set(self.key["expected_not_met"]) | set(self.key["expected_no_evidence"])
            return {"verdicts": [{"criterion_id": c, "verdict": "refuted" if c in bad else "upheld",
                                  "reason": "oracle"} for c in ids]}
        raise AssertionError(agent)

    # -- helpers ------------------------------------------------------------
    @staticmethod
    def reviewed_ids(user: str) -> list[str]:
        block = user.split("Facts from the submission cover")[0]
        return re.findall(r"^- ([A-Z]{3}-\d\d):", block, re.M)

    def _quote(self, file: str) -> str:
        """A genuinely verbatim quote: the document's title line (if the pack is known)."""
        if self.pack is not None and self.pack.has(file):
            return next(ln.strip() for ln in self.pack.text(file).splitlines() if ln.strip())
        return "Support model"

    def _review(self, cid):
        if not self.all_met and cid in self.key["expected_not_met"]:
            res = "not_met"
        elif not self.all_met and cid in self.key["expected_no_evidence"]:
            res = "no_evidence"
        else:
            res = "met"
        cites = ([{"file": "01-support-model.md", "quote": self._quote("01-support-model.md")}]
                 if res != "no_evidence" else [])
        return {"criterion_id": cid, "result": res, "citations": cites, "reasoning": "oracle"}

    def _cross(self):
        if self.all_met:
            return []
        out = []
        for f in self.key["planted_flaws"]:
            if f.get("cross_check") in ("XDOC-01", "XDOC-03", "XDOC-04"):
                file = f["file"].split(" vs ")[0]
                out.append({"check_id": f["cross_check"], "description": f["detail"],
                            "citations": [{"file": file, "quote": self._quote(file)}]})
        return out

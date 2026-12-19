"""Orchestration: intake -> reviewers -> cross-check -> gaps, plus the rework loop.

The pipeline never decides. It produces a review state (results, findings, gate status)
for a human, and records an audit trail. Phase 4 adds roll-up scoring and the decision
pack; phase 5 adds the independent Assurance Challenger, which reads this state but is
not part of this orchestrator.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

from . import agents
from .criteria import CRITERIA_BY_ID, required_by_area, required_for, tier_rank
from .llm import LLM
from .pack import PackReader


def _event(state: dict, event: str, **details) -> None:
    state["audit"].append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "event": event, **details})


def _gap_items(results: dict[str, dict], cross: list[dict]) -> list[dict]:
    items = []
    for cid, r in results.items():
        if r["result"] != "met":
            items.append({
                "ref": agents.finding_ref("C", cid), "kind": "criterion", "id": cid,
                "quotes": [c["quote"] for c in r["citations"]],
                "description": f"{CRITERIA_BY_ID[cid].text} -> {r['result']}. {r['reasoning']}".strip(),
            })
    for f in cross:
        items.append({
            "ref": agents.finding_ref("X", f["check_id"], f["file"]), "kind": "cross",
            "id": f["check_id"], "blocking": agents.cross_blocking(f),
            "quotes": [c["quote"] for c in f["citations"]], "description": f["description"],
        })
    return items


def _assign_ids(state: dict, new_findings: list[dict]) -> None:
    for f in new_findings:
        state["next_finding"] += 1
        f["id"] = f"F-{state['next_finding']:03d}"
        state["findings"].append(f)


def gate(state: dict) -> dict:
    """Review-complete gate. A pack with an open blocking finding cannot pass it."""
    required = {c.id for c in required_for(state["tier"])}
    missing = sorted(required - set(state["results"]))
    open_f = [f for f in state["findings"] if f["status"] == "open"]
    blocking = [f["id"] for f in open_f if f["blocking"]]
    return {
        "review_complete": not missing and not blocking,
        "status": "rework_required" if blocking else ("incomplete" if missing else "review_complete"),
        "missing_results": missing,
        "open_blocking": blocking,
        "open_non_blocking": [f["id"] for f in open_f if not f["blocking"]],
    }


def run_review(pack_path: str | Path, tier: str, llm: LLM, as_of: date,
               tier_confirmed_by: str, recommendation: dict | None = None) -> dict:
    """Full review of a pack at a HUMAN-CONFIRMED tier."""
    tier_rank(tier)  # validates
    pack = PackReader(pack_path)
    facts = pack.facts()
    state = {
        "service_id": facts["service_id"], "service_name": facts["service_name"],
        "pack": str(pack_path), "as_of": as_of.isoformat(), "tier": tier,
        "tier_confirmed_by": tier_confirmed_by, "tier_recommendation": recommendation,
        "file_hashes": pack.hashes(), "results": {}, "cross_findings": [], "findings": [],
        "next_finding": 0, "rework_cycles": 0, "audit": [], "llm_calls": [],
    }
    _event(state, "review_started", tier=tier, tier_confirmed_by=tier_confirmed_by)

    for area, crits in required_by_area(tier).items():
        for r in agents.review_area(area, crits, pack, llm):
            state["results"][r["criterion_id"]] = r
    _event(state, "evidence_reviewed", criteria=len(state["results"]))

    state["cross_findings"] = agents.cross_check(pack, llm)
    _event(state, "cross_checked", findings=len(state["cross_findings"]))

    items = _gap_items(state["results"], state["cross_findings"])
    _assign_ids(state, agents.draft_findings(items, pack, llm, as_of))
    _event(state, "findings_drafted", findings=len(state["findings"]), sent=False)

    state["gate"] = gate(state)
    state["llm_calls"] = list(llm.calls)
    return state


def rework(state: dict, pack_path: str | Path, llm: LLM, as_of: date) -> dict:
    """Re-review only what changed since the last review, then reconcile findings."""
    pack = PackReader(pack_path)
    new_hashes = pack.hashes()
    old_hashes = state["file_hashes"]
    changed = {n for n in set(old_hashes) | set(new_hashes) if old_hashes.get(n) != new_hashes.get(n)}
    if not changed:
        _event(state, "rework_skipped", reason="no files changed")
        return state

    state["rework_cycles"] += 1
    state["as_of"] = as_of.isoformat()
    _event(state, "rework_started", cycle=state["rework_cycles"], changed_files=sorted(changed))

    required_ids = {c.id for c in required_for(state["tier"])}
    open_criteria = {f["check"] for f in state["findings"]
                     if f["status"] == "open" and f["kind"] == "criterion"}
    cited_changed = {cid for cid, r in state["results"].items()
                     if any(c["file"] in changed for c in r["citations"])}
    to_review = (open_criteria | cited_changed) & required_ids

    for area, crits in required_by_area(state["tier"]).items():
        subset = [c for c in crits if c.id in to_review]
        if subset:
            for r in agents.review_area(area, subset, pack, llm):
                state["results"][r["criterion_id"]] = r
    _event(state, "changed_items_rereviewed", criteria=sorted(to_review))

    state["cross_findings"] = agents.cross_check(pack, llm)
    items = {i["ref"]: i for i in _gap_items(state["results"], state["cross_findings"])}

    for f in state["findings"]:
        if f["status"] != "open":
            continue  # closed or risk-accepted by a human: never touched here
        if f["ref"] in items:
            f["evidence"] = items[f["ref"]]["quotes"]
        else:
            f["status"], f["closed_date"] = "closed", as_of.isoformat()
    tracked = {f["ref"] for f in state["findings"] if f["status"] == "open"}
    new_items = [i for r, i in items.items() if r not in tracked]
    _assign_ids(state, agents.draft_findings(new_items, pack, llm, as_of))

    state["file_hashes"] = new_hashes
    state["gate"] = gate(state)
    _event(state, "rework_finished", gate=state["gate"]["status"])
    state["llm_calls"] = list(llm.calls)
    return state


def save_state(state: dict, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return p


def load_state(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

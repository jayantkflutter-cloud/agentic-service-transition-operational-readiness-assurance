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

from . import agents, assurance
from . import localrules
from .criteria import criterion_by_id, required_by_area, required_for, tier_rank
from .localrules import local_of
from .llm import LLM
from .pack import PackReader


def _event(state: dict, event: str, **details) -> None:
    state["audit"].append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "event": event, **details})


def _gap_items(results: dict[str, dict], cross: list[dict], local=()) -> list[dict]:
    items = []
    for cid, r in results.items():
        if r["result"] != "met":
            crit = criterion_by_id(cid, local)
            items.append({
                "ref": agents.finding_ref("C", cid), "kind": "criterion", "id": cid,
                "quotes": [c["quote"] for c in r["citations"]],
                "blocking": crit.blocking, "local_source": crit.source if crit.local else None,
                "description": f"{crit.text} -> {r['result']}. {r['reasoning']}".strip(),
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
    required = {c.id for c in required_for(state["tier"], local_of(state))}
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
               tier_confirmed_by: str, recommendation: dict | None = None,
               local_rules: str | Path | None = None) -> dict:
    """Full review of a pack at a HUMAN-CONFIRMED tier.

    `local_rules` is an optional file of an organisation's own approved rules. It is validated
    (LocalRulesError if refused) and frozen into the state; see localrules.py."""
    tier_rank(tier)  # validates
    pack = PackReader(pack_path)
    facts = pack.facts()
    snapshot = localrules.load(local_rules, facts["submitted_by"], as_of) if local_rules else None
    state = {
        "service_id": facts["service_id"], "service_name": facts["service_name"],
        "pack": str(pack_path), "as_of": as_of.isoformat(), "tier": tier,
        "tier_confirmed_by": tier_confirmed_by, "tier_recommendation": recommendation,
        "file_hashes": pack.hashes(), "results": {}, "cross_findings": [], "findings": [],
        "next_finding": 0, "rework_cycles": 0, "audit": [], "llm_calls": [],
        "local_rules": snapshot,
    }
    _event(state, "review_started", tier=tier, tier_confirmed_by=tier_confirmed_by)
    if snapshot:
        _event(state, "local_rules_applied", file=snapshot["file"], rules=len(snapshot["rules"]),
               file_sha256=snapshot["file_sha256"], rules_sha256=snapshot["rules_sha256"],
               review_overdue=[r["id"] for r in localrules.overdue(snapshot, as_of)],
               review_due_soon=[r["id"] for r in localrules.due_soon(snapshot, as_of)])
    local = local_of(state)

    for area, crits in required_by_area(tier, local).items():
        for r in agents.review_area(area, crits, pack, llm):
            state["results"][r["criterion_id"]] = r
    _event(state, "evidence_reviewed", criteria=len(state["results"]))

    state["cross_findings"] = agents.cross_check(pack, llm)
    _event(state, "cross_checked", findings=len(state["cross_findings"]))

    items = _gap_items(state["results"], state["cross_findings"], local)
    _assign_ids(state, agents.draft_findings(items, pack, llm, as_of))
    _event(state, "findings_drafted", findings=len(state["findings"]), sent=False)

    state["gate"] = gate(state)
    assurance.record_snapshot(state, "review")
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

    local = local_of(state)   # frozen at review time: rework never re-reads the rules file
    required_ids = {c.id for c in required_for(state["tier"], local)}
    open_criteria = {f["check"] for f in state["findings"]
                     if f["status"] == "open" and f["kind"] == "criterion"}
    cited_changed = {cid for cid, r in state["results"].items()
                     if any(c["file"] in changed for c in r["citations"])}
    to_review = (open_criteria | cited_changed) & required_ids

    for area, crits in required_by_area(state["tier"], local).items():
        subset = [c for c in crits if c.id in to_review]
        if subset:
            for r in agents.review_area(area, subset, pack, llm):
                state["results"][r["criterion_id"]] = r
    _event(state, "changed_items_rereviewed", criteria=sorted(to_review))

    state["cross_findings"] = agents.cross_check(pack, llm)
    items = {i["ref"]: i for i in _gap_items(state["results"], state["cross_findings"], local)}

    for f in state["findings"]:
        if f["status"] != "open":
            continue  # closed, risk-accepted or dismissed by a human: never touched here
        if f["ref"] in items:
            f["evidence"] = items[f["ref"]]["quotes"]
        else:
            f["status"], f["closed_date"] = "closed", as_of.isoformat()
    tracked = {f["ref"] for f in state["findings"] if f["status"] in ("open", "risk_accepted", "dismissed")}
    new_items = [i for r, i in items.items() if r not in tracked]
    _assign_ids(state, agents.draft_findings(new_items, pack, llm, as_of))

    state["file_hashes"] = new_hashes
    state["gate"] = gate(state)
    assurance.record_snapshot(state, f"rework {state['rework_cycles']}")
    _event(state, "rework_finished", gate=state["gate"]["status"])
    state["llm_calls"] = list(llm.calls)
    return state


DECISIONS = ("go-live", "conditional-go", "defer")


def accept_risk(state: dict, finding_id: str, by: str, rationale: str, as_of: date) -> dict:
    """HUMAN ONLY. Formally accept the risk behind an open finding.
    Agents have no path to this function; it is reachable only from the CLI."""
    if not by.strip() or not rationale.strip():
        raise ValueError("risk acceptance needs a named person and a rationale")
    f = next((f for f in state["findings"] if f["id"] == finding_id), None)
    if f is None or f["status"] != "open":
        raise ValueError(f"{finding_id} is not an open finding")
    f.update(status="risk_accepted", accepted_by=by.strip(), accepted_date=as_of.isoformat(),
             accepted_rationale=rationale.strip())
    state["as_of"] = as_of.isoformat()
    state["gate"] = gate(state)
    assurance.record_snapshot(state, f"risk accepted {finding_id}")
    _event(state, "risk_accepted", finding=finding_id, by=by.strip(), rationale=rationale.strip())
    return state


def dismiss_finding(state: dict, finding_id: str, by: str, reason: str, as_of: date) -> dict:
    """HUMAN ONLY. Record that an open finding is NOT an issue (a false alarm).

    Different from accept_risk, which says the issue is real and is being tolerated. Needs a
    named person and a reason, is logged, and is listed on the decision pack and in the audit
    trail so the approver sees every dismissal. Agents have no path to this function; it is
    reachable only from the CLI. It does not silence the Challenger, which works from the pack."""
    if not by.strip() or not reason.strip():
        raise ValueError("dismissing a finding needs a named person and a reason")
    f = next((f for f in state["findings"] if f["id"] == finding_id), None)
    if f is None or f["status"] != "open":
        raise ValueError(f"{finding_id} is not an open finding")
    f.update(status="dismissed", dismissed_by=by.strip(), dismissed_date=as_of.isoformat(),
             dismissed_reason=reason.strip())
    state["as_of"] = as_of.isoformat()
    state["gate"] = gate(state)
    assurance.record_snapshot(state, f"dismissed {finding_id} as not an issue")
    _event(state, "finding_dismissed", finding=finding_id, by=by.strip(), reason=reason.strip())
    return state


def record_decision(state: dict, decision: str, by: str, rationale: str, as_of: date) -> dict:
    """HUMAN ONLY. Log the approver's decision. A decision that differs from the
    computed recommendation is allowed but must carry a rationale and is flagged."""
    if decision not in DECISIONS:
        raise ValueError(f"decision must be one of {DECISIONS}")
    if not by.strip():
        raise ValueError("a decision needs the approver's name")
    recommended = assurance.rollup(state)["recommendation"]
    agrees = decision == recommended
    if not agrees and not rationale.strip():
        raise ValueError(f"decision differs from the recommendation ({recommended}); a rationale is required")
    entry = {"decision": decision, "by": by.strip(), "as_of": as_of.isoformat(),
             "recommended": recommended, "agrees_with_recommendation": agrees,
             "rationale": rationale.strip(), "review_complete": state["gate"]["review_complete"]}
    state.setdefault("decisions", []).append(entry)
    _event(state, "decision_recorded", **entry)
    return state


def record_spot_check(state: dict, criterion: str, agrees: bool, by: str, as_of: date,
                      note: str = "") -> dict:
    """HUMAN ONLY. Record the approver's hand-check of a `met` item against the source text."""
    r = state["results"].get(criterion)
    if r is None or r["result"] != "met":
        raise ValueError(f"{criterion} is not a 'met' item in this review")
    if not by.strip():
        raise ValueError("a spot-check needs the checker's name")
    state.setdefault("spot_checks", []).append({
        "criterion": criterion, "agrees": bool(agrees), "by": by.strip(),
        "as_of": as_of.isoformat(), "note": note.strip()})
    _event(state, "spot_check_recorded", criterion=criterion, agrees=bool(agrees), by=by.strip())
    return state


def save_state(state: dict, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return p


def load_state(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

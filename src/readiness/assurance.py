"""Assurance tracker: roll-up scores, overall status, evidence freshness, trend.

Pure, deterministic code. No model decides a status or a recommendation here; the
rules come from docs/criteria-hierarchy.md and docs/risk-tiers.md. Read-only: it
computes from a review state and never edits the pack.
"""

from __future__ import annotations

from datetime import date

from .criteria import AREA_NAMES, CRITERIA_BY_ID, required_by_area, required_for
from .pack import PackReader

READY, GAPS, NOT_READY = "Ready", "Ready with gaps", "Not ready"
RTO, CONDITIONAL = "Ready to Operate", "Conditional"
RECOMMENDATION = {RTO: "go-live", CONDITIONAL: "conditional-go", NOT_READY: "defer"}


def _open(state: dict, kind: str | None = None) -> list[dict]:
    return [f for f in state["findings"]
            if f["status"] == "open" and (kind is None or f["kind"] == kind)]


# Results that count as satisfied. The last two can only be set by a named human.
SATISFIED = ("met", "risk_accepted", "dismissed")


def effective_results(state: dict) -> dict[str, str]:
    """met / not_met / no_evidence / risk_accepted / dismissed (only a human can set the last two)."""
    accepted = {f["check"] for f in state["findings"]
                if f["kind"] == "criterion" and f["status"] == "risk_accepted"}
    dismissed = {f["check"] for f in state["findings"]
                 if f["kind"] == "criterion" and f["status"] == "dismissed"}
    out = {}
    for c in required_for(state["tier"]):
        r = state["results"].get(c.id)
        res = r["result"] if r else "no_evidence"
        out[c.id] = ("risk_accepted" if res != "met" and c.id in accepted
                     else "dismissed" if res != "met" and c.id in dismissed else res)
    return out


def rollup(state: dict) -> dict:
    eff = effective_results(state)
    open_crit = {f["check"]: f for f in _open(state, "criterion")}
    areas = {}
    for area, crits in required_by_area(state["tier"]).items():
        ok = sum(1 for c in crits if eff[c.id] in SATISFIED)
        blocking, non_blocking = [], []
        for c in crits:
            if eff[c.id] in SATISFIED:
                continue
            f = open_crit.get(c.id)
            # An unmet criterion with no open finding is treated as its default severity,
            # so a missing record can never make a gap disappear.
            is_blocking = f["blocking"] if f else c.blocking
            (blocking if is_blocking else non_blocking).append(c.id)
        status = NOT_READY if blocking else (GAPS if non_blocking else READY)
        areas[area] = {"name": AREA_NAMES[area], "status": status, "met": ok,
                       "required": len(crits), "score": round(ok / len(crits), 3),
                       "open_blocking": blocking, "open_non_blocking": non_blocking}

    cross_open = _open(state, "cross")
    cross_blocking = [f["id"] for f in cross_open if f["blocking"]]
    cross_non_blocking = [f["id"] for f in cross_open if not f["blocking"]]

    statuses = {a["status"] for a in areas.values()}
    if NOT_READY in statuses or cross_blocking:
        overall = NOT_READY
    elif GAPS in statuses or cross_non_blocking:
        overall = CONDITIONAL
    else:
        overall = RTO
    required = len(eff)
    ok = sum(1 for v in eff.values() if v in SATISFIED)
    return {"overall": overall, "recommendation": RECOMMENDATION[overall],
            "score": round(ok / required, 3), "met": ok, "required": required,
            "areas": areas, "cross_open_blocking": cross_blocking,
            "cross_open_non_blocking": cross_non_blocking}


def freshness(pack: PackReader, as_of: date) -> dict:
    """Evidence dated before the last change is stale. Undated documents are flagged too."""
    last = pack.facts()["last_change_date"]
    dated = {d.file: d for d in pack.document_dates()}
    rows = []
    for name in pack.documents():
        if name == "00-submission.md":
            continue
        d = dated.get(name)
        if d is None:
            rows.append({"file": name, "date": None, "age_days": None, "state": "undated"})
            continue
        age = (as_of - date.fromisoformat(d.date)).days
        stale = bool(last) and d.date < last
        rows.append({"file": name, "date": d.date, "age_days": age,
                     "state": "stale" if stale else "fresh"})
    return {"last_change_date": last, "rows": rows,
            "stale": [r["file"] for r in rows if r["state"] == "stale"],
            "undated": [r["file"] for r in rows if r["state"] == "undated"]}


def ageing(state: dict, as_of: date) -> list[dict]:
    """Open findings with age in days and an overdue flag."""
    out = []
    for f in _open(state):
        out.append({**f,
                    "age_days": (as_of - date.fromisoformat(f["opened_date"])).days,
                    "overdue": date.fromisoformat(f["due_date"]) < as_of})
    return sorted(out, key=lambda f: (not f["blocking"], f["id"]))


def record_snapshot(state: dict, event: str) -> dict:
    """Append a point to the readiness trend. Called by the pipeline after each change."""
    r = rollup(state)
    snap = {"as_of": state["as_of"], "event": event, "cycle": state["rework_cycles"],
            "overall": r["overall"], "score": r["score"],
            "open_blocking": len([f for f in _open(state) if f["blocking"]]),
            "open_non_blocking": len([f for f in _open(state) if not f["blocking"]]),
            "area_scores": {a: v["score"] for a, v in r["areas"].items()}}
    state.setdefault("history", []).append(snap)
    return snap


def trend(state: dict) -> list[dict]:
    return list(state.get("history", []))

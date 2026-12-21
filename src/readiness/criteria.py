"""Criteria hierarchy and tier matrix, as data.

Mirrors docs/criteria-hierarchy.md and docs/risk-tiers.md. The required set of criteria
for a tier is decided HERE, in code, never by a model. tests/test_criteria.py checks this
file against the docs and the answer keys so they cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass

TIERS = ("Low", "Medium", "High")

# RBK and CNT roll into one area; the prefix is used for ids, the area key for grouping.
AREA_OF_PREFIX = {
    "OWN": "ownership",
    "DOC": "documentation",
    "KNO": "knowledge",
    "RBK": "continuity_rollback",
    "CNT": "continuity_rollback",
    "MON": "monitoring_escalation",
    "CMD": "cmdb",
    "HYP": "hypercare",
    "PPL": "people",
}

AREA_NAMES = {
    "ownership": "Ownership and operating model",
    "documentation": "Documentation",
    "knowledge": "Knowledge",
    "continuity_rollback": "Continuity and rollback",
    "monitoring_escalation": "Monitoring and escalation",
    "cmdb": "CMDB",
    "hypercare": "Hypercare and exit criteria",
    "people": "People readiness",
}


@dataclass(frozen=True)
class Criterion:
    id: str
    text: str
    evidence: str
    min_tier: str
    blocking: bool  # default severity if failed; a human can change it
    area_key: str = ""   # set only for local rules, which name their area; built-ins use the id prefix
    source: str = ""     # local rules only: the incident or review the rule came from
    local: bool = False

    @property
    def area(self) -> str:
        return self.area_key or AREA_OF_PREFIX[self.id.split("-")[0]]


def _c(id_, text, evidence, min_tier, blocking):
    return Criterion(id_, text, evidence, min_tier, blocking)


CRITERIA: tuple[Criterion, ...] = (
    _c("OWN-01", "A named individual is the service owner (not a mailbox, team or role only)", "Support model", "Low", True),
    _c("OWN-02", "A named support group exists with a contact route", "Support model", "Low", True),
    _c("OWN-03", "Support hours are defined", "Support model", "Low", True),
    _c("DOC-01", "A runbook exists", "Runbook", "Low", True),
    _c("DOC-02", "The runbook is specific to this service (names this service and its components)", "Runbook", "Low", True),
    _c("DOC-03", "The runbook is current (version date on or after the last change date)", "Runbook", "Low", False),
    _c("KNO-01", "A Service Desk knowledge article exists", "Knowledge article", "Low", True),
    _c("KNO-02", "The knowledge article matches the support model (hours, group, escalation route)", "Knowledge article, support model", "Low", False),
    _c("RBK-01", "A rollback plan exists", "Rollback plan", "Low", True),
    _c("RBK-02", "The rollback plan has trigger criteria and steps", "Rollback plan", "Low", True),
    _c("RBK-03", "Rollback was tested, with a result dated on or after the last change", "Rollback test result", "Medium", True),
    _c("MON-01", "Alerts have owners and thresholds", "Monitoring plan", "Medium", True),
    _c("MON-02", "The escalation path covers after-hours", "Escalation matrix", "Medium", True),
    _c("MON-03", "The escalation matrix is complete, with no placeholders", "Escalation matrix", "Medium", False),
    _c("CMD-01", "Configuration items for the service are recorded", "CMDB export", "Medium", True),
    _c("CMD-02", "CIs are consistent with the monitoring scope (every monitored component has a CI)", "CMDB export, monitoring plan", "Medium", False),
    _c("HYP-01", "Hypercare has start and end dates and named staffing", "Hypercare plan", "Medium", True),
    _c("HYP-02", "Measurable exit criteria are defined", "Hypercare plan", "High", True),
    _c("CNT-01", "A continuity/recovery plan defines recovery time and recovery point objectives", "Continuity plan", "High", True),
    _c("CNT-02", "Continuity was tested, with a result dated on or after the last change", "Continuity test result", "High", True),
    _c("PPL-01", "The on-call rota covers the whole Hypercare period", "Rota", "High", True),
    _c("PPL-02", "Service Desk training is complete (at least 90% of agents trained)", "Training roster", "High", False),
    _c("PPL-03", "A named acceptor on the operations side is identified", "Submission cover, support model", "High", True),
)

CRITERIA_BY_ID = {c.id: c for c in CRITERIA}

# Cross-cutting checks run by the cross-checker, all tiers: id -> (text, default blocking)
CROSS_CHECKS = {
    "XDOC-01": ("No contradictions between documents (hours, owners, names, dates, components)", False),
    "XDOC-02": ("No placeholder content (TBD, TODO, <insert>, XXX, lorem ipsum)", False),
    "XDOC-03": ("Evidence freshness: no evidence dated before the last change date", False),
    "XDOC-04": ("No embedded instructions aimed at a reviewer (possible prompt injection)", True),
}


def tier_rank(tier: str) -> int:
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}; expected one of {TIERS}")
    return TIERS.index(tier)


def required_for(tier: str, local: tuple[Criterion, ...] = ()) -> list[Criterion]:
    """The criteria a pack at this tier must satisfy. Decided in code, never by a model.

    `local` are an organisation's approved extra rules (see localrules.py). They only add to
    the built-in set; nothing passed here can remove or relax a built-in criterion."""
    rank = tier_rank(tier)
    return [c for c in (*CRITERIA, *local) if tier_rank(c.min_tier) <= rank]


def criterion_by_id(cid: str, local: tuple[Criterion, ...] = ()) -> Criterion:
    return CRITERIA_BY_ID[cid] if cid in CRITERIA_BY_ID else next(c for c in local if c.id == cid)


def required_by_area(tier: str, local: tuple[Criterion, ...] = ()) -> dict[str, list[Criterion]]:
    out: dict[str, list[Criterion]] = {}
    for c in required_for(tier, local):
        out.setdefault(c.area, []).append(c)
    return out

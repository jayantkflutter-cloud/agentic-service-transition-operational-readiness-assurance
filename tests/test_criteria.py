import re

from conftest import KEYS, ROOT

from readiness.criteria import CRITERIA, CROSS_CHECKS, required_for


def test_tier_sizes():
    assert [len(required_for(t)) for t in ("Low", "Medium", "High")] == [10, 17, 23]


def test_tiers_are_nested():
    low, med, high = (set(c.id for c in required_for(t)) for t in ("Low", "Medium", "High"))
    assert low < med < high


def test_matches_answer_keys():
    for key in KEYS.values():
        assert {c.id for c in required_for(key["expected_tier"])} == set(key["required_criteria"])


def test_matches_criteria_doc():
    doc = (ROOT / "docs" / "criteria-hierarchy.md").read_text(encoding="utf-8")
    ids = set(re.findall(r"^\| ([A-Z]{3,4}-\d\d) \|", doc, re.M))
    assert ids == {c.id for c in CRITERIA} | set(CROSS_CHECKS)


def test_blocking_defaults_match_doc():
    doc = (ROOT / "docs" / "criteria-hierarchy.md").read_text(encoding="utf-8")
    for c in CRITERIA:
        row = next(r for r in doc.splitlines() if r.startswith(f"| {c.id} |"))
        assert row.rstrip().endswith("Blocking |") == c.blocking, c.id
        assert row.split("|")[-3].strip() == c.min_tier, c.id

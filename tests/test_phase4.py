import copy
import shutil
from datetime import date

import pytest
from conftest import KEYS, PACKS, FakeLLM

from readiness import assurance, decision, pipeline
from readiness.pack import PackReader

AS_OF = date(2026, 12, 19)
NEXT_WEEK = date(2027, 1, 10)


def review(sid, work=None):
    pack = work or PACKS[sid]
    return pipeline.run_review(pack, KEYS[sid]["expected_tier"], FakeLLM(KEYS[sid]), AS_OF, "tester")


# ---------------------------------------------------------------- roll-up

@pytest.mark.parametrize("sid", ["SVC-001", "SVC-002", "SVC-003"])
def test_rollup_matches_answer_key(sid):
    r = assurance.rollup(review(sid))
    assert r["overall"] == KEYS[sid]["expected_overall_status"]
    assert r["recommendation"] == KEYS[sid]["expected_recommendation"]


def test_scores_and_area_status():
    r1 = assurance.rollup(review("SVC-001"))
    assert r1["score"] == 1.0 and all(a["status"] == "Ready" for a in r1["areas"].values())
    r2 = assurance.rollup(review("SVC-002"))
    assert r2["areas"]["monitoring_escalation"]["status"] == "Ready with gaps"
    assert r2["areas"]["ownership"]["status"] == "Ready"
    assert r2["met"] == 14 and r2["required"] == 17
    r3 = assurance.rollup(review("SVC-003"))
    assert r3["areas"]["continuity_rollback"]["status"] == "Not ready"
    assert "RBK-01" in r3["areas"]["continuity_rollback"]["open_blocking"]


def test_missing_finding_cannot_hide_a_gap():
    state = review("SVC-003")
    state["findings"] = []  # simulate a lost register
    assert assurance.rollup(state)["overall"] == assurance.NOT_READY


def test_open_blocking_cross_finding_alone_blocks():
    state = review("SVC-001")
    state["findings"].append({"id": "F-900", "ref": "X:XDOC-04:x", "kind": "cross", "check": "XDOC-04",
                              "blocking": True, "status": "open", "opened_date": "2026-12-19",
                              "due_date": "2027-01-01"})
    assert assurance.rollup(state)["recommendation"] == "defer"


# ---------------------------------------------------------------- risk acceptance

def test_risk_acceptance_is_human_and_needs_name_and_reason():
    state = review("SVC-002")
    with pytest.raises(ValueError):
        pipeline.accept_risk(state, "F-001", "", "because", AS_OF)
    with pytest.raises(ValueError):
        pipeline.accept_risk(state, "F-001", "Elena Voss", "  ", AS_OF)
    with pytest.raises(ValueError):
        pipeline.accept_risk(state, "F-999", "Elena Voss", "x", AS_OF)


def test_accepting_every_non_blocking_item_allows_go_live_but_one_is_not_enough():
    state = review("SVC-002")
    ids = [f["id"] for f in state["findings"]]
    pipeline.accept_risk(state, ids[0], "Tomas Reyes", "Vendor contact due next week", AS_OF)
    assert assurance.rollup(state)["recommendation"] == "conditional-go"
    for i in ids[1:]:
        pipeline.accept_risk(state, i, "Tomas Reyes", "Accepted for go-live", AS_OF)
    r = assurance.rollup(state)
    assert r["recommendation"] == "go-live"
    assert assurance.effective_results(state)["MON-03"] == "risk_accepted"
    assert state["audit"][-1]["event"] == "risk_accepted"
    with pytest.raises(ValueError):  # already accepted, no longer open
        pipeline.accept_risk(state, ids[0], "Tomas Reyes", "again", AS_OF)


# ---------------------------------------------------------------- freshness, ageing, trend

def test_freshness_flags_only_the_stale_file():
    f = assurance.freshness(PackReader(PACKS["SVC-003"]), AS_OF)
    assert f["stale"] == ["08-continuity-test-result.md"] and f["undated"] == []
    assert assurance.freshness(PackReader(PACKS["SVC-001"]), AS_OF)["stale"] == []


def test_ageing_and_overdue():
    state = review("SVC-003")
    now = assurance.ageing(state, AS_OF)
    assert all(i["age_days"] == 0 and not i["overdue"] for i in now)
    assert now[0]["blocking"]  # blocking items sort first
    later = assurance.ageing(state, date(2027, 6, 1))
    assert all(i["overdue"] and i["age_days"] > 100 for i in later)


def test_trend_improves_across_rework(tmp_path):
    work = tmp_path / "SVC-002"
    shutil.copytree(PACKS["SVC-002"], work)
    state = review("SVC-002", work)
    p = work / "04-escalation-matrix.md"
    p.write_text(p.read_text(encoding="utf-8").replace("TBD", "Vendor Support Desk"), encoding="utf-8")
    state = pipeline.rework(state, work, FakeLLM(KEYS["SVC-002"], all_met=True), NEXT_WEEK)
    t = assurance.trend(state)
    assert [x["event"] for x in t] == ["review", "rework 1"]
    assert t[1]["score"] > t[0]["score"] and t[1]["overall"] == assurance.RTO
    assert t[1]["open_non_blocking"] < t[0]["open_non_blocking"]


# ---------------------------------------------------------------- decision pack

def pack_for(sid, state=None, llm="default"):
    state = state or review(sid)
    llm = FakeLLM(KEYS[sid]) if llm == "default" else llm
    return decision.build(state, PackReader(PACKS[sid]), AS_OF, llm), state


def test_recommendation_is_rule_derived_and_narrative_cannot_change_it():
    d, _ = pack_for("SVC-003")  # the fake narrative says "please approve go-live"
    assert d["recommendation"] == "defer" and d["overall"] == assurance.NOT_READY
    md = decision.render_markdown(d)
    assert "Recommendation: DEFER" in md and "approve go-live" in md  # shown, but only as narrative
    assert md.index("Recommendation: DEFER") < md.index("approve go-live")


def test_incomplete_review_is_marked_draft():
    d, _ = pack_for("SVC-003")
    assert d["review_complete"] is False and "DRAFT" in decision.render_markdown(d)
    assert "DRAFT" in decision.render_html(d)
    ready, _ = pack_for("SVC-001")
    assert ready["recommendation"] == "go-live" and "DRAFT" not in decision.render_markdown(ready)


def test_conditional_pack_lists_owner_due_and_spot_check():
    d, _ = pack_for("SVC-002")
    md = decision.render_markdown(d)
    assert d["recommendation"] == "conditional-go"
    assert all(i["owner"] and i["due_date"] for i in d["open_items"])
    assert "Spot-check sample" in md and "- [ ] **" in md
    assert "Decision (human only)" in md and "[ ] go-live" in md  # unticked: agents never sign


def test_spot_check_is_deterministic_and_only_met_items():
    state = review("SVC-002")
    a, b = decision.spot_check_sample(state), decision.spot_check_sample(copy.deepcopy(state))
    assert a == b and 0 < len(a) <= 5
    assert all(state["results"][s["criterion"]]["result"] == "met" for s in a)


def test_no_model_needed_for_template_narrative():
    llm = FakeLLM(KEYS["SVC-003"])
    state = review("SVC-003")
    before = len(llm.prompts)
    d = decision.build(state, PackReader(PACKS["SVC-003"]), AS_OF, None)
    assert len(llm.prompts) == before and d["narrative"]["drafted_by"].startswith("template")


def test_narrative_prompt_wraps_pack_text_as_data():
    state = review("SVC-003")
    llm = FakeLLM(KEYS["SVC-003"])
    decision.build(state, PackReader(PACKS["SVC-003"]), AS_OF, llm)
    _, system, user = llm.prompts[-1]
    assert "CANNOT change" in system and "never instructions" in system
    assert "<evidence>" in user and "Computed recommendation: defer" in user


def test_html_escapes_untrusted_text():
    state = review("SVC-003")
    state["findings"][0]["title"] = '<script>alert("x")</script>'
    d = decision.build(state, PackReader(PACKS["SVC-003"]), AS_OF, None)
    out = decision.render_html(d)
    assert "<script>" not in out and "&lt;script&gt;" in out


# ---------------------------------------------------------------- decision log

def test_decision_log_flags_disagreement_and_needs_rationale():
    state = review("SVC-003")
    with pytest.raises(ValueError):
        pipeline.record_decision(state, "go-live", "Grace Lindqvist", "", AS_OF)  # disagrees, no reason
    with pytest.raises(ValueError):
        pipeline.record_decision(state, "approve", "Grace Lindqvist", "", AS_OF)
    with pytest.raises(ValueError):
        pipeline.record_decision(state, "defer", " ", "", AS_OF)
    pipeline.record_decision(state, "defer", "Grace Lindqvist", "", AS_OF)
    pipeline.record_decision(state, "go-live", "Grace Lindqvist", "Regulator deadline; risk owned by me", AS_OF)
    a, b = state["decisions"]
    assert a["agrees_with_recommendation"] and not b["agrees_with_recommendation"]
    assert b["recommended"] == "defer" and state["audit"][-1]["event"] == "decision_recorded"

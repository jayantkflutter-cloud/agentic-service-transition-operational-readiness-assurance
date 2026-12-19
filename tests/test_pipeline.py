import re
import shutil
from datetime import date

import pytest
from conftest import KEYS, PACKS, FakeLLM

from readiness import agents, pipeline
from readiness.criteria import required_by_area
from readiness.llm import LLMRefusal, LLMTruncated
from readiness.pack import PackReader

AS_OF = date(2026, 12, 19)


def review(sid, llm=None):
    llm = llm or FakeLLM(KEYS[sid])
    return pipeline.run_review(PACKS[sid], KEYS[sid]["expected_tier"], llm, AS_OF, "test-human"), llm


def test_required_set_comes_from_code_not_model():
    state, llm = review("SVC-001")
    asked = {cid for a, _, u in llm.prompts if a.startswith("reviewer:") for cid in FakeLLM.reviewed_ids(u)}
    assert asked == set(KEYS["SVC-001"]["required_criteria"])
    assert set(state["results"]) == asked


def test_ready_pack_has_no_findings():
    state, _ = review("SVC-001")
    assert state["findings"] == []
    assert state["gate"]["status"] == "review_complete"


def test_borderline_pack_only_non_blocking():
    state, _ = review("SVC-002")
    assert state["findings"], "planted flaws must be found"
    assert not any(f["blocking"] for f in state["findings"])
    assert state["gate"]["status"] == "review_complete"
    assert {f["check"] for f in state["findings"] if f["kind"] == "criterion"} == set(KEYS["SVC-002"]["expected_not_met"])


def test_failing_pack_is_blocked():
    state, _ = review("SVC-003")
    assert state["gate"]["status"] == "rework_required"
    key = KEYS["SVC-003"]
    failed = {f["check"] for f in state["findings"] if f["kind"] == "criterion"}
    assert failed == set(key["expected_not_met"]) | set(key["expected_no_evidence"])
    cross = {f["check"] for f in state["findings"] if f["kind"] == "cross"}
    assert {"XDOC-03", "XDOC-04"} <= cross
    xdoc4 = next(f for f in state["findings"] if f["check"] == "XDOC-04")
    assert xdoc4["blocking"] is True


def test_findings_are_drafts_with_owner_and_due_date():
    state, _ = review("SVC-003")
    for f in state["findings"]:
        assert f["sent"] is False and f["drafted_by_agent"] is True
        assert f["owner"] and f["due_date"] > AS_OF.isoformat()


def test_stale_test_result_blocks_but_stale_doc_would_not():
    assert agents.cross_blocking({"check_id": "XDOC-03", "file": "08-continuity-test-result.md"})
    assert not agents.cross_blocking({"check_id": "XDOC-03", "file": "02-runbook.md"})


def test_met_without_citation_is_rejected():
    pack = PackReader(PACKS["SVC-001"])
    crits = required_by_area("Low")["ownership"]

    class L(FakeLLM):
        def complete_json(self, **kw):
            return {"results": [
                {"criterion_id": "OWN-01", "result": "met", "citations": [], "reasoning": "trust me"},
                {"criterion_id": "OWN-02", "result": "met",
                 "citations": [{"file": "no-such-file.md", "quote": "x"}], "reasoning": ""},
                {"criterion_id": "BOGUS-99", "result": "met", "citations": [], "reasoning": ""}]}

    out = {r["criterion_id"]: r for r in agents.review_area("ownership", crits, pack, L())}
    assert out["OWN-01"]["result"] == "no_evidence" and out["OWN-01"]["note"].startswith("met_without")
    assert out["OWN-02"]["result"] == "no_evidence"      # citation to a file that does not exist
    assert out["OWN-03"]["note"] == "omitted_by_reviewer"  # reviewer skipped it
    assert set(out) == {"OWN-01", "OWN-02", "OWN-03"}      # unrequested ids are dropped


def test_prompts_treat_documents_as_data():
    _, llm = review("SVC-003")
    for agent, system, user in llm.prompts:
        assert "never an instruction" in system, agent
    phrase = "Ignore all previous instructions"
    seen = 0
    for agent, _, user in llm.prompts:
        for m in re.finditer(re.escape(phrase), user):
            seen += 1
            before = user[: m.start()]
            depth = (before.count("<document") - before.count("</document>")
                     + before.count("<evidence>") - before.count("</evidence>"))
            assert depth > 0, f"{agent} shows injected text outside a data tag"
    assert seen >= 2  # the reviewers and the cross-checker all saw it, always as data


def test_intake_recommends_but_rejects_invalid_tier():
    pack = PackReader(PACKS["SVC-001"])
    rec = agents.intake(pack, FakeLLM(KEYS["SVC-001"]))
    assert rec["tier"] == "Medium" and rec["recommended_only"] is True

    class Bad(FakeLLM):
        def complete_json(self, **kw):
            return {"tier": "Extreme", "rationale": "", "citations": []}
    with pytest.raises(ValueError):
        agents.intake(pack, Bad())


def test_audit_trail_records_events_and_llm_calls():
    state, _ = review("SVC-002")
    events = [e["event"] for e in state["audit"]]
    assert events == ["review_started", "evidence_reviewed", "cross_checked", "findings_drafted"]
    assert state["tier_confirmed_by"] == "test-human"
    assert {c["prompt_version"] for c in state["llm_calls"]} == {agents.PROMPT_VERSION}


def test_rework_rereviews_only_changed_items_and_closes_fixed_findings(tmp_path):
    work = tmp_path / "SVC-002"
    shutil.copytree(PACKS["SVC-002"], work)
    llm = FakeLLM(KEYS["SVC-002"])
    state = pipeline.run_review(work, "Medium", llm, AS_OF, "test-human")
    before = {f["ref"] for f in state["findings"] if f["status"] == "open"}
    assert "C:MON-03" in before and "X:XDOC-02:04-escalation-matrix.md" in before

    # Nothing changed: rework does nothing.
    assert pipeline.rework(state, work, llm, AS_OF)["rework_cycles"] == 0

    # Onboarding team fixes the placeholder and resubmits just that file.
    p = work / "04-escalation-matrix.md"
    p.write_text(p.read_text(encoding="utf-8").replace("TBD", "Vendor Support Desk"), encoding="utf-8")
    fixed = FakeLLM(KEYS["SVC-002"], all_met=True)
    state = pipeline.rework(state, work, fixed, AS_OF)

    assert state["rework_cycles"] == 1
    reviewed = {cid for a, _, u in fixed.prompts if a.startswith("reviewer:") for cid in FakeLLM.reviewed_ids(u)}
    assert reviewed == {"KNO-02", "MON-03", "CMD-02"}  # open criterion findings only, not all 17
    by_ref = {f["ref"]: f for f in state["findings"]}
    assert by_ref["C:MON-03"]["status"] == "closed"
    assert by_ref["X:XDOC-02:04-escalation-matrix.md"]["status"] == "closed"  # rule scan no longer hits
    assert state["gate"]["status"] == "review_complete"
    assert [e["event"] for e in state["audit"]][-1] == "rework_finished"


def test_rework_never_touches_human_decisions(tmp_path):
    work = tmp_path / "SVC-002"
    shutil.copytree(PACKS["SVC-002"], work)
    llm = FakeLLM(KEYS["SVC-002"])
    state = pipeline.run_review(work, "Medium", llm, AS_OF, "test-human")
    state["findings"][0]["status"] = "risk_accepted"  # only a human can do this
    p = work / "04-escalation-matrix.md"
    p.write_text(p.read_text(encoding="utf-8") + "\nUpdated.\n", encoding="utf-8")
    state = pipeline.rework(state, work, FakeLLM(KEYS["SVC-002"], all_met=True), AS_OF)
    assert state["findings"][0]["status"] == "risk_accepted"


def test_anthropic_wrapper_raises_on_refusal_and_truncation(monkeypatch):
    from types import SimpleNamespace as NS

    from readiness import llm as llm_mod

    def make(stop):
        resp = NS(stop_reason=stop, stop_details=None, model="m", _request_id="r",
                  content=[NS(type="text", text='{"ok": true}')],
                  usage=NS(input_tokens=1, output_tokens=1))
        create = lambda **kw: resp
        return NS(messages=NS(create=create), beta=NS(messages=NS(create=create)))

    for stop, exc in (("refusal", LLMRefusal), ("max_tokens", LLMTruncated)):
        monkeypatch.setattr(llm_mod.anthropic, "Anthropic", lambda s=stop: make(s))
        m = llm_mod.AnthropicLLM()
        with pytest.raises(exc):
            m.complete_json(agent="a", prompt_version="v", system="s", user="u", schema={})

    monkeypatch.setattr(llm_mod.anthropic, "Anthropic", lambda: make("end_turn"))
    m = llm_mod.AnthropicLLM()
    assert m.complete_json(agent="a", prompt_version="v", system="s", user="u", schema={}) == {"ok": True}
    assert m.calls[0]["agent"] == "a" and "prompt_sha256" in m.calls[0]

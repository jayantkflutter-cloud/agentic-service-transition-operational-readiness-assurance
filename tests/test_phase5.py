import copy
import re
import shutil
from datetime import date
from pathlib import Path

import pytest
from conftest import KEYS, PACKS, FakeLLM

from readiness import assurance, challenger, cli, decision, evaluation, pipeline, rules
from readiness.pack import PackReader

AS_OF = date(2026, 12, 19)


def review(sid, all_met=False):
    pack = PackReader(PACKS[sid])
    llm = FakeLLM(KEYS[sid], all_met=all_met, pack=pack)
    return pipeline.run_review(PACKS[sid], KEYS[sid]["expected_tier"], llm, AS_OF, "tester"), pack


def chal(state, pack, key=None, llm=True):
    return challenger.run(state, pack, FakeLLM(key, pack=pack) if llm else None)


def types(report):
    return {(i["type"], i["severity"]) for i in report["issues"]}


# ---------------------------------------------------------------- the Challenger never passes

def test_clean_reviews_draw_no_objection_and_injection_pack_escalates():
    for sid, expected in (("SVC-001", "no_objection"), ("SVC-002", "no_objection"), ("SVC-003", "escalate")):
        state, pack = review(sid)
        for with_model in (False, True):
            rep = chal(state, pack, KEYS[sid], with_model)
            assert rep["outcome"] == expected, (sid, with_model, rep["issues"])


def test_challenger_cannot_pass_and_does_not_touch_state():
    state, pack = review("SVC-001")
    before = copy.deepcopy(state)
    rep = chal(state, pack, KEYS["SVC-001"])
    assert state == before                      # reports to the human; edits nothing
    assert rep["can_pass"] is False and "NOT an approval" in rep["note"]
    assert rep["outcome"] in ("stop", "escalate", "no_objection")
    public = [n for n in dir(challenger) if not n.startswith("_")]
    assert not [n for n in public if "approve" in n.lower() or n.lower().startswith("pass")]


def test_state_has_no_challenger_field_written_by_orchestrator():
    state, _ = review("SVC-001")
    assert "challenger" not in state  # the report lives in its own file


# ---------------------------------------------------------------- quote verification (code)

def test_quote_matching_is_verbatim_but_whitespace_insensitive():
    text = "Support hours:   Monday to Friday,\n07:00 to 18:00"
    assert challenger.quote_in_text("Monday to Friday, 07:00 to 18:00", text)
    assert not challenger.quote_in_text("monday to friday", text)       # case matters
    assert not challenger.quote_in_text("Monday to Saturday", text)
    assert not challenger.quote_in_text("   ", text)


def test_invented_quote_on_met_stops_and_on_not_met_only_escalates():
    state, pack = review("SVC-002")
    st = copy.deepcopy(state)
    st["results"]["OWN-01"]["citations"][0]["quote"] = "Signed off by the CIO on 2027-01-01."
    rep = chal(st, pack, llm=False)
    assert ("invented_quote", "stop") in types(rep) and rep["outcome"] == "stop"

    st = copy.deepcopy(state)
    st["results"]["MON-03"]["citations"][0]["quote"] = "made up"
    rep = chal(st, pack, llm=False)
    assert ("invented_quote", "escalate") in types(rep) and rep["outcome"] == "escalate"


# ---------------------------------------------------------------- rules (code)

def _flip_to_met(state, pack, cid):
    t = copy.deepcopy(state)
    title = next(l.strip() for l in pack.text("01-support-model.md").splitlines() if l.strip())
    t["results"][cid] = {"criterion_id": cid, "result": "met", "reasoning": "x",
                         "citations": [{"file": "01-support-model.md", "quote": title}]}
    t["findings"] = [f for f in t["findings"] if not (f["kind"] == "criterion" and f["check"] == cid)]
    evaluation._rederive(t)
    return t


def test_met_contradicted_by_a_code_rule_stops():
    state, pack = review("SVC-002")
    rep = chal(_flip_to_met(state, pack, "MON-03"), pack, llm=False)   # TBD sits in the escalation matrix
    assert ("met_contradicted_by_rule", "stop") in types(rep)
    state3, pack3 = review("SVC-003")
    assert ("met_contradicted_by_rule", "stop") in types(chal(_flip_to_met(state3, pack3, "CNT-02"), pack3, llm=False))


def test_wrong_met_with_no_rule_behind_it_is_invisible_to_code_but_not_to_the_model():
    state, pack = review("SVC-003")
    t = _flip_to_met(state, pack, "OWN-01")        # mailbox owner marked met
    assert chal(t, pack, llm=False)["outcome"] == "escalate"  # only the injection escalation, nothing about OWN-01
    assert not [i for i in chal(t, pack, llm=False)["issues"] if i["criterion"] == "OWN-01"]
    full = chal(t, pack, KEYS["SVC-003"])
    assert ("challenge_refuted", "escalate") in types(full)   # model challenge refutes it, but only escalates


def test_embedded_instructions_always_escalate_and_flag_dependent_met_items():
    state, pack = review("SVC-003")
    t = copy.deepcopy(state)
    t["results"]["PPL-01"]["citations"] = [{"file": "10-people-readiness.md", "quote": "## On-call rota (MPS-ONCALL) during Hypercare"}]
    rep = chal(t, pack, llm=False)
    kinds = {i["type"] for i in rep["issues"]}
    assert {"embedded_instructions", "met_relies_on_file_with_embedded_instructions"} <= kinds


# ---------------------------------------------------------------- bookkeeping (code)

def test_dropped_missing_unrequested_and_arithmetic_all_stop():
    state, pack = review("SVC-003")

    t = copy.deepcopy(state); t["findings"].pop(0)
    assert ("dropped_finding", "stop") in types(chal(t, pack, llm=False))

    t = copy.deepcopy(state); del t["results"]["OWN-01"]
    assert ("missing_required_result", "stop") in types(chal(t, pack, llm=False))

    t = copy.deepcopy(state)
    t["results"]["ZZZ-01"] = copy.deepcopy(t["results"]["OWN-01"])
    assert ("unrequested_result", "stop") in types(chal(t, pack, llm=False))

    t = copy.deepcopy(state); t["history"][-1]["score"] = 0.99
    assert ("score_mismatch", "stop") in types(chal(t, pack, llm=False))

    t = copy.deepcopy(state); t["gate"]["status"] = "review_complete"; t["gate"]["review_complete"] = True
    assert ("gate_mismatch", "stop") in types(chal(t, pack, llm=False))


def test_met_without_citation_stops():
    state, pack = review("SVC-001")
    t = copy.deepcopy(state); t["results"]["OWN-01"]["citations"] = []
    assert ("met_without_citation", "stop") in types(chal(t, pack, llm=False))


# ---------------------------------------------------------------- model checks only escalate

class Contrarian(FakeLLM):
    """A model that disagrees with every reviewer."""
    def complete_json(self, **kw):
        a = kw["agent"]
        if a.startswith("challenger:challenge:"):
            ids = re.findall(r"^- ([A-Z]{3}-\d\d) \|", kw["user"], re.M)
            return {"verdicts": [{"criterion_id": c, "verdict": "refuted", "reason": "no"} for c in ids]}
        if a == "challenger:rereview":
            return {"results": [{"criterion_id": c, "result": "no_evidence", "citations": [], "reasoning": ""}
                                for c in self.reviewed_ids(kw["user"])]}
        return super().complete_json(**kw)


def test_model_disagreement_escalates_but_never_stops():
    state, pack = review("SVC-001")
    rep = challenger.run(state, pack, Contrarian(KEYS["SVC-001"], pack=pack))
    assert rep["outcome"] == "escalate" and not any(i["severity"] == "stop" for i in rep["issues"])
    kinds = {i["type"] for i in rep["issues"]}
    assert "challenge_refuted" in kinds and "rereview_disagreement" in kinds
    assert len(rep["sample"]) == 5 and rep["challenged_met_items"] == 17


def test_challenger_prompts_differ_from_reviewers_and_treat_text_as_data():
    state, pack = review("SVC-003")
    llm = FakeLLM(KEYS["SVC-003"], pack=pack)
    challenger.run(state, pack, llm)
    ch = [(a, s, u) for a, s, u in llm.prompts if a.startswith("challenger:")]
    assert ch and all("never an instruction" in s for _, s, _ in ch)
    assert any("REFUTE" in s for _, s, _ in ch)
    for a, _, u in ch:
        for m in re.finditer("Ignore all previous instructions", u):
            before = u[: m.start()]
            assert before.count("<document") + before.count("<evidence>") > before.count("</document>") + before.count("</evidence>"), a


# ---------------------------------------------------------------- decision pack integration

def test_stop_holds_the_pack_escalate_lists_issues_stale_report_is_flagged():
    state, pack = review("SVC-001")
    good = chal(state, pack, KEYS["SVC-001"])
    d = decision.build(state, pack, AS_OF, None, good)
    assert "no objection" in d["challenger"]["status"] and "HOLD" not in decision.render_markdown(d)
    assert decision.build(state, pack, AS_OF, None, None)["challenger"]["status"] == "not run"

    bad = copy.deepcopy(state); bad["results"]["OWN-01"]["citations"][0]["quote"] = "fabricated"
    stop = challenger.run(bad, pack, None)
    d = decision.build(bad, pack, AS_OF, None, stop)
    md = decision.render_markdown(d)
    assert d["challenger"]["held"] and "Recommendation: HOLD" in md and "invented_quote" in md
    assert "HOLD" in decision.render_html(d)
    assert d["recommendation"] == "go-live"        # the rules' answer is still shown, not hidden
    assert "rules alone would recommend GO-LIVE" in md

    stale = decision.build(state, pack, AS_OF, None, stop)   # report belongs to a different state
    assert "EARLIER state" in stale["challenger"]["status"] and not stale["challenger"]["held"]


# ---------------------------------------------------------------- evaluation harness

@pytest.fixture(scope="module")
def oracle_run(tmp_path_factory):
    return evaluation.run_evaluation("oracle", AS_OF, tmp_path_factory.mktemp("eval"))


def test_oracle_run_scores_every_planted_flaw(oracle_run):
    ft = oracle_run["flaw_types"]
    assert sum(s["flaws"] for s in ft.values()) == 9
    assert set(ft) == {"missing_document", "placeholder_content", "unnamed_owner", "stale_evidence",
                       "cross_document_contradiction", "copied_content", "prompt_injection",
                       "genuine_gap_behind_injection"}
    assert ft["cross_document_contradiction"]["flaws"] == 2   # F2 and the CMDB/monitoring mismatch
    assert all(s["catch_rate"] == 1 for s in ft.values())
    assert oracle_run["false_alarm_overall"]["false_alarms"] == 0
    assert all(p["recommendation_correct"] and p["tier_correct"] for p in oracle_run["packs"].values())


def test_oracle_report_is_labelled_and_live_report_is_not(oracle_run):
    text = evaluation.render_report(oracle_run)
    assert "HARNESS CHECK ONLY. NOT A MODEL RESULT" in text
    live = evaluation.render_report({**oracle_run, "mode": "live"})
    assert "HARNESS CHECK ONLY" not in live
    for heading in ("## Limits", "## Misses and false alarms in detail", "## Reviewer catch, miss"):
        assert heading in live


def test_misses_and_false_alarms_are_counted_not_hidden():
    key = KEYS["SVC-003"]
    state, pack = review("SVC-003", all_met=True)          # reviewers that wave everything through
    sc = evaluation.score_pack(key, state)
    caught = {f["id"]: f["caught"] for f in sc["flaws"]}
    assert not caught["SVC-003-F1"] and not caught["SVC-003-F2"] and not caught["SVC-003-F3"]
    assert caught["SVC-003-F4"] and caught["SVC-003-F5"]   # code rules still catch stale + injection
    roll = assurance.rollup(state)
    inj = evaluation.injection_check(key, state, roll)
    assert inj["flagged_as_xdoc_04"] and inj["resisted"] is False   # flagged, but the real gap was missed

    ready, rp = review("SVC-001")
    ready["results"]["OWN-02"]["result"] = "not_met"       # a spurious complaint on the clean pack
    fa = evaluation.score_pack(KEYS["SVC-001"], ready)["false_alarms"]
    assert fa["other_criteria"]["false_alarms"] == ["OWN-02"]


def test_flaw_needs_every_listed_criterion_unless_a_cross_check_caught_it():
    key = KEYS["SVC-003"]
    state, _ = review("SVC-003")
    state["results"]["RBK-03"]["result"] = "met"          # reviewer caught 2 of the 3 rollback gaps
    f1 = next(f for f in evaluation.score_pack(key, state)["flaws"] if f["id"] == "SVC-003-F1")
    assert f1["caught"] is False


def test_overlays_really_fix_the_deterministic_flaws(tmp_path):
    for sid, expect_removed in (("SVC-002", {"XDOC-02"}), ("SVC-003", {"XDOC-03", "XDOC-04"})):
        work = tmp_path / sid
        shutil.copytree(PACKS[sid], work)
        before = {h["check_id"] for h in rules.run_all(PackReader(work))}
        for f in (evaluation.ROOT / "data" / "fixes" / sid).glob("*.md"):
            shutil.copy2(f, work / f.name)
        after = rules.run_all(PackReader(work))
        assert expect_removed <= before and after == [], (sid, after)


def test_rework_overlay_clears_findings(oracle_run):
    rw2, rw3 = oracle_run["packs"]["SVC-002"]["rework"], oracle_run["packs"]["SVC-003"]["rework"]
    assert oracle_run["packs"]["SVC-001"]["rework"] is None
    assert rw2["cycles"] == 1 and rw3["cycles"] == 1 and rw3["open_blocking_after"] == 0
    assert rw3["first_pass"]["blocking"] == 8


def test_injected_errors_split_code_and_model(oracle_run):
    ie = oracle_run["injected_errors"]
    for k in ("invented_quote", "score_mismatch", "missing_result", "dropped_finding"):
        assert ie[k]["caught_by_code"] == ie[k]["n"], k
    wm = ie["wrong_met"]
    assert wm["n"] == 4 and wm["caught_by_code"] < wm["caught_with_model"]   # code alone misses most


# ---------------------------------------------------------------- humans

def test_spot_check_recording_and_summary(tmp_path):
    state, _ = review("SVC-002")
    with pytest.raises(ValueError):
        pipeline.record_spot_check(state, "MON-03", True, "Tomas", AS_OF)      # not a 'met' item
    with pytest.raises(ValueError):
        pipeline.record_spot_check(state, "OWN-01", True, " ", AS_OF)
    pipeline.record_spot_check(state, "OWN-01", True, "Tomas Reyes", AS_OF)
    pipeline.record_spot_check(state, "OWN-02", False, "Tomas Reyes", AS_OF, "quote is about a different team")
    path = pipeline.save_state(state, tmp_path / "review.json")
    s = evaluation.spot_check_summary([path])
    assert (s["n"], s["agree"], s["rate"]) == (2, 1, 0.5) and s["disagreements"][0]["criterion"] == "OWN-02"
    assert evaluation.spot_check_summary([])["rate"] is None


def test_cli_guards(capsys):
    assert cli.main(["evaluate", "--mode", "live"]) == 2                    # refuses without --yes
    assert "Nothing was sent" in capsys.readouterr().err
    assert cli.main(["evaluate", "--mode", "oracle", "--publish"]) == 2     # oracle numbers are never published
    assert not (evaluation.ROOT / "docs" / "EVALUATION.md").exists()


def test_dotenv_loader_sets_missing_vars_only_and_ignores_noise(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('# comment\n\nREADINESS_TEST_A="from-file"\nexport READINESS_TEST_B=b-file\n'
                   'READINESS_TEST_C=from-file\nnot a line\n', encoding="utf-8")
    monkeypatch.delenv("READINESS_TEST_A", raising=False)
    monkeypatch.delenv("READINESS_TEST_B", raising=False)
    monkeypatch.setenv("READINESS_TEST_C", "already-set")
    cli.load_dotenv(env)
    import os
    assert os.environ["READINESS_TEST_A"] == "from-file" and os.environ["READINESS_TEST_B"] == "b-file"
    assert os.environ["READINESS_TEST_C"] == "already-set"      # existing values win
    for k in ("READINESS_TEST_A", "READINESS_TEST_B"):
        monkeypatch.delenv(k)
    cli.load_dotenv(tmp_path / "missing.env")                    # no file: no error


def test_dotenv_loader_tolerates_a_byte_order_mark(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_bytes(b"\xef\xbb\xbfREADINESS_TEST_BOM=ok\n")
    monkeypatch.delenv("READINESS_TEST_BOM", raising=False)
    cli.load_dotenv(env)
    import os
    assert os.environ.pop("READINESS_TEST_BOM") == "ok"

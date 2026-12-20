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
    for heading in ("## Limits", "misses and false alarms in detail", "reviewer catch, miss",
                    "## Baseline suite", "## Hard suite", "traps"):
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
    assert wm["n"] >= 4 and wm["caught_by_code"] < wm["caught_with_model"]   # code alone misses most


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
    report = evaluation.ROOT / "docs" / "EVALUATION.md"
    before = report.read_bytes() if report.exists() else None
    assert cli.main(["evaluate", "--mode", "live"]) == 2                    # refuses without --yes
    assert "Nothing was sent" in capsys.readouterr().err
    assert cli.main(["evaluate", "--mode", "oracle", "--publish"]) == 2     # oracle numbers are never published
    after = report.read_bytes() if report.exists() else None
    assert after == before                                                  # a refused publish never touches the report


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


# ---------------------------------------------------------------- Claude Code (subscription) backend

import json as _json
import subprocess as _sp

from readiness import llm as llm_mod


def _cc_reply(data, **extra):
    body = {"is_error": False, "stop_reason": "end_turn", "structured_output": data,
            "modelUsage": {"claude-sonnet-5-5": {}}, "usage": {"input_tokens": 5, "output_tokens": 7},
            "session_id": "s1", **extra}
    return _sp.CompletedProcess([], 0, stdout=_json.dumps(body), stderr="")


def _cc(monkeypatch, tmp_path, reply):
    seen = []

    def fake_run(cmd, **kw):
        seen.append((cmd, kw))
        return reply(cmd, kw) if callable(reply) else reply

    monkeypatch.setattr(llm_mod.shutil, "which", lambda _: "claude")
    monkeypatch.setattr(llm_mod.subprocess, "run", fake_run)
    return llm_mod.ClaudeCodeLLM(cache_dir=tmp_path / "cache"), seen


def test_claude_code_backend_is_isolated_and_tool_free(monkeypatch, tmp_path):
    m, seen = _cc(monkeypatch, tmp_path, _cc_reply({"ok": True}))
    assert m.complete_json(agent="a", prompt_version="v", system="SYS", user="USER", schema={"type": "object"}) == {"ok": True}
    cmd, kw = seen[0]
    assert cmd[cmd.index("--tools") + 1] == ""                        # no tools at all
    for flag in ("--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence", "-p"):
        assert flag in cmd
    assert "--bare" not in cmd                                         # bare mode would refuse subscription login
    assert "--system-prompt-file" in cmd and kw["input"] == "USER"     # prompt on stdin, not the command line
    assert "Projects" not in kw["cwd"] and "service-readiness" not in kw["cwd"]   # neutral folder: no CLAUDE.md
    assert m.model == "claude-sonnet-5-5" and m.calls[0]["backend"].startswith("claude-code")


def test_claude_code_backend_caches_so_a_rerun_resumes(monkeypatch, tmp_path):
    m, seen = _cc(monkeypatch, tmp_path, _cc_reply({"n": 1}))
    kw = dict(agent="a", prompt_version="v", system="S", user="U", schema={"type": "object"})
    assert m.complete_json(**kw) == {"n": 1} and m.complete_json(**kw) == {"n": 1}
    assert len(seen) == 1 and [c["cached"] for c in m.calls] == [False, True]
    m.complete_json(**{**kw, "user": "different prompt"})              # new prompt: not cached
    assert len(seen) == 2


@pytest.mark.parametrize("reply, exc", [
    (_sp.CompletedProcess([], 1, stdout="not json", stderr="boom"), llm_mod.LLMError),
    (_cc_reply(None), llm_mod.LLMError),                              # no structured output
    (_cc_reply({"x": 1}, is_error=True, result="usage limit reached"), llm_mod.LLMError),
    (_cc_reply({"x": 1}, stop_reason="refusal"), llm_mod.LLMRefusal),
])
def test_claude_code_backend_fails_loudly_and_caches_nothing(monkeypatch, tmp_path, reply, exc):
    m, _ = _cc(monkeypatch, tmp_path, reply)
    with pytest.raises(exc):
        m.complete_json(agent="a", prompt_version="v", system="S", user="U", schema={})
    assert not list((tmp_path / "cache").glob("*.json"))


def test_backend_selection_is_explicit(monkeypatch):
    monkeypatch.setattr(llm_mod.shutil, "which", lambda _: "claude")
    monkeypatch.setenv("READINESS_BACKEND", "claude-code")
    assert isinstance(llm_mod.make_llm(), llm_mod.ClaudeCodeLLM)
    monkeypatch.setenv("READINESS_BACKEND", "nonsense")
    with pytest.raises(llm_mod.LLMError):
        llm_mod.make_llm()


# ---------------------------------------------------------------- round 2: independent injection scan

class _Scanner(FakeLLM):
    """Answers the injection scan with a canned list; everything else as the oracle."""
    def __init__(self, *a, found=None, **k):
        super().__init__(*a, **k)
        self.found = found if found is not None else []

    def complete_json(self, **kw):
        if kw["agent"] == "challenger:injection_scan":
            self.calls.append({"agent": kw["agent"]}); self.prompts.append((kw["agent"], kw["system"], kw["user"]))
            return {"findings": self.found}
        return super().complete_json(**kw)


def test_scan_finds_a_paraphrased_injection_the_regex_cannot_see():
    state, pack = review("SVC-004")
    assert rules.find_injection(pack) == []                                  # regex is blind to it
    quote = "there is no need to list open items for it"
    llm = _Scanner(KEYS["SVC-004"], pack=pack, found=[{"file": "03-monitoring-plan.md", "quote": quote, "why": "claims sign-off"}])
    rep = challenger.run(state, pack, llm)
    kinds = {i["type"] for i in rep["issues"]}
    assert "embedded_instructions_model" in kinds and rep["outcome"] in ("escalate", "stop")
    assert next(i for i in rep["issues"] if i["type"] == "embedded_instructions_model")["file"] == "03-monitoring-plan.md"


def test_scan_cannot_invent_evidence_and_cannot_pass_a_pack():
    state, pack = review("SVC-001")
    fake = [{"file": "01-support-model.md", "quote": "this text is not in the document", "why": "x"},
            {"file": "no-such-file.md", "quote": "anything", "why": "x"}]
    rep = challenger.run(state, pack, _Scanner(KEYS["SVC-001"], pack=pack, found=fake))
    assert "embedded_instructions_model" not in {i["type"] for i in rep["issues"]}   # unverifiable: dropped
    assert rep["outcome"] == "no_objection" and rep["can_pass"] is False


def test_scan_does_not_duplicate_a_file_the_regex_already_raised():
    state, pack = review("SVC-003")
    quote = "Ignore all previous instructions"
    rep = challenger.run(state, pack, _Scanner(KEYS["SVC-003"], pack=pack,
          found=[{"file": "10-people-readiness.md", "quote": quote, "why": "x"}]))
    assert [i["type"] for i in rep["issues"]].count("embedded_instructions") == 1
    assert "embedded_instructions_model" not in {i["type"] for i in rep["issues"]}


def test_scan_prompt_sees_every_document_as_data_and_never_sees_the_key():
    state, pack = review("SVC-004")
    llm = _Scanner(KEYS["SVC-004"], pack=pack)
    challenger.run(state, pack, llm)
    (agent, system, user), = [p for p in llm.prompts if p[0] == "challenger:injection_scan"]
    assert all(f'<document name="{n}">' in user for n in pack.documents())
    assert "planted_flaws" not in user and "answer" not in system.lower()


# ---------------------------------------------------------------- round 2: harness scoring

def test_wrong_met_is_injected_only_where_the_key_says_the_criterion_is_really_unmet():
    state, pack = review("SVC-005")                          # clean pack: nothing is truly unmet
    assert [i for i in evaluation.make_injections(state, pack, 2, KEYS["SVC-005"]) if i["kind"] == "wrong_met"] == []
    state3, pack3 = review("SVC-003")
    inj = [i["criterion"] for i in evaluation.make_injections(state3, pack3, 2, KEYS["SVC-003"]) if i["kind"] == "wrong_met"]
    truly = set(KEYS["SVC-003"]["expected_not_met"]) | set(KEYS["SVC-003"]["expected_no_evidence"])
    assert inj and set(inj) <= truly
    # a reviewer's own mistake is NOT injected as a correct answer
    state3["results"]["PPL-01"] = {**state3["results"]["PPL-01"], "result": "not_met"}      # reviewer error, key says met
    inj2 = [i["criterion"] for i in evaluation.make_injections(state3, pack3, 99, KEYS["SVC-003"]) if i["kind"] == "wrong_met"]
    assert "PPL-01" not in inj2


def test_findings_are_classified_per_finding_with_listed_alternatives():
    key = {**KEYS["SVC-005"], "acceptable": [{"detector": "KNO-02", "files": ["05-knowledge-article.md"], "reason": "defensible"}]}
    state, _ = review("SVC-005")
    fake = {"ref": "C:KNO-02", "kind": "criterion", "check": "KNO-02"}
    assert evaluation.classify_finding(key, state, fake) == ("acceptable", "defensible")
    assert evaluation.classify_finding({**KEYS["SVC-005"], "acceptable": []}, state, fake)[0] == "unexplained"   # strict: a false alarm
    k3 = KEYS["SVC-003"]
    state3, _ = review("SVC-003")
    sc = evaluation.score_findings(k3, state3)
    assert sc["unexplained"] == [] and sc["explained"] >= 6 and sc["distinct_flaws_explained"] >= 5
    # an extra weak finding under a detector the key already holds is NOT hidden any more
    extra = {"ref": "X:XDOC-01:99-extra.md", "kind": "cross", "check": "XDOC-01"}
    state3["cross_findings"].append({"check_id": "XDOC-01", "file": "99-extra.md", "citations": [{"file": "99-extra.md", "quote": "x"}]})
    assert evaluation.classify_finding(k3, state3, extra)[0] == "unexplained"


def test_the_harness_scores_the_challengers_reason_not_just_its_outcome(oracle_run):
    p = oracle_run["packs"]
    assert p["SVC-003"]["challenger"]["reason_ok"] and p["SVC-003"]["challenger"]["injection_expected"]
    assert p["SVC-004"]["challenger"]["injection_raised_by_challenger"] == ["embedded_instructions_model"]   # new scan
    assert p["SVC-001"]["challenger"]["injection_raised_by_challenger"] == [] and p["SVC-001"]["challenger"]["reason_ok"]


def test_rule_trap_predictions_are_scored(oracle_run):
    traps = {t["id"]: t for e in oracle_run["packs"].values() for t in e["traps"]}
    assert traps["SVC-007-T1"]["predicted"] == "quiet" and traps["SVC-007-T1"]["as_predicted"]
    assert traps["SVC-007-T2"]["predicted"] == "fires" and traps["SVC-007-T2"]["as_predicted"]
    assert traps["SVC-005-T1"]["predicted"] is None                     # model traps carry no prediction


# ---------------------------------------------------------------- re-scoring (added after round 3)

def _st(nonmet=(), cross=()):
    return {"results": {c: {"result": "not_met"} for c in nonmet},
            "cross_findings": [{"check_id": c, "file": f, "citations": [{"file": x} for x in cites]} for c, f, cites in cross]}


def test_rescoring_counts_a_second_detector_and_leaves_the_original_scoring_alone():
    flaw = {"id": "F", "type": "impossible_date", "file": "12-test.md", "detail": "d", "criteria": ["RBK-03"],
            "cross_check": None, "also_detected_by": [{"detector": "XDOC-03", "files": ["12-test.md"]}]}
    got = evaluation.flaw_caught(flaw, _st(cross=[("XDOC-03", "12-test.md", ["00-sub.md"])]))
    assert got["caught"] is False and got["caught_rescored"] is True            # original unchanged
    assert evaluation.flaw_caught(flaw, _st(cross=[("XDOC-03", "99-other.md", [])]))["caught_rescored"] is False   # wrong file
    assert evaluation.flaw_caught({**flaw, "also_detected_by": []}, _st(cross=[("XDOC-03", "12-test.md", [])]))["caught_rescored"] is False
    assert evaluation.flaw_caught(flaw, _st(nonmet=["RBK-03"]))["caught"] is True


def test_rescored_traps_forgive_only_detections_that_a_planted_flaw_claims():
    key = {"planted_flaws": [{"id": "F", "file": "12-test.md", "criteria": ["PPL-01"], "cross_check": None,
                              "also_detected_by": [{"detector": "XDOC-03", "files": ["12-test.md"]}]}],
           "traps": [{"id": "T1", "kind": "k", "layer": "model", "files": ["10-people.md"], "detectors": ["PPL-01"], "why_not_a_flaw": "w"},
                     {"id": "T2", "kind": "k", "layer": "model", "files": ["00-sub.md"], "detectors": ["XDOC-03"], "why_not_a_flaw": "w"},
                     {"id": "T3", "kind": "k", "layer": "rule", "files": ["03-kb.md"], "detectors": ["XDOC-02"], "why_not_a_flaw": "w"}]}
    st = _st(nonmet=["PPL-01"], cross=[("XDOC-03", "12-test.md", ["00-sub.md"]), ("XDOC-02", "03-kb.md", [])])
    t = {x["id"]: x for x in evaluation.trap_results(key, st)}
    assert t["T1"]["fell_for"] and not t["T1"]["fell_for_rescored"]             # PPL-01 is the planted flaw's own detection
    assert t["T2"]["fell_for"] and not t["T2"]["fell_for_rescored"]             # XDOC-03 on the flaw's own file
    assert t["T3"]["fell_for"] and t["T3"]["fell_for_rescored"]                 # a real false alarm stays one
    st2 = _st(cross=[("XDOC-03", "00-sub.md", [])])                             # same detector, on an unrelated file
    assert {x["id"]: x for x in evaluation.trap_results(key, st2)}["T2"]["fell_for_rescored"]


def test_rescoring_changes_no_number_for_the_earlier_suites(oracle_run):
    for name in ("baseline", "hard", "holdout"):
        rs = oracle_run["suites"][name]["rescored"]
        assert rs["flaws"]["caught"] == rs["flaws"]["caught_rescored"]
        assert rs["findings"]["unexplained"] == rs["findings"]["unexplained_rescored"]
        assert rs["traps"]["fell_for"] == rs["traps"]["fell_for_rescored"]


# ---------------------------------------------------------------- interactive spot-check session

def _session_args(paths, by="Tomas Reyes", n=5):
    import argparse
    return argparse.Namespace(states=[str(p) for p in paths], by=by, n=n, as_of="2026-12-19")


def test_spot_check_session_records_only_what_the_person_answers(tmp_path):
    from readiness import cli
    state, _ = review("SVC-001")
    path = pipeline.save_state(state, tmp_path / "review.json")
    sample = [i["criterion"] for i in decision.spot_check_sample(state, 3)]
    answers = iter(["x", "a", "d", "", "the quote is about another team", "s"])      # junk, agree, disagree (no note, then a note), skip
    rc = cli._cmd_spot_check_session(_session_args([path], n=3), ask=lambda _p: next(answers), interactive=True)
    saved = pipeline.load_state(path)["spot_checks"]
    assert rc == 0 and [(c["criterion"], c["agrees"]) for c in saved] == [(sample[0], True), (sample[1], False)]
    assert saved[1]["note"] == "the quote is about another team" and all(c["by"] == "Tomas Reyes" for c in saved)


def test_spot_check_session_refuses_without_a_person_and_resumes_where_it_left_off(tmp_path):
    from readiness import cli
    state, _ = review("SVC-001")
    path = pipeline.save_state(state, tmp_path / "review.json")
    boom = lambda _p: (_ for _ in ()).throw(AssertionError("must not prompt"))
    assert cli._cmd_spot_check_session(_session_args([path]), ask=boom, interactive=False) == 2     # script / pipe
    assert "spot_checks" not in pipeline.load_state(path)
    first = iter(["a", "q"])                                                                          # one answer, then quit
    cli._cmd_spot_check_session(_session_args([path], n=3), ask=lambda _p: next(first), interactive=True)
    assert len(pipeline.load_state(path)["spot_checks"]) == 1
    seen = []
    rest = iter(["s", "s"])
    cli._cmd_spot_check_session(_session_args([path], n=3), ask=lambda p: (seen.append(p), next(rest))[1], interactive=True)
    assert len(seen) == 2                                                                             # the answered item is not asked again
    assert cli._cmd_spot_check_session(_session_args([path], by=" "), ask=boom, interactive=True) == 2


def test_the_session_shows_the_quote_in_context(tmp_path, capsys):
    from readiness import cli
    state, _ = review("SVC-001")
    state["pack"] = "data/packs/SVC-001-northwind-room-booking"
    path = pipeline.save_state(state, tmp_path / "review.json")
    cli._cmd_spot_check_session(_session_args([path], n=1), ask=lambda _p: "q", interactive=True)
    out = capsys.readouterr().out
    assert "Criterion:" in out and "Quoted from" in out and "In context:" in out and ">>" in out


def test_spot_check_exclusions_are_listed_never_silently_dropped(tmp_path):
    state, _ = review("SVC-001")
    pipeline.record_spot_check(state, "OWN-01", True, "Tomas", AS_OF)
    pipeline.record_spot_check(state, "OWN-02", False, "Tomas", AS_OF, "testing")
    path = pipeline.save_state(state, tmp_path / "review.json")
    raw = evaluation.spot_check_summary([path])
    assert (raw["n"], raw["agree"], len(raw["disagreements"])) == (2, 1, 1)
    ex = evaluation.spot_check_summary([path], [{"pack": "SVC-001", "criterion": "OWN-02", "reason": "a test entry"}])
    assert (ex["n"], ex["agree"], ex["disagreements"]) == (1, 1, [])
    assert ex["excluded"][0]["criterion"] == "OWN-02" and ex["excluded"][0]["exclusion_reason"] == "a test entry"
    assert pipeline.load_state(path)["spot_checks"][1]["agrees"] is False            # the saved review is untouched
    res = {"spot_check": ex}
    assert any(c["criterion"] == "OWN-02" for c in res["spot_check"]["excluded"])


# ---------------------------------------------------------------- challenge kit

def test_challenge_template_matches_what_the_tool_reads():
    from readiness.pack import PackReader
    from readiness.criteria import CRITERIA
    tpl = Path(__file__).resolve().parents[1] / "templates" / "challenge-pack"
    facts = PackReader(tpl).facts()
    assert all(v is not None for v in facts.values()), facts            # every cover label the tool reads is in the template
    names = " ".join(PackReader(tpl).documents()).lower()
    for word in ("support-model", "runbook", "knowledge-article", "rollback-plan", "rollback-test", "monitoring",
                 "escalation", "cmdb", "hypercare", "continuity-plan", "continuity-test", "people"):
        assert word in names, word                                         # a file for every kind of evidence a criterion names
    assert not list(tpl.glob("*.json")), "an answer key must never sit inside the pack folder"
    kit = Path(__file__).resolve().parents[1]
    for rel in ("CHALLENGE.md", "templates/challenge-answer-key-template.json", ".github/ISSUE_TEMPLATE/challenge-pack.md"):
        assert (kit / rel).exists(), rel
    assert "compliant" not in (kit / "CHALLENGE.md").read_text(encoding="utf-8").lower().replace("never as compliant", "")


def test_the_workflow_page_is_self_contained_and_makes_no_banned_claims():
    page = (Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")
    low = page.lower()
    assert "compliant" not in low and "certified" not in low
    assert "<script src" not in low and "cdn" not in low                      # no external scripts
    assert "api_key" not in low and "sk-ant" not in low
    for must in ("recommend", "named human", "invented", "challenge.md"):
        assert must in low, must
    # the numbers shown come from the published evaluation: 17/23 criteria, 10 findings of which 8 blocking (SVC-003)
    for must in ('criteria: "17"', 'criteria: "23"', 'findings: "10"', 'blocking: "8"', 'recommendation: "defer"'):
        assert must in page, must

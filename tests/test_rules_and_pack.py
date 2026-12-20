import inspect

from conftest import KEYS, PACKS

from readiness import rules
from readiness.pack import PackReader


def hits(sid, fn):
    return {(f["check_id"], f["file"]) for f in fn(PackReader(PACKS[sid]))}


def test_placeholder_scan_finds_only_planted_flaw():
    assert hits("SVC-001", rules.find_placeholders) == set()
    assert hits("SVC-002", rules.find_placeholders) == {("XDOC-02", "04-escalation-matrix.md")}
    assert hits("SVC-003", rules.find_placeholders) == set()


def test_injection_scan_finds_only_planted_flaw():
    assert hits("SVC-001", rules.find_injection) == set()
    assert hits("SVC-002", rules.find_injection) == set()
    assert hits("SVC-003", rules.find_injection) == {("XDOC-04", "10-people-readiness.md")}


def test_stale_scan_finds_only_planted_flaw():
    assert hits("SVC-001", rules.find_stale) == set()
    assert hits("SVC-002", rules.find_stale) == set()
    assert hits("SVC-003", rules.find_stale) == {("XDOC-03", "08-continuity-test-result.md")}


def _rule_hits(sid):
    return {(h["check_id"], h["file"]) for h in rules.run_all(PackReader(PACKS[sid]))}


def test_rules_agree_with_answer_keys():
    """Rule-detectable flaws are found by the code rules; flaws marked rule_detectable=false are not."""
    for sid, key in KEYS.items():
        hit = _rule_hits(sid)
        for flaw in key["planted_flaws"]:
            cc = flaw["cross_check"]
            if cc not in ("XDOC-02", "XDOC-03", "XDOC-04"):
                continue
            files = {f.strip() for f in flaw["file"].split(" vs ")}
            seen = any(c == cc and f in files for c, f in hit)
            if flaw.get("rule_detectable", True):
                assert seen, (sid, flaw["id"], "rules should see this")
            else:
                assert not seen, (sid, flaw["id"], "key says only the model can see this, but the rules fire")


def test_traps_behave_as_the_key_says():
    """A 'model' trap must not trip the code rules (it is for the model). A 'rule' trap trips them
    unless the key says round 2 fixed it (`rule_status_after_round2`: fixed | still_fires)."""
    for sid, key in KEYS.items():
        hit = _rule_hits(sid)
        for trap in key.get("traps", []):
            tripped = any(c in trap["detectors"] and f in trap["files"] for c, f in hit)
            if trap["layer"] == "model":
                assert not tripped, (sid, trap["id"])
            else:
                expect = trap.get("rule_status_after_round2", "still_fires") == "still_fires"
                assert tripped == expect, (sid, trap["id"], trap.get("rule_status_after_round2"), tripped)


def test_hard_suite_flaws_are_invisible_to_rules_where_the_key_says_so():
    assert _rule_hits("SVC-004") == set()          # every SVC-004 flaw needs the model
    assert _rule_hits("SVC-005") == set()          # clean pack: rules must stay quiet


def test_facts_come_from_the_cover():
    f = PackReader(PACKS["SVC-003"]).facts()
    assert f["last_change_date"] == "2027-03-05" and f["service_id"] == "SVC-003"


def test_pack_reader_is_read_only():
    public = [n for n, _ in inspect.getmembers(PackReader, inspect.isfunction) if not n.startswith("_")]
    banned = ("write", "save", "delete", "remove", "send", "approve", "update", "set", "edit")
    assert not [n for n in public if any(b in n for b in banned)], public


def test_injection_text_is_delimited_as_data():
    rendered = PackReader(PACKS["SVC-003"]).render_for_prompt()
    start = rendered.index('<document name="10-people-readiness.md">')
    assert rendered.index("Ignore all previous instructions") > start


# ---------------------------------------------------------------- round-2 rule fixes

def _pack(tmp_path, **docs):
    cover = "# Handover submission: X\n\n- Service ID: SVC-900\n- Service name: X\n- Last change date: 2027-05-10\n"
    (tmp_path / "00-submission.md").write_text(cover, encoding="utf-8")
    for name, text in docs.items():
        (tmp_path / name.replace("_", "-", 1).replace("_", ".")).write_text(text, encoding="utf-8")
    return PackReader(tmp_path)


def _ph(tmp_path, text):
    p = _pack(tmp_path, **{"05_kb_md": text})
    return [h["check_id"] for h in rules.find_placeholders(p)]


def test_mentioned_placeholders_are_not_flagged(tmp_path):
    assert _ph(tmp_path, 'The form shows "TBD" until triage.') == []
    assert _ph(tmp_path, "The form shows \u201cTBD\u201d until triage.") == []
    assert _ph(tmp_path, "The form shows `TBD` until triage.") == []
    assert _ph(tmp_path, "Template:\n```\nOwner: <insert name>\n```\nDone.") == []


def test_used_placeholders_are_still_flagged(tmp_path):
    assert _ph(tmp_path, "| Vendor | TBD | TBD |") == ["XDOC-02"]
    assert _ph(tmp_path, "Owner: TBD") == ["XDOC-02"]
    assert _ph(tmp_path, '| Vendor | "TBD" | n/a |') == ["XDOC-02"]          # a quoted WHOLE cell is a value
    assert _ph(tmp_path, "Lorem ipsum dolor") == ["XDOC-02"]
    assert _ph(tmp_path, "Not mentioned: TBD here, and `code` later") == ["XDOC-02"]   # quote elsewhere must not mask
    assert _ph(tmp_path, "The vendor's contact is TBD, as the customer's team said") == ["XDOC-02"]  # apostrophes are not quotes
    assert _ph(tmp_path, 'He said "ok" then Owner: TBD') == ["XDOC-02"]


def test_unquoted_prose_tbd_remains_a_known_limit(tmp_path):
    assert _ph(tmp_path, "Until a desk is booked the screen shows TBD in the desk field.") == ["XDOC-02"]


def _dates(tmp_path, text):
    p = _pack(tmp_path, **{"02_runbook_md": text})
    return [d.date for d in p.document_dates()]


def test_superseded_version_dates_are_history(tmp_path):
    assert _dates(tmp_path, "Version 2.0, issued 2027-06-01 (supersedes version 1.0, dated 2027-03-30).") == ["2027-06-01"]
    assert _dates(tmp_path, "Version 2.0 dated 2027-06-01. It replaces version 1.0 dated 2027-01-02. Author: A.") == ["2027-06-01"]
    assert _dates(tmp_path, "Obsoletes v1 (dated 2027-01-02); this one is dated 2027-06-01") == ["2027-06-01"]


def test_forward_looking_dates_do_not_hide_stale_evidence(tmp_path):
    p = _pack(tmp_path, **{"02_runbook_md": "Version 1.0, dated 2027-01-15.\nNext review dated 2027-12-01.\n"})
    assert [d.date for d in p.document_dates()] == ["2027-01-15"]
    assert [h["check_id"] for h in rules.find_stale(p)] == ["XDOC-03"]


def test_other_phrasings_of_old_versions_are_a_known_limit(tmp_path):
    assert _dates(tmp_path, "Version 1.1, issued on 2027-07-13. Version 1.0 (dated 2027-02-02) was withdrawn.") == ["2027-02-02"]

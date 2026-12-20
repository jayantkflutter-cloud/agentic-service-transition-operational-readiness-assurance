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


def test_traps_match_the_layer_they_claim_to_fool():
    """A 'rule' trap must really trip the code rules; a 'model' trap must not (it is for the model)."""
    for sid, key in KEYS.items():
        hit = _rule_hits(sid)
        for trap in key.get("traps", []):
            tripped = any(c in trap["detectors"] and f in trap["files"] for c, f in hit)
            assert tripped == (trap["layer"] == "rule"), (sid, trap["id"], trap["layer"], tripped)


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

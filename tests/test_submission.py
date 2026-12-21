"""The submission runner: an outsider's pack is hostile input, and the promise to testers
(run once, unmodified, on the named commit, post the raw result) is kept in code.

The fake model is the answer-key oracle, so these test the runner's own logic and safety,
not how well a real model judges a pack."""

import io
import zipfile
from datetime import date

import pytest
from conftest import KEYS, PACKS, FakeLLM

from readiness import cli, submission
from readiness.pack import PackReader

AS_OF = date(2026, 12, 20)
CLEAN = {"commit": "a" * 40, "verified": True, "modified_files": []}


def _files(sid="SVC-002"):
    return {p.name: p.read_bytes() for p in PACKS[sid].glob("*.md")}


def _zip(tmp_path, files, name="pack.zip", folder=None):
    p = tmp_path / name
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in files.items():
            z.writestr(f"{folder}/{n}" if folder else n, data)
    return p


def _raw_zip(tmp_path, entries, name="raw.zip"):
    p = tmp_path / name
    with zipfile.ZipFile(p, "w") as z:
        for info, data in entries:
            z.writestr(info, data)
    return p


def _oracle(sid="SVC-002", **kw):
    return FakeLLM(KEYS[sid], pack=PackReader(PACKS[sid]), **kw)


# ------------------------------------------------------------------ reading the submission

def test_a_folder_and_a_zip_of_a_good_pack_are_accepted(tmp_path):
    files, ignored, warnings = submission.collect(PACKS["SVC-002"])
    assert "00-submission.md" in files and not ignored and not warnings
    z = _zip(tmp_path, _files(), folder="my-pack")                  # a wrapping folder is unwrapped
    files2, _, _ = submission.collect(z)
    assert files2 == files


def test_mac_and_windows_junk_in_a_zip_is_ignored_and_reported(tmp_path):
    f = _files()
    z = _raw_zip(tmp_path, [(n, d) for n, d in f.items()] + [("__MACOSX/._00-submission.md", b"x"), (".DS_Store", b"x")])
    files, ignored, _ = submission.collect(z)
    assert set(files) == set(f) and len(ignored) == 2


@pytest.mark.parametrize("bad_name", ["../evil.md", "/etc/evil.md", "C:/evil.md", "..\\evil.md", "a/../../evil.md"])
def test_zip_slip_and_absolute_paths_are_refused(tmp_path, bad_name):
    z = _raw_zip(tmp_path, [("00-submission.md", b"x"), (bad_name, b"x")])
    with pytest.raises(submission.SubmissionError, match="absolute or parent"):
        submission.collect(z)


def test_links_encrypted_entries_folders_and_other_file_types_are_refused(tmp_path):
    link = zipfile.ZipInfo("link.md")
    link.external_attr = (0o120777 << 16)
    with pytest.raises(submission.SubmissionError, match="links are not allowed"):
        submission.collect(_raw_zip(tmp_path, [("00-submission.md", b"x"), (link, b"target")], "a.zip"))
    plain = _raw_zip(tmp_path, [("00-submission.md", b"x"), ("secret.md", b"x")], "b.zip")
    data = bytearray(plain.read_bytes())
    i = data.find(b"PK\x01\x02")                      # first central-directory entry: set the "encrypted" bit
    while i != -1:
        data[i + 8] |= 0x01
        i = data.find(b"PK\x01\x02", i + 4)
    plain.write_bytes(bytes(data))
    with pytest.raises(submission.SubmissionError, match="encrypted"):
        submission.collect(plain)
    with pytest.raises(submission.SubmissionError, match="only .md"):
        submission.collect(_raw_zip(tmp_path, [("00-submission.md", b"x"), ("answer-key.json", b"{}")], "c.zip"))
    with pytest.raises(submission.SubmissionError, match="folders are not allowed"):
        submission.collect(_raw_zip(tmp_path, [("00-submission.md", b"x"), ("sub/dir/a.md", b"x")], "d.zip"))
    with pytest.raises(submission.SubmissionError, match="not a valid zip"):
        (tmp_path / "bad.zip").write_bytes(b"not a zip")
        submission.collect(tmp_path / "bad.zip")


def test_size_and_count_limits_are_enforced_by_bounded_reads(tmp_path):
    many = {f"{i:02d}-doc.md": b"x" for i in range(14)}
    with pytest.raises(submission.SubmissionError, match="1 to 13 files"):
        submission.collect(_zip(tmp_path, many, "many.zip"))
    bomb = _zip(tmp_path, {"00-submission.md": b"A" * (3 * 1024 * 1024)}, "bomb.zip")   # tiny zip, huge content
    assert bomb.stat().st_size < 20_000
    with pytest.raises(submission.SubmissionError, match="larger than"):
        submission.collect(bomb)
    total = _zip(tmp_path, {f"{i:02d}-doc.md": b"y" * 40_000 for i in range(3)}, "total.zip")
    with pytest.raises(submission.SubmissionError, match="in total"):
        submission.collect(total)
    entries = _raw_zip(tmp_path, [(f"f{i}.md", b"x") for i in range(250)], "entries.zip")
    with pytest.raises(submission.SubmissionError, match="entries"):
        submission.collect(entries)


def test_bad_names_encoding_and_missing_cover_are_refused_with_every_problem_listed(tmp_path):
    cover = _files()["00-submission.md"]
    z = _zip(tmp_path, {"00-submission.md": b"# no cover fields", "my notes.md": b"x", "bin.md": b"a\x00b",
                        "latin.md": "caf\xe9".encode("latin-1")})
    with pytest.raises(submission.SubmissionError) as e:
        submission.collect(z)
    msg = str(e.value)
    assert "my notes.md" in msg and "NUL" in msg and "UTF-8" in msg and "Submitted by" in msg
    with pytest.raises(submission.SubmissionError, match="00-submission.md is required"):
        submission.collect(_zip(tmp_path, {"01-x.md": cover}, "nocover.zip"))


def test_a_key_shaped_file_name_is_warned_about(tmp_path):
    f = _files()
    f["answer-key.md"] = b"the planted flaws are ..."
    _, _, warnings = submission.collect(_zip(tmp_path, f))
    assert any("answer key" in w for w in warnings)


# ------------------------------------------------------------------ keeping the promise

def test_a_modified_tool_or_the_wrong_commit_is_refused_before_any_model_call(tmp_path):
    llm, ch = _oracle(), _oracle()
    dirty = {**CLEAN, "modified_files": ["src/readiness/rules.py"]}
    with pytest.raises(submission.SubmissionError, match="uncommitted changes"):
        submission.run(PACKS["SVC-002"], tmp_path / "o1", llm, ch, tier="Medium", as_of=AS_OF, tool=dirty)
    with pytest.raises(submission.SubmissionError, match="not the commit"):
        submission.run(PACKS["SVC-002"], tmp_path / "o2", llm, ch, tier="Medium", as_of=AS_OF, tool=CLEAN,
                       expect_commit="bbbbbbb")
    assert llm.calls == [] and ch.calls == [] and not (tmp_path / "o1").exists()


def test_expect_commit_accepts_a_prefix_and_allow_modified_is_recorded_in_the_result(tmp_path):
    dirty = {**CLEAN, "modified_files": ["src/readiness/rules.py"]}
    s = submission.run(PACKS["SVC-002"], tmp_path / "o", _oracle(), _oracle(), tier="Medium", as_of=AS_OF,
                       tool=dirty, expect_commit="aaaaaaa", allow_modified=True)
    md = (tmp_path / "o" / "RESULT.md").read_text(encoding="utf-8")
    assert "NOT the unmodified tool" in md and "src/readiness/rules.py" in md
    assert s["tool"]["modified_files"]


def test_a_bad_key_hash_and_a_used_output_folder_are_refused(tmp_path):
    with pytest.raises(submission.SubmissionError, match="64-character"):
        submission.run(PACKS["SVC-002"], tmp_path / "o", _oracle(), _oracle(), tier="Medium", as_of=AS_OF,
                       tool=CLEAN, key_hash="abc")
    (tmp_path / "used").mkdir()
    (tmp_path / "used" / "old.txt").write_text("previous run")
    with pytest.raises(submission.SubmissionError, match="not empty"):
        submission.run(PACKS["SVC-002"], tmp_path / "used", _oracle(), _oracle(), tier="Medium", as_of=AS_OF, tool=CLEAN)


# ------------------------------------------------------------------ a whole run

def test_a_whole_run_writes_a_result_that_says_it_is_unscored(tmp_path):
    z = _zip(tmp_path, _files(), folder="tester-pack")
    key_hash = "ab" * 32
    s = submission.run(z, tmp_path / "run", _oracle(), _oracle(), tier="Medium", as_of=AS_OF, tool=CLEAN,
                       key_hash=key_hash, expect_commit="aaaa")
    out = tmp_path / "run"
    for f in ("pack/00-submission.md", "review.json", "challenger-report.json", "decision-pack.md",
              "decision-pack.html", "RESULT.md", "result.json"):
        assert (out / f).is_file(), f
    md = (out / "RESULT.md").read_text(encoding="utf-8")
    assert "not yet scored" in md.lower() and key_hash in md and "a" * 40 in md
    assert "Recommendation:" in md and "Independent Assurance Challenger" in md
    assert "recommend" in md and "named human decides" in md
    import json
    r = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert r["scored"] is False and r["key_hash"] == key_hash and r["tool_commit"] == "a" * 40
    assert s["calls"]["total"] > 0 and r["model_calls"] == s["calls"]["total"] and "answered from the cache" in md
    assert "compliant" not in md.lower() and "certified" not in md.lower()


def test_the_runner_never_reads_an_answer_key_and_confirms_the_tier_is_human(tmp_path):
    submission.run(PACKS["SVC-002"], tmp_path / "run", _oracle(), _oracle(), tier="Medium", as_of=AS_OF, tool=CLEAN)
    import json
    state = json.loads((tmp_path / "run" / "review.json").read_text(encoding="utf-8"))
    assert state["tier_confirmed_by"] == "human (--tier)"
    assert not any("key" in p.name.lower() for p in (tmp_path / "run" / "pack").iterdir())


def test_quoted_pack_text_cannot_notify_anyone_or_inject_html_when_posted(tmp_path):
    f = _files()
    first = f["01-support-model.md"].decode("utf-8").splitlines()[0]
    f["01-support-model.md"] = f["01-support-model.md"].replace(
        first.encode(), b"# Support @octocat <img src=x onerror=alert(1)> | pipe", 1)
    mod = tmp_path / "modified-pack"
    mod.mkdir()
    for n, d in f.items():
        (mod / n).write_bytes(d)
    # the oracle quotes the first line of 01-support-model.md, so it quotes the hostile line
    llm = lambda: FakeLLM(KEYS["SVC-002"], pack=PackReader(mod))
    submission.run(_zip(tmp_path, f), tmp_path / "run", llm(), llm(), tier="Medium", as_of=AS_OF, tool=CLEAN)
    md = (tmp_path / "run" / "RESULT.md").read_text(encoding="utf-8")
    assert "@octocat" not in md and "@\u200boctocat" in md
    assert "<img" not in md and "&lt;img" in md
    assert "\\| pipe" in md


def test_md_safe_shortens_and_defuses():
    out = submission.md_safe("hi @bob\n<b>x</b> | y " + "z" * 300, limit=40)
    assert len(out) < 80 and "@bob" not in out and "<b>" not in out and "\n" not in out


# ------------------------------------------------------------------ the command

def test_the_command_checks_for_free_and_only_calls_a_model_with_yes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(submission, "tool_info", lambda *a, **k: CLEAN)
    monkeypatch.setattr(cli, "make_llm", lambda *a, **k: pytest.fail("a dry run must not build a model client"))
    code = cli.main(["run-submission", str(PACKS["SVC-002"]), "--out", str(tmp_path / "o"), "--tier", "Medium"])
    out = capsys.readouterr().out
    assert code == 0 and "Pack OK" in out and "Dry run only" in out and not (tmp_path / "o").exists()


def test_the_command_refuses_a_bad_pack_with_exit_2_and_no_model(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "make_llm", lambda *a, **k: pytest.fail("a refused pack must not reach a model"))
    bad = _zip(tmp_path, {"00-submission.md": b"x", "evil.exe": b"MZ"})
    code = cli.main(["run-submission", str(bad), "--out", str(tmp_path / "o"), "--tier", "Medium", "--yes"])
    assert code == 2 and "only .md" in capsys.readouterr().err


def test_the_command_runs_end_to_end_with_yes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(submission, "tool_info", lambda *a, **k: CLEAN)
    monkeypatch.setattr(cli, "make_llm", lambda *a, **k: _oracle())
    code = cli.main(["run-submission", str(PACKS["SVC-002"]), "--out", str(tmp_path / "o"),
                     "--tier", "Medium", "--yes", "--as-of", "2026-12-20"])
    out = capsys.readouterr().out
    assert code == 0 and "Result to post (not yet scored)" in out and (tmp_path / "o" / "RESULT.md").is_file()


def test_tier_and_modified_tool_flags_are_enforced_by_the_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(submission, "tool_info", lambda *a, **k: {**CLEAN, "modified_files": ["src/x.py"]})
    monkeypatch.setattr(cli, "make_llm", lambda *a, **k: pytest.fail("must not reach a model"))
    assert cli.main(["run-submission", str(PACKS["SVC-002"]), "--out", str(tmp_path / "o"),
                     "--tier", "Medium", "--yes"]) == 2
    assert "uncommitted changes" in capsys.readouterr().err
    with pytest.raises(SystemExit):                                         # a human must confirm a tier
        cli.main(["run-submission", str(PACKS["SVC-002"]), "--out", str(tmp_path / "o")])

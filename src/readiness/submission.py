"""Run one outside tester's pack through the whole pipeline, once, and write a result to publish.

CHALLENGE.md promises: the tool is run once, unmodified, on the commit the tester names, and
the result is posted exactly as produced. This module is what keeps that promise in code:

- The submission is untrusted. It is checked against the published limits (markdown only, at
  most 13 files, about 100 KB) BEFORE any model is called, and a zip is unpacked by reading
  bounded bytes, never by extracting paths, so a hostile archive cannot write outside the
  output folder, exhaust memory or smuggle in a non-markdown file.
- A tool with uncommitted changes under src/ is refused (override is explicit and is written
  into the result), and `expect_commit` refuses a run on any commit but the one named.
- The result file records the tool commit, the pack's hash, the tier and who confirmed it,
  the model and backend, and says plainly that it is not yet scored.
- Text from the pack is quoted in the result. It is HTML-escaped, and every "@" gets a
  zero-width space so a quote cannot notify anyone when the result is posted to GitHub.
- It never sees the tester's answer key: scoring happens afterwards, with the tester.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import subprocess
import zipfile
from datetime import date
from pathlib import Path

from . import agents, challenger, decision, localrules, pipeline
from .llm import LLM
from .pack import SUBMISSION, PackReader

MAX_FILES = 13
MAX_TOTAL = 100 * 1024          # bytes, as published in CHALLENGE.md ("about 100 KB")
MAX_FILE = 100 * 1024
MAX_ZIP_ENTRIES = 200            # entries looked at before giving up (folders and junk included)
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}\.md$")
_IGNORED_DIRS = {"__macosx"}
_IGNORED_FILES = {".ds_store", "thumbs.db", "desktop.ini"}
_REQUIRED_COVER = ("Service ID", "Service name", "Submitted by", "Last change date")
_ROOT = Path(__file__).resolve().parents[2]


class SubmissionError(ValueError):
    """The submission or the tool was refused. Nothing was sent to a model."""


# ------------------------------------------------------------------ reading the submission safely

def _ignored(parts: tuple[str, ...]) -> bool:
    return any(p.lower() in _IGNORED_DIRS for p in parts[:-1]) or parts[-1].lower() in _IGNORED_FILES


def _from_dir(src: Path) -> tuple[dict[str, bytes], list[str]]:
    files: dict[str, bytes] = {}
    ignored: list[str] = []
    for p in sorted(src.iterdir()):
        if p.name.lower() in _IGNORED_FILES:
            ignored.append(p.name)
        elif p.is_symlink():
            raise SubmissionError(f"{p.name}: links are not allowed in a pack")
        elif p.is_dir():
            raise SubmissionError(f"{p.name}: folders are not allowed, send a flat set of .md files")
        elif p.suffix != ".md":
            raise SubmissionError(f"{p.name}: only .md files are allowed")
        else:
            with p.open("rb") as fh:
                data = fh.read(MAX_FILE + 1)
            if len(data) > MAX_FILE:
                raise SubmissionError(f"{p.name}: larger than {MAX_FILE // 1024} KB")
            files[p.name] = data
    return files, ignored


def _from_zip(src: Path) -> tuple[dict[str, bytes], list[str]]:
    try:
        zf = zipfile.ZipFile(src)
    except zipfile.BadZipFile:
        raise SubmissionError(f"{src.name}: not a valid zip file") from None
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise SubmissionError(f"the zip has {len(infos)} entries; a pack is at most {MAX_FILES} files")
        entries: list[tuple[tuple[str, ...], zipfile.ZipInfo]] = []
        ignored: list[str] = []
        for info in infos:
            raw = info.filename.replace("\\", "/")
            if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw) or ".." in raw.split("/"):
                raise SubmissionError(f"{info.filename!r}: absolute or parent paths are not allowed")
            parts = tuple(p for p in raw.split("/") if p)
            if info.is_dir() or not parts:
                continue
            if _ignored(parts):
                ignored.append(raw)
                continue
            if info.flag_bits & 0x1:
                raise SubmissionError(f"{raw}: encrypted entries are not allowed")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise SubmissionError(f"{raw}: links are not allowed in a pack")
            entries.append((parts, info))
        if entries and len({p[0] for p, _ in entries}) == 1 and all(len(p) > 1 for p, _ in entries):
            entries = [(p[1:], i) for p, i in entries]          # one wrapping folder: unwrap it
        files: dict[str, bytes] = {}
        total = 0
        for parts, info in entries:
            if len(parts) != 1:
                raise SubmissionError(f"{'/'.join(parts)}: folders are not allowed, send a flat set of .md files")
            name = parts[0]
            if not name.endswith(".md"):
                raise SubmissionError(f"{name}: only .md files are allowed")
            if name in files:
                raise SubmissionError(f"{name}: appears twice")
            with zf.open(info) as fh:
                data = fh.read(MAX_FILE + 1)                      # bounded: a lying header cannot exhaust memory
            if len(data) > MAX_FILE:
                raise SubmissionError(f"{name}: larger than {MAX_FILE // 1024} KB when unpacked")
            total += len(data)
            if total > MAX_TOTAL:
                raise SubmissionError(f"the pack is larger than {MAX_TOTAL // 1024} KB in total")
            files[name] = data
    return files, ignored


def collect(src: str | Path) -> tuple[dict[str, str], list[str], list[str]]:
    """Read and validate a submission (folder or .zip). Returns (files, ignored names, warnings)."""
    src = Path(src)
    if src.is_dir():
        raw, ignored = _from_dir(src)
    elif src.is_file() and src.suffix.lower() == ".zip":
        raw, ignored = _from_zip(src)
    else:
        raise SubmissionError(f"{src}: give a folder of .md files or a .zip of them")
    errs: list[str] = []
    if not 1 <= len(raw) <= MAX_FILES:
        errs.append(f"a pack is 1 to {MAX_FILES} files; this has {len(raw)}")
    if sum(map(len, raw.values())) > MAX_TOTAL:
        errs.append(f"the pack is larger than {MAX_TOTAL // 1024} KB in total")
    files: dict[str, str] = {}
    for name, data in raw.items():
        if not _NAME.match(name):
            errs.append(f"{name}: file names use letters, digits, dot, dash and underscore only, and end in .md")
            continue
        if b"\x00" in data:
            errs.append(f"{name}: contains a NUL byte")
            continue
        try:
            files[name] = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            errs.append(f"{name}: not valid UTF-8 text")
    if SUBMISSION not in files:
        errs.append(f"{SUBMISSION} is required (the cover sheet)")
    else:
        missing = [f for f in _REQUIRED_COVER
                   if not re.search(rf"^- {re.escape(f)}:\s*\S", files[SUBMISSION], re.M)]
        if missing:
            errs.append(f"{SUBMISSION} must have these cover lines, written as '- Label: value': {', '.join(missing)}")
    if errs:
        raise SubmissionError("pack refused:\n  - " + "\n  - ".join(errs))
    warnings = [f"{n}: the name suggests an answer key. Keys must stay OUT of the pack."
                for n in files if re.search(r"answer|\bkey\b|solution|planted", n, re.I)]
    return files, ignored, warnings


def pack_hash(files: dict[str, str]) -> str:
    body = "".join(f"{n}\0{hashlib.sha256(t.encode('utf-8')).hexdigest()}\n" for n, t in sorted(files.items()))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ the tool itself

def tool_info(root: Path = _ROOT) -> dict:
    def git(*args: str) -> str | None:
        try:
            r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.strip() if r.returncode == 0 else None
    commit = git("rev-parse", "HEAD")
    status = git("status", "--porcelain", "--", "src", "pyproject.toml")
    return {"commit": commit, "verified": commit is not None and status is not None,
            "modified_files": [ln[3:] for ln in status.splitlines()] if status else []}


def check_tool(info: dict, expect_commit: str | None, allow_modified: bool) -> None:
    if expect_commit:
        if not info["commit"] or not info["commit"].startswith(expect_commit.strip().lower()):
            raise SubmissionError(f"the tool is at {info['commit'] or 'an unknown commit'}, not the commit "
                                  f"{expect_commit!r} named in the issue. Check that commit out first")
    if info["modified_files"] and not allow_modified:
        raise SubmissionError("the tool has uncommitted changes, so this would not be the unmodified tool "
                              f"promised to testers: {', '.join(info['modified_files'])}. Commit or discard them, "
                              "or pass --allow-modified-tool (the result will say so)")


# ------------------------------------------------------------------ the result file

def md_safe(text: str, limit: int | None = None) -> str:
    """Make quoted pack text safe to post: no HTML, no table breaks, no @mentions."""
    t = " ".join(str(text).split())
    if limit and len(t) > limit:
        t = t[: limit - 1].rstrip() + "…"
    return html.escape(t, quote=False).replace("|", "\\|").replace("@", "@\u200b")


def _calls(llms: list) -> dict:
    """Every model call this run made (review, intake and Challenger), and how many were answered
    from the cache, that is, reused from an earlier identical request rather than asked afresh."""
    seen = [c for llm in llms if llm is not None for c in llm.calls]
    return {"models": sorted({c.get("model", "?") for c in seen}),
            "backends": sorted({c.get("backend", "?") for c in seen}),
            "total": len(seen), "cached": sum(1 for c in seen if c.get("cached"))}


def render_result(s: dict) -> str:
    st, rep, d = s["state"], s["report"], s["decision"]
    tool = s["tool"]
    rows = "\n".join(f"| {cid} | {r['result']} | {md_safe(r['citations'][0]['quote'], 120) if r['citations'] else '-'} |"
                     for cid, r in sorted(st["results"].items()))
    fnd = "\n".join(
        f"- **{f['id']}** `{f['check']}` {'**BLOCKING**' if f['blocking'] else 'non-blocking'}: {md_safe(f['title'], 200)}"
        + (f" _(local rule, source {md_safe(f['local_rule_source'], 80)})_" if f.get("local_rule_source") else "")
        for f in st["findings"]) or "- None."
    issues = "\n".join(f"- [{i['severity']}] {i['type']}: {md_safe(i['detail'], 240)}" for i in rep["issues"]) or "- None."
    mod = ("" if not tool["modified_files"] else
           f"\n> **The tool had local changes when this ran** ({', '.join(tool['modified_files'])}). "
           "This is NOT the unmodified tool.\n")
    unverified = "" if tool["verified"] else "\n> The tool's commit could not be verified (not a git checkout).\n"
    kh = (f"The tester sealed their answer key with SHA-256 `{s['key_hash']}`." if s["key_hash"]
          else "No sealed-key hash was recorded for this run.")
    late = [r["id"] for r in localrules.overdue(st.get("local_rules"), date.fromisoformat(st["as_of"]))]
    local = (f"\nLocal rules applied: {len(st['local_rules']['rules'])} from `{md_safe(st['local_rules']['file'], 60)}`."
             + (f" Past their review date, still applied: {', '.join(late)}." if late else "") + "\n"
             if st.get("local_rules") else "")
    return f"""# Challenge result: {md_safe(st['service_name'], 100)} ({md_safe(st['service_id'], 40)})

Raw output of one run of the tool. Nothing has been edited, and it is **not yet scored**: the tester's
answer key has not been revealed. {kh}
{mod}{unverified}
| | |
|---|---|
| Pack | {s['files']} files, sha256 `{s['pack_sha256'][:16]}…` |
| Tool commit | `{tool['commit'] or 'unknown'}` |
| Run date | {s['as_of']} |
| Tier | **{st['tier']}**, confirmed by {md_safe(st['tier_confirmed_by'], 80)} |
| Model | {', '.join(s['calls']['models']) or 'none'} via {', '.join(s['calls']['backends']) or 'none'} |
| Model calls | {s['calls']['total']} ({s['calls']['cached']} answered from the cache) |
{local}
## Recommendation: {d['recommendation'].upper()}

Status **{d['overall']}**, {d['met']} of {d['required']} required criteria met ({d['score']:.0%}). {md_safe(d['rule_reason'])}
{'**HOLD: the Assurance Challenger stopped this pack.**' if d['challenger']['held'] else ''}
The recommendation comes from fixed rules. The agents only recommend. A named human decides.

## Findings ({len(st['findings'])})

{fnd}

## Independent Assurance Challenger: {rep['outcome'].upper()}

{issues}

{md_safe(rep['note'])}

## Criterion results

| Criterion | Result | First quoted evidence |
|---|---|---|
{rows}

## How to read this

- A `met` needs a quoted line; "no_evidence" is a valid answer. Quotes above are shortened.
- Every pack line quoted here is the tester's invented text, shown as data.
- Next: the tester reveals their key and we score it together. Misses and false alarms are published.
- A cached call reuses the model's answer to an identical earlier request. It is zero for a pack the tool has never seen.
- Limits: one model, one author, one run. See `docs/EVALUATION.md`.
"""


# ------------------------------------------------------------------ the whole run

def run(src: str | Path, out: str | Path, llm: LLM, challenger_llm: LLM | None, *,
        tier: str | None, as_of: date, local_rules: str | Path | None = None, key_hash: str | None = None,
        expect_commit: str | None = None, allow_modified: bool = False, sample: int = 5,
        tool: dict | None = None) -> dict:
    files, ignored, warnings = collect(src)
    if key_hash is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", key_hash.strip()):
        raise SubmissionError("--key-hash must be the 64-character SHA-256 the tester posted")
    tool = tool or tool_info()
    check_tool(tool, expect_commit, allow_modified)
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise SubmissionError(f"{out} already exists and is not empty. One folder per run, so results never mix")
    pack_dir = out / "pack"
    pack_dir.mkdir(parents=True)
    for name, text in files.items():
        (pack_dir / name).write_text(text, encoding="utf-8", newline="\n")

    pack = PackReader(pack_dir)
    rec = None
    if tier:
        chosen, by = tier, "human (--tier)"
    else:
        rec = agents.intake(pack, llm)
        chosen, by = rec["tier"], "human (--accept-recommended-tier)"
    state = pipeline.run_review(pack_dir, chosen, llm, as_of, by, rec, local_rules=local_rules)
    pipeline.save_state(state, out / "review.json")

    report = challenger.run(state, pack, challenger_llm, sample)
    (out / "challenger-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    d = decision.build(state, pack, as_of, None, report)      # no model-written narrative: nothing to dispute
    (out / "decision-pack.md").write_text(decision.render_markdown(d), encoding="utf-8")
    (out / "decision-pack.html").write_text(decision.render_html(d), encoding="utf-8")

    summary = {"state": state, "report": report, "decision": d, "tool": tool, "as_of": as_of.isoformat(),
               "files": len(files), "pack_sha256": pack_hash(files), "calls": _calls([llm, challenger_llm]),
               "key_hash": key_hash.strip().lower() if key_hash else None, "ignored": ignored, "warnings": warnings}
    (out / "RESULT.md").write_text(render_result(summary), encoding="utf-8")
    (out / "result.json").write_text(json.dumps({
        "service_id": state["service_id"], "tier": state["tier"], "tier_confirmed_by": state["tier_confirmed_by"],
        "recommendation": d["recommendation"], "overall": d["overall"], "challenger_outcome": report["outcome"],
        "findings": [{"id": f["id"], "check": f["check"], "blocking": f["blocking"]} for f in state["findings"]],
        "results": {c: r["result"] for c, r in state["results"].items()},
        "pack_sha256": summary["pack_sha256"], "tool_commit": tool["commit"], "tool_modified": tool["modified_files"],
        "models": summary["calls"]["models"], "model_calls": summary["calls"]["total"],
        "model_calls_cached": summary["calls"]["cached"], "key_hash": summary["key_hash"], "scored": False,
    }, indent=2), encoding="utf-8")
    return summary

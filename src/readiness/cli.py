"""Command line. Every command is read-and-draft only; the human runs it and decides."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from . import agents, assurance, challenger, decision, evaluation, localrules, pipeline, submission
from .criteria import TIERS
from .llm import make_llm
from .pack import PackReader


def load_dotenv(path: str | Path = ".env") -> None:
    """Load KEY=VALUE lines from a git-ignored .env into the environment.
    Never overrides a variable that is already set; never prints values."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():  # -sig: tolerate a Windows BOM
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _today(s: str | None) -> date:
    return date.fromisoformat(s) if s else date.today()


def _cmd_intake(a: argparse.Namespace) -> int:
    rec = agents.intake(PackReader(a.pack), make_llm())
    print(json.dumps(rec, indent=2))
    print("\nThis is a recommendation only. Confirm it with:  readiness review PACK --tier <tier>",
          file=sys.stderr)
    return 0


def _cmd_review(a: argparse.Namespace) -> int:
    llm = make_llm()
    pack = PackReader(a.pack)
    rec = None
    if a.tier:
        tier, by = a.tier, "human (--tier)"
    else:
        rec = agents.intake(pack, llm)
        tier, by = rec["tier"], "human (--accept-recommended-tier)"
        print(f"Intake recommends tier {tier}: {rec['rationale']}", file=sys.stderr)
    try:
        state = pipeline.run_review(a.pack, tier, llm, _today(a.as_of), by, rec,
                                    local_rules=a.local_rules)
    except localrules.LocalRulesError as e:
        print(f"Local rules refused, nothing was reviewed.\n{e}", file=sys.stderr)
        return 2
    out = pipeline.save_state(state, a.out or Path("runs") / state["service_id"] / "review.json")
    for r in localrules.overdue(state.get("local_rules"), _today(a.as_of)):
        print(f"warning: local rule {r['id']} is past its review date ({r['review_by']}). It is still applied; "
              "its owner should re-confirm or retire it.", file=sys.stderr)
    for r in localrules.due_soon(state.get("local_rules"), _today(a.as_of)):
        print(f"warning: local rule {r['id']} is due for review on {r['review_by']} "
              f"({r['days_left']} days, within {localrules.DEFAULT_WARN_DAYS} days).", file=sys.stderr)
    _summary(state)
    print(f"State saved to {out}")
    return 0


def _cmd_run_submission(a: argparse.Namespace) -> int:
    """Run an outside tester's pack once, unmodified, and write the result to publish."""
    try:
        files, ignored, warnings = submission.collect(a.pack)
        tool = submission.tool_info()
        submission.check_tool(tool, a.expect_commit, a.allow_modified_tool)
    except submission.SubmissionError as e:
        print(f"Refused, nothing was sent to a model.\n{e}", file=sys.stderr)
        return 2
    kb = sum(len(t.encode("utf-8")) for t in files.values()) / 1024
    print(f"Pack OK: {len(files)} files, {kb:.0f} KB, sha256 {submission.pack_hash(files)[:16]}...")
    for w in warnings:
        print(f"  warning: {w}", file=sys.stderr)
    if ignored:
        print(f"  ignored: {', '.join(ignored)}")
    print(f"Tool commit: {tool['commit'] or 'unknown'}"
          + (f"  (MODIFIED: {', '.join(tool['modified_files'])})" if tool["modified_files"] else ""))
    if not a.yes:
        print("Dry run only. A real run makes model calls on your subscription or API account: "
              "20 for one Medium-tier pack when measured once (9 review + 11 Challenger); a High-tier pack "
              "has more criteria, so expect more. The exact number is printed after. Re-run with --yes to go.")
        return 0
    llm = make_llm()
    ch_llm = None if a.no_challenger_model else make_llm("READINESS_CHALLENGER_MODEL")
    try:
        s = submission.run(a.pack, a.out, llm, ch_llm, tier=a.tier, as_of=_today(a.as_of),
                           local_rules=a.local_rules, key_hash=a.key_hash, expect_commit=a.expect_commit,
                           allow_modified=a.allow_modified_tool, sample=a.sample, tool=tool)
    except (submission.SubmissionError, localrules.LocalRulesError) as e:
        print(f"Refused.\n{e}", file=sys.stderr)
        return 2
    d = s["decision"]
    print(f"Recommendation (computed by rules): {d['recommendation']}  [{d['overall']}]")
    print(f"Challenger: {s['report']['outcome'].upper()}   findings: {len(s['state']['findings'])}   "
          f"model calls: {s['calls']['total']} ({s['calls']['cached']} answered from the cache)")
    print(f"Result to post (not yet scored): {Path(a.out) / 'RESULT.md'}")
    return 0


def _cmd_local_rules_status(a: argparse.Namespace) -> int:
    """Which local rules are due for re-confirmation. No pack, no model, no cost. Exit 0 normally; with
    --fail-on, exit 1 when something needs attention, so a scheduled job can alert the rules owner."""
    if not 0 <= a.warn_days <= localrules.MAX_REVIEW_DAYS:
        print(f"--warn-days must be between 0 and {localrules.MAX_REVIEW_DAYS}", file=sys.stderr)
        return 2
    as_of = _today(a.as_of)
    try:
        info = localrules.inspect(a.file, as_of)
    except localrules.LocalRulesError as e:
        print(str(e), file=sys.stderr)
        return 2
    rows = localrules.status_rows(info["rules"], as_of, a.warn_days)
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in ("overdue", "due_soon", "ok", "no_review_date")}
    if a.json:
        print(json.dumps({"organisation": info["organisation"], "file": info["file"], "as_of": as_of.isoformat(),
                          "warn_days": a.warn_days, "counts": counts, "rules": rows}, indent=2))
    else:
        print(f"Local rules: {info['organisation'] or '(no organisation named)'}, file {info['file']}, as of {as_of}")
        print(f"{'ID':<8}{'Review by':<12}{'Days left':>9}  {'Status':<9} Approved by (role), date, source")
        for r in rows:
            left = "-" if r["days_left"] is None else str(r["days_left"])
            label = {"ok": "ok", "due_soon": "DUE SOON", "overdue": "OVERDUE", "no_review_date": "no date"}[r["status"]]
            print(f"{r['id']:<8}{r['review_by'] or '-':<12}{left:>9}  {label:<9} {r['approved_by']} ({r['approver_role']}), "
                  f"{r['approved_date']}, {r['source']}")
        print(f"{counts['overdue']} overdue, {counts['due_soon']} due within {a.warn_days} days, {counts['ok']} ok. "
              "An overdue rule is still applied to reviews; its owner should re-confirm or retire it.")
    bad = counts["overdue"] or (a.fail_on == "due-soon" and counts["due_soon"])
    return 1 if a.fail_on and bad else 0


def _cmd_rework(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    state = pipeline.rework(state, a.pack, make_llm(), _today(a.as_of))
    pipeline.save_state(state, a.state)
    _summary(state)
    return 0


def _cmd_decision_pack(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    llm = None if a.no_narrative else make_llm()
    report_path = Path(a.state).parent / "challenger-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else None
    d = decision.build(state, PackReader(state["pack"]), _today(a.as_of), llm, report)
    out = Path(a.out) if a.out else Path(a.state).parent
    out.mkdir(parents=True, exist_ok=True)
    (out / "decision-pack.md").write_text(decision.render_markdown(d), encoding="utf-8")
    (out / "decision-pack.html").write_text(decision.render_html(d), encoding="utf-8")
    print(f"Recommendation (computed by rules): {d['recommendation']}  [{d['overall']}]")
    print(f"Independent challenge: {d['challenger']['status']}")
    if not d["review_complete"]:
        print("DRAFT: review not complete; open blocking findings must go back to the onboarding team.")
    print(f"Wrote {out / 'decision-pack.md'} and {out / 'decision-pack.html'}")
    return 0


def _cmd_accept_risk(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    pipeline.accept_risk(state, a.finding, a.by, a.rationale, _today(a.as_of))
    pipeline.save_state(state, a.state)
    _summary(state)
    return 0


def _cmd_dismiss(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    pipeline.dismiss_finding(state, a.finding, a.by, a.reason, _today(a.as_of))
    pipeline.save_state(state, a.state)
    _summary(state)
    return 0


def _cmd_decide(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    pipeline.record_decision(state, a.decision, a.by, a.rationale or "", _today(a.as_of))
    pipeline.save_state(state, a.state)
    e = state["decisions"][-1]
    print(f"Logged: {e['decision']} by {e['by']} (recommended {e['recommended']}; "
          f"agrees={e['agrees_with_recommendation']})")
    return 0


def _cmd_challenge(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    llm = None
    if not a.no_model:
        llm = make_llm("READINESS_CHALLENGER_MODEL")
    report = challenger.run(state, PackReader(state["pack"]), llm, a.sample)
    out = Path(a.state).parent / "challenger-report.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")  # separate from review.json
    print(f"Challenger outcome: {report['outcome'].upper()}  ({len(report['issues'])} issue(s); "
          f"model checks {'on' if report['model_checks'] else 'off'})")
    for i in report["issues"]:
        print(f"  [{i['severity']}] {i['type']}: {i['detail']}")
    print(report["note"])
    print(f"Report for the human: {out}")
    return 0


def _spot_check_exclusions() -> list[dict]:
    """Optional runs/spot_check_exclusions.json: [{"pack","criterion","reason"}]. Lets the checker withdraw an
    entry (for example a test entry) without editing the saved review; the report lists every exclusion."""
    p = Path("runs/spot_check_exclusions.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def _cmd_spot_check(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    pipeline.record_spot_check(state, a.criterion, a.agree, a.by, _today(a.as_of), a.note or "")
    pipeline.save_state(state, a.state)
    print(f"Recorded: {a.criterion} {'agrees' if a.agree else 'DISAGREES'} ({a.by})")
    return 0


def _context(state: dict, citation: dict, lines: int = 4) -> str:
    """A few lines of the source file around the quote, so the human can judge it in place."""
    try:
        text = PackReader(state["pack"]).text(citation["file"])
    except Exception:
        return "(source file not available here)"
    rows = text.splitlines()
    needle = " ".join(citation["quote"].split())
    for i, row in enumerate(rows):
        if needle and needle in " ".join(row.split()):
            lo, hi = max(0, i - lines), min(len(rows), i + lines + 1)
            return "\n".join(("  >> " if j == i else "     ") + rows[j] for j in range(lo, hi))
    return "(the quote spans several lines; open the file to read it in place)"


def _cmd_spot_check_session(a: argparse.Namespace, ask=input, interactive: bool | None = None) -> int:
    """HUMAN: walk through the sample of 'met' items and record each verdict yourself.
    Refuses to run unless a person is at the keyboard, so a script cannot answer for them."""
    if not (sys.stdin.isatty() if interactive is None else interactive):
        print("This needs a person answering at the keyboard. Run it in your own terminal.")
        return 2
    if not a.by.strip():
        print("Give your name with --by.")
        return 2
    done = 0
    for path in a.states:
        state = pipeline.load_state(path)
        already = {c["criterion"] for c in state.get("spot_checks", [])}
        todo = [it for it in decision.spot_check_sample(state, a.n) if it["criterion"] not in already]
        print(f"\n=== {state['service_id']} {state['service_name']}: {len(todo)} item(s) to check "
              f"({len(already)} already recorded) ===")
        for k, it in enumerate(todo, 1):
            print(f"\n[{k}/{len(todo)}] {state['service_id']} / {it['criterion']}")
            print(f"Criterion: {it['text']}")
            for c in it["citations"]:
                print(f"Quoted from {c['file']}:\n  \"{c['quote']}\"\nIn context:\n{_context(state, c)}")
            while True:
                ans = ask("Is this genuinely met?  [a]gree  [d]isagree  [s]kip  [q]uit : ").strip().lower()
                if ans in ("a", "d", "s", "q"):
                    break
                print("Please answer a, d, s or q (there is no default).")
            if ans == "q":
                pipeline.save_state(state, path)
                print(f"Stopped. {done} verdict(s) recorded this session.")
                return 0
            if ans == "s":
                continue
            note = ask("Note (optional, Enter to skip): ").strip() if ans == "d" else ""
            if ans == "d" and not note:
                note = ask("Please say briefly why you disagree: ").strip()
            pipeline.record_spot_check(state, it["criterion"], ans == "a", a.by, _today(a.as_of), note)
            pipeline.save_state(state, path)             # saved after every answer: quitting loses nothing
            done += 1
            print(f"Recorded: {it['criterion']} {'agrees' if ans == 'a' else 'DISAGREES'}")
    print(f"\nDone. {done} verdict(s) recorded this session.")
    return 0


def _cmd_evaluate(a: argparse.Namespace) -> int:
    out = Path(a.out)
    states = sorted(Path("runs").glob("*/review.json"))
    if a.mode == "live":
        if not a.yes:
            sub = os.environ.get("READINESS_BACKEND", "api").startswith("claude")
            print("Live evaluation makes roughly 130 to 170 model calls. "
                  + ("They draw on your Claude subscription usage (no extra charge, but they may hit "
                     "usage limits; completed calls are cached so a re-run resumes)."
                     if sub else "On the API backend this spends real money.")
                  + "\nRe-run with --yes to proceed. Nothing was sent.", file=sys.stderr)
            return 2
        llm = make_llm()
    else:
        llm = None
        if a.publish:
            print("Refusing --publish in oracle mode: oracle numbers are not model results.", file=sys.stderr)
            return 2
    res = evaluation.run_evaluation(a.mode, _today(a.as_of), out / "work", llm,
                                    challenger_model=not a.no_challenger_model,
                                    wrong_met_per_pack=a.wrong_met_per_pack, spot_check_states=states,
                                    spot_check_exclusions=_spot_check_exclusions())
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    text = evaluation.render_report(res)
    (out / "EVALUATION.md").write_text(text, encoding="utf-8")
    print(f"Wrote {out / 'EVALUATION.md'} and results.json  (mode: {a.mode})")
    if a.publish:
        Path("docs/EVALUATION.md").write_text(text, encoding="utf-8")
        print("Published to docs/EVALUATION.md")
    return 0


def _cmd_show(a: argparse.Namespace) -> int:
    _summary(pipeline.load_state(a.state))
    return 0


def _summary(state: dict) -> None:
    g = state["gate"]
    print(f"\n{state['service_id']} {state['service_name']}  tier={state['tier']}  "
          f"rework cycles={state['rework_cycles']}")
    r = assurance.rollup(state)
    print(f"Roll-up: {r['overall']}  score {r['score']:.0%}  -> recommends {r['recommendation']}")
    print(f"Gate: {g['status']}  (open blocking: {len(g['open_blocking'])}, "
          f"open non-blocking: {len(g['open_non_blocking'])})")
    for f in state["findings"]:
        if f["status"] == "open":
            flag = "BLOCKING" if f["blocking"] else "non-blocking"
            print(f"  {f['id']} [{flag}] {f['ref']}: {f['title']} "
                  f"(owner: {f['owner']}, due {f['due_date']}) [draft, not sent]")
    print("Recommend-only: nothing has been approved, edited or sent.")


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(prog="readiness", description=__doc__)
    p.add_argument("--backend", choices=("api", "claude-code"),
                   help="api = pay-per-token API key (default); claude-code = your Claude subscription "
                        "via the local `claude` command. Also settable with READINESS_BACKEND.")
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("intake", help="recommend a risk tier (a human confirms it)")
    s.add_argument("pack")
    s.set_defaults(fn=_cmd_intake)

    s = sub.add_parser("review", help="review a pack at a human-confirmed tier")
    s.add_argument("pack")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--tier", choices=TIERS)
    g.add_argument("--accept-recommended-tier", action="store_true")
    s.add_argument("--as-of", help="review date, YYYY-MM-DD (default today)")
    s.add_argument("--out")
    s.add_argument("--local-rules", help="JSON file of your organisation's own approved rules (see docs/local-rules.md)")
    s.set_defaults(fn=_cmd_review)

    s = sub.add_parser("run-submission", help="run an outside tester's pack once, unmodified, and write the result to post")
    s.add_argument("pack", help="a folder of .md files or a .zip of them")
    s.add_argument("--out", required=True, help="a new folder for this run's results")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--tier", choices=TIERS, help="the risk tier you confirm")
    g.add_argument("--accept-recommended-tier", action="store_true", help="you confirm the tier intake recommends")
    s.add_argument("--expect-commit", help="refuse to run unless the tool is at this commit (the one named in the issue)")
    s.add_argument("--key-hash", help="the SHA-256 the tester posted for their sealed answer key (recorded in the result)")
    s.add_argument("--local-rules", help="optional local rules file (see docs/local-rules.md)")
    s.add_argument("--allow-modified-tool", action="store_true", help="run even if src/ has uncommitted changes (the result will say so)")
    s.add_argument("--no-challenger-model", action="store_true", help="Challenger code checks only")
    s.add_argument("--sample", type=int, default=5)
    s.add_argument("--as-of")
    s.add_argument("--yes", action="store_true", help="really run: this makes model calls that cost subscription use or money")
    s.set_defaults(fn=_cmd_run_submission)

    s = sub.add_parser("local-rules", help="tools for your organisation's local rules file")
    lr = s.add_subparsers(required=True)
    t = lr.add_parser("status", help="which local rules are due for re-confirmation (no pack, no model, no cost)")
    t.add_argument("file", help="the local rules JSON file")
    t.add_argument("--as-of", help="date to check against, YYYY-MM-DD (default today)")
    t.add_argument("--warn-days", type=int, default=localrules.DEFAULT_WARN_DAYS,
                   help=f"call a rule 'due soon' this many days before its review date (default {localrules.DEFAULT_WARN_DAYS})")
    t.add_argument("--fail-on", choices=("overdue", "due-soon"),
                   help="exit 1 when a rule is overdue (or, with due-soon, also coming due), for scheduled jobs")
    t.add_argument("--json", action="store_true", help="machine-readable output")
    t.set_defaults(fn=_cmd_local_rules_status)

    s = sub.add_parser("rework", help="re-review changed items after the onboarding team resubmits")
    s.add_argument("pack")
    s.add_argument("--state", required=True)
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_rework)

    s = sub.add_parser("show", help="print a saved review state")
    s.add_argument("state")
    s.set_defaults(fn=_cmd_show)

    s = sub.add_parser("decision-pack", help="draft the one-page approver view (md + html)")
    s.add_argument("state")
    s.add_argument("--as-of")
    s.add_argument("--out", help="output folder (default: next to the state file)")
    s.add_argument("--no-narrative", action="store_true", help="use a plain template, no model call")
    s.set_defaults(fn=_cmd_decision_pack)

    s = sub.add_parser("accept-risk", help="HUMAN: formally accept the risk behind an open finding")
    s.add_argument("state")
    s.add_argument("--finding", required=True, help="finding id, for example F-003")
    s.add_argument("--by", required=True, help="named person accepting the risk")
    s.add_argument("--rationale", required=True)
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_accept_risk)

    s = sub.add_parser("dismiss", help="HUMAN: record that an open finding is NOT an issue (a false alarm)")
    s.add_argument("state")
    s.add_argument("--finding", required=True, help="finding id, for example F-003")
    s.add_argument("--by", required=True, help="named person dismissing it")
    s.add_argument("--reason", required=True, help="why it is not an issue")
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_dismiss)

    s = sub.add_parser("decide", help="HUMAN: log the approver's decision")
    s.add_argument("state")
    s.add_argument("--decision", required=True, choices=pipeline.DECISIONS)
    s.add_argument("--by", required=True, help="approver's name")
    s.add_argument("--rationale", help="required if it differs from the recommendation")
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_decide)

    s = sub.add_parser("challenge", help="run the independent Assurance Challenger (reports to the human)")
    s.add_argument("state")
    s.add_argument("--no-model", action="store_true", help="code checks only")
    s.add_argument("--sample", type=int, default=5, help="criteria for the independent re-review")
    s.set_defaults(fn=_cmd_challenge)

    s = sub.add_parser("spot-check", help="HUMAN: record your hand-check of a 'met' item")
    s.add_argument("state")
    s.add_argument("--criterion", required=True)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--agree", dest="agree", action="store_true")
    g.add_argument("--disagree", dest="agree", action="store_false")
    s.add_argument("--by", required=True)
    s.add_argument("--note")
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_spot_check)

    s = sub.add_parser("spot-check-session", help="HUMAN: answer the spot-check sample interactively, one item at a time")
    s.add_argument("states", nargs="+", help="review.json files to check")
    s.add_argument("--by", required=True)
    s.add_argument("--n", type=int, default=5, help="items per review (the same deterministic sample as the decision pack)")
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_spot_check_session)

    s = sub.add_parser("evaluate", help="score the agents and the Challenger against the answer keys")
    s.add_argument("--mode", choices=("live", "oracle"), default="oracle")
    s.add_argument("--yes", action="store_true", help="confirm a live run (spends money)")
    s.add_argument("--out", default="runs/evaluation")
    s.add_argument("--as-of")
    s.add_argument("--no-challenger-model", action="store_true")
    s.add_argument("--wrong-met-per-pack", type=int, default=2)
    s.add_argument("--publish", action="store_true", help="live only: copy the report to docs/EVALUATION.md")
    s.set_defaults(fn=_cmd_evaluate)

    a = p.parse_args(argv)
    if a.backend:
        os.environ["READINESS_BACKEND"] = a.backend
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())

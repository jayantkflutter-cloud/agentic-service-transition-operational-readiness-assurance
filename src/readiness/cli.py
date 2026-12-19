"""Command line. Every command is read-and-draft only; the human runs it and decides."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import agents, assurance, decision, pipeline
from .criteria import TIERS
from .llm import AnthropicLLM
from .pack import PackReader


def _today(s: str | None) -> date:
    return date.fromisoformat(s) if s else date.today()


def _cmd_intake(a: argparse.Namespace) -> int:
    rec = agents.intake(PackReader(a.pack), AnthropicLLM())
    print(json.dumps(rec, indent=2))
    print("\nThis is a recommendation only. Confirm it with:  readiness review PACK --tier <tier>",
          file=sys.stderr)
    return 0


def _cmd_review(a: argparse.Namespace) -> int:
    llm = AnthropicLLM()
    pack = PackReader(a.pack)
    rec = None
    if a.tier:
        tier, by = a.tier, "human (--tier)"
    else:
        rec = agents.intake(pack, llm)
        tier, by = rec["tier"], "human (--accept-recommended-tier)"
        print(f"Intake recommends tier {tier}: {rec['rationale']}", file=sys.stderr)
    state = pipeline.run_review(a.pack, tier, llm, _today(a.as_of), by, rec)
    out = pipeline.save_state(state, a.out or Path("runs") / state["service_id"] / "review.json")
    _summary(state)
    print(f"State saved to {out}")
    return 0


def _cmd_rework(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    state = pipeline.rework(state, a.pack, AnthropicLLM(), _today(a.as_of))
    pipeline.save_state(state, a.state)
    _summary(state)
    return 0


def _cmd_decision_pack(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    llm = None if a.no_narrative else AnthropicLLM()
    d = decision.build(state, PackReader(state["pack"]), _today(a.as_of), llm)
    out = Path(a.out) if a.out else Path(a.state).parent
    out.mkdir(parents=True, exist_ok=True)
    (out / "decision-pack.md").write_text(decision.render_markdown(d), encoding="utf-8")
    (out / "decision-pack.html").write_text(decision.render_html(d), encoding="utf-8")
    print(f"Recommendation (computed by rules): {d['recommendation']}  [{d['overall']}]")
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


def _cmd_decide(a: argparse.Namespace) -> int:
    state = pipeline.load_state(a.state)
    pipeline.record_decision(state, a.decision, a.by, a.rationale or "", _today(a.as_of))
    pipeline.save_state(state, a.state)
    e = state["decisions"][-1]
    print(f"Logged: {e['decision']} by {e['by']} (recommended {e['recommended']}; "
          f"agrees={e['agrees_with_recommendation']})")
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
    p = argparse.ArgumentParser(prog="readiness", description=__doc__)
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
    s.set_defaults(fn=_cmd_review)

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

    s = sub.add_parser("decide", help="HUMAN: log the approver's decision")
    s.add_argument("state")
    s.add_argument("--decision", required=True, choices=pipeline.DECISIONS)
    s.add_argument("--by", required=True, help="approver's name")
    s.add_argument("--rationale", help="required if it differs from the recommendation")
    s.add_argument("--as-of")
    s.set_defaults(fn=_cmd_decide)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())

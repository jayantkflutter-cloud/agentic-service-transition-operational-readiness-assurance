"""Command line. Every command is read-and-draft only; the human runs it and decides."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import agents, pipeline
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


def _cmd_show(a: argparse.Namespace) -> int:
    _summary(pipeline.load_state(a.state))
    return 0


def _summary(state: dict) -> None:
    g = state["gate"]
    print(f"\n{state['service_id']} {state['service_name']}  tier={state['tier']}  "
          f"rework cycles={state['rework_cycles']}")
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

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())

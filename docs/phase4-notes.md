# Phase 4 notes: assurance and decision pack

Code: `assurance.py` (tracker), `decision.py` (approver view), plus `accept_risk` and `record_decision` in `pipeline.py`.

## What exists

| Plan item | Where | How |
|---|---|---|
| Roll-up score | `assurance.rollup` | Criterion -> area -> overall, using the rules in `criteria-hierarchy.md`. Pure code. |
| Readiness trend | `assurance.record_snapshot` / `trend` | A snapshot after every review, rework, risk acceptance. Shown as a table in the pack. |
| Evidence freshness | `assurance.freshness` | Document dates versus the last change date; undated documents are flagged too. |
| Ageing | `assurance.ageing` | Open findings with age in days and an overdue flag. |
| One-page approver view | `decision.build`, `render_markdown`, `render_html` | `readiness decision-pack STATE` writes `decision-pack.md` and `.html`. |

## Decisions worth knowing

- **The recommendation is computed by rules, not by a model.** Not ready -> defer; Conditional -> conditional-go; Ready to Operate -> go-live. The decision-pack agent only drafts a summary, key risks and questions. Its prompt says it cannot change the recommendation, and the pack states the rule-derived result above the narrative. `--no-narrative` skips the model entirely.
- **A pack that is not review-complete is still rendered, but marked DRAFT.** The plan says the human sees only fully reviewed packs, yet a failing pack's expected outcome is defer. Compromise: a pack with open blocking findings is labelled "review not complete, send findings back" so it routes rework instead of looking decision-ready. Revisit if you would rather block it entirely.
- **Two actions are human-only CLI commands**: `accept-risk` (needs a named person and a rationale) and `decide` (needs the approver's name; a decision that differs from the recommendation needs a rationale and is flagged). No agent code path calls either.
- **A missing finding cannot hide a gap.** An unmet criterion with no open finding is scored at its default severity.
- **Untrusted text stays inside tags.** Evidence quotes in the narrative prompt are wrapped in `<evidence>`; the HTML view escapes every value.
- **Spot-check sample**: up to 5 `met` items, picked deterministically per service and cycle, with ticks for the approver. Recording the approver's agreement rate comes with the phase 5 evaluation.

## Known gaps

- One flaw can show as two open items (for example `TBD` raises both `MON-03` and `XDOC-02`), so the open-items table can overstate the count. A "related to" link between a cross-check finding and its criterion would fix it.
- The independent challenge line reads "not run": the Assurance Challenger arrives in phase 5.
- Still unrun against the live model. Prompt version `p4-1`.

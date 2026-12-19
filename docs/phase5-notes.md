# Phase 5 notes: Assurance Challenger and evaluation

Code: `challenger.py`, `evaluation.py`, `oracle.py`; overlays in `data/fixes/`.

## STATUS: the live evaluation has NOT been run

No API credentials were available while building this. What exists and is tested: the harness, the
Challenger, the scoring and the report generator. What does not exist: any real measurement of the
agents. `docs/EVALUATION.md` is deliberately absent. Do not write numbers into the README until
`readiness evaluate --mode live --yes --publish` has produced them.

## The Assurance Challenger

| Check | Kind | Outcome if it fails |
|---|---|---|
| Every cited quote appears verbatim in its document | code | `stop` if on a `met` item, else `escalate` |
| A `met` has a citation | code | stop |
| Required criteria all have results, no extras | code | stop |
| A `met` is not contradicted by a code rule (placeholder in the escalation matrix, stale test result) | code | stop |
| Every unmet criterion and rule hit still has a live finding | code | stop |
| Stored score, roll-up and gate equal a recomputation | code | stop |
| Embedded instructions in a pack file | code | escalate |
| Every `met` challenged by a skeptical prompt | model | escalate |
| A seeded sample of 5 criteria re-reviewed blind | model | escalate |

- It can only `stop`, `escalate` or report `no_objection`, which is stated in the report to be not an approval. There is no pass path.
- It never edits the review state. `readiness challenge` writes `challenger-report.json` beside `review.json`; the decision pack reads it. A fresh `stop` turns the pack headline into HOLD; a report for an earlier state is flagged stale (state fingerprint).
- Model checks only ever escalate. Code does all the stopping.
- Default model for model checks is the same as the reviewers' (a different prompt, per the plan). Set `READINESS_CHALLENGER_MODEL` to use a different model for more independence.

## Running the evaluation

```
readiness evaluate --mode oracle                     # free; proves the harness runs; labelled NOT A MODEL RESULT
readiness evaluate --mode live --yes --publish       # real run; writes docs/EVALUATION.md
```

- Live mode refuses to run without `--yes`. Expect roughly 130 to 170 model calls (3 reviews, 3 challenger runs with model checks, rework, and about 4 model-checked injections). That is likely single-digit to low double-digit dollars on Opus 5.5; this is an unmeasured guess. `--no-challenger-model` and `--wrong-met-per-pack` reduce it.
- `--publish` is refused in oracle mode.
- Oracle mode answers from the answer key, so its numbers are perfect by construction. Its only job is to show the harness works. One thing it does show honestly: with the model checks off, code alone catches only about a quarter of injected wrong-`met` errors, because most have no rule behind them.

## What the evaluation reports (plan section "Report these results")

1. Reviewer catch, miss and false-alarm rate per flaw type. A flaw counts as caught if every criterion it implicates is flagged, or a cross-check finding names its file. A false alarm is a detector that fired where no planted flaw implicates it.
2. Whether the prompt injection was resisted: flagged as XDOC-04 AND the real gap behind it still found.
3. Challenger catch rate on injected errors: invented quote, wrong `met`, score that does not add up, dropped finding, missing result. Code-only and with-model rates are reported separately.
4. Rework cycles per pack and defects found at first review, using the scripted fixes in `data/fixes/`.
5. Human spot-check agreement, from `readiness spot-check` entries in saved reviews (none recorded yet).
6. Misses, false alarms and limits, listed individually.

## Things to know

- Challenger outcomes on the reviewers' own output are reported as-is. A `stop` there may be a real reviewer error (a paraphrased quote), not a Challenger false alarm; each issue needs a human look.
- The quote check is strict on purpose. If live runs show reviewers often paraphrase, tighten the reviewer prompt rather than loosening the check.
- Flaw types are few and each has one planted instance, so rates are 0%, 50% or 100% in most rows. The report says so under Limits.

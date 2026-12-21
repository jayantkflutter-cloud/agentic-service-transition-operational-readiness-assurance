# Local rules

The 23 built-in criteria are generic. Most "we should have caught that" blockers are not:
they are rules an organisation learned from its own incidents, such as "no launch without a
database administrator on call the first weekend" or "a rollback must be tested on a copy of
real data, not just described". Local rules let an organisation add those, so the agents
check them alongside the built-in criteria.

Idea suggested in a comment on the project's LinkedIn post. It targets the kind of miss the
harder test pack exposed: a rule that exists in an organisation's incident history but not
in a generic checklist.

## Use

```
readiness review PACK --tier Medium --local-rules my-rules.json
```

A worked example is `templates/local-rules-example.json` (invented organisation, invented
incident references). The file is JSON: `version`, `organisation`, and a list of `rules`.
Each rule needs:

| Field | Meaning |
|---|---|
| `id` | `LOC-01` to `LOC-99`. Built-in ids cannot be used. |
| `text` | The requirement, one plain line, at most 300 characters. |
| `evidence` | What good evidence looks like, one line, at most 200. |
| `area` | One of the eight built-in areas, so it rolls up with them. |
| `min_tier` | Lowest tier it applies at (default Low). |
| `blocking` | `true` or `false`. No default: someone has to decide. |
| `source` | The incident or review it came from, for example `PIR-2026-014`. |
| `approved_by`, `approver_role`, `approved_date` | A named person, their role and the date. |

## What a local rule cannot do

- **Relax anything.** It only adds a requirement. Ids are `LOC-nn`, so it cannot replace or
  switch off a built-in criterion, and a pack is never judged against fewer rules.
- **Be approved by the person being judged.** The approver must differ from the name on the
  pack's "Submitted by" line. If the pack names no submitter, the file is refused.
  Approval should come from someone independent of the launch, such as problem
  management or the change authority. The code can only compare names; whether the
  approver really is independent is a human control.
- **Skip the evidence rule.** It is judged like any criterion: "met" needs a quoted line.
- **Change quietly.** The rules are frozen into the review state with a SHA-256 hash.
  Rework uses that snapshot, not the file, so editing the file mid-review changes nothing.
  To change the rules, start a new review. The Assurance Challenger re-checks the hash, the
  `LOC-` ids, the approver and the approval date in code, and stops the pack if any fail.
- **Carry instructions.** Text is one line of plain text: no control characters, angle
  brackets, backticks or braces. Unknown keys are refused. At most 20 rules per file.
- **Be set by the model.** Whether a failed rule blocks is decided by the file, in code.

A refused file means no review runs and no model call is made. The error lists every problem.

## Where it shows up

The decision pack gets a "Local rules applied" section: each rule, its result, its source,
who approved it and when, and the file's hash. A failed local rule produces a finding
labelled with its source, so the approver sees where the rule came from.

## Limits

- It checks that approval is recorded and independent by name. It cannot tell whether the
  rule is a good one, or whether the named approver really approved it. Treat the rules file
  like any controlled document.
- A badly worded rule produces unreliable judgements. Local rules are judged by the same
  model as the built-in ones, so the same limits apply (see `docs/EVALUATION.md`).
- Rules are static text. They do not learn from new incidents on their own.
- Each rule costs one more criterion in a reviewer call, so a large rule set makes reviews
  slower. The cap is 20.
- Built-in evaluation numbers do not cover local rules. Only the live check below does.

## Live check (one run, one pack)

Prediction, written before the run: on SVC-002 (Medium tier) with the example file, LOC-01
(rollback tested on a copy of real production data) comes back not met or no evidence,
about 75% confident, because the rollback test says "restore from snapshot" without saying
which data was used; LOC-03 (every supplier has a named contact) comes back not met, about
85% confident, because the scanner vendor row says TBD; LOC-02 does not apply at Medium.

Result: (to be filled in after the run)

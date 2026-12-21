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
| `review_by` | When the rule must next be re-confirmed. After `approved_date`, and at most 366 days after it. Required. |

## What a local rule cannot do

- **Relax anything.** It only adds a requirement. Ids are `LOC-nn`, so it cannot replace or
  switch off a built-in criterion, and a pack is never judged against fewer rules.
- **Be approved by the person being judged.** The approver must differ from the name on the
  pack's "Submitted by" line. If the pack names no submitter, the file is refused.
  Approval should come from someone independent of the launch, such as problem
  management or the change authority. The code can only compare names; whether the
  approver really is independent is a human control.
- **Go stale.** Every rule has a review date at most a year after approval, because rules born from
  an incident tend to outlive the system that caused them. A rule past its date is **still applied**
  (dropping it would quietly relax a requirement), but the Assurance Challenger escalates it, the
  decision pack marks it "REVIEW OVERDUE", and the CLI warns. Re-confirming means a new approval:
  update `approved_by`, `approved_date` and `review_by`. A review date pushed out past a year, even
  with the hash recomputed, makes the Challenger stop the pack. Suggested by an outside commenter.
- **Skip the evidence rule.** It is judged like any criterion: "met" needs a quoted line.
- **Change quietly.** The rules are frozen into the review state with a SHA-256 hash.
  Rework uses that snapshot, not the file, so editing the file mid-review changes nothing.
  To change the rules, start a new review. The Assurance Challenger re-checks the hash, the
  `LOC-` ids, the approver and the approval date in code, and stops the pack if any fail.
- **Carry instructions.** Text is one line of plain text: no control characters, angle
  brackets, backticks or braces. Unknown keys are refused. At most 20 rules per file.
- **Be set by the model.** Whether a failed rule blocks is decided by the file, in code.

A refused file means no review runs and no model call is made. The error lists every problem.

## Keeping rules current

```
readiness local-rules status my-rules.json
readiness local-rules status my-rules.json --fail-on overdue
```

`status` reads the file on its own (no pack, no model, no cost) and lists each rule with its
review date, the days left and a status: `ok`, `DUE SOON` (within 60 days, change it with
`--warn-days`) or `OVERDUE`. Add `--json` for a machine-readable version.

Exit codes, for a scheduled job: 0 normally; 2 if the file is refused; and with `--fail-on` set,
1 when a rule is overdue (`--fail-on overdue`) or overdue or coming due (`--fail-on due-soon`).
Run it from whatever scheduler you already use (cron, Task Scheduler, a CI schedule) and send a
non-zero exit to the rules owner as an alert. The window is also checked on every review, which
warns about rules coming due, and the Challenger escalates any that are overdue.

Suggested routine: name one owner for the file, run `status --fail-on due-soon` weekly, and put
the annual re-confirmation into a cadence you already have (problem management or the change
board). Re-confirming is a new approval: update `approved_by`, `approved_date` and `review_by`,
and keep the file in version control so each change is visible.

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
- A review date only works if someone acts on it. `status` can be scheduled to alert the owner,
  but the code cannot make anyone re-confirm a rule, and anyone with write access to the file
  can move `review_by` forward without a real review (one year at a time). Version history of
  the file is the audit trail. `status` also checks only that the file is well formed, not that a
  rule is still a good one.
- The live check below ran before review dates existed, so that run's snapshot has none.
- Each rule costs one more criterion in a reviewer call, so a large rule set makes reviews
  slower. The cap is 20.
- Built-in evaluation numbers do not cover local rules. Only the live check below does.

## Live check (one run, one pack)

Prediction, written before the run: on SVC-002 (Medium tier) with the example file, LOC-01
(rollback tested on a copy of real production data) comes back not met or no evidence,
about 75% confident, because the rollback test says "restore from snapshot" without saying
which data was used; LOC-03 (every supplier has a named contact) comes back not met, about
85% confident, because the scanner vendor row says TBD; LOC-02 does not apply at Medium.

Result (claude-sonnet-5-5 through Claude Code, one run, 2026-12-19): both predictions held.

- LOC-01: not met. The model said the test result "does not name the data set used" and
  quoted the "Restore HAT-DB from snapshot" row. It also said the service is pre-production,
  which is a weak reason; the conclusion is right, the reasoning is partly beside the point.
  Finding F-002 is blocking and labelled PIR-EXAMPLE-001.
- LOC-03: not met, quoting the `| 3 | Scanner gateway vendor | TBD | TBD |` row. Finding F-004
  is non-blocking and labelled PIR-EXAMPLE-003.
- LOC-02: not applied (High tier only), as designed.
- Effect on the outcome: SVC-002 without local rules is conditional-go. With the example
  rules the blocking LOC-01 makes it defer. That is the feature working as designed, and also
  shows a local rule can change a go/no-go outcome, so approval of the rules matters.
- The Challenger's code checks found no issues on the real result, and the decision pack
  shows the rules with their source and approver.

How much this proves: very little. It is one run on a pack I wrote, and I picked that pack
because I already knew it had a TBD vendor row (the built-in MON-03 and XDOC-02 also flagged
it, so LOC-03 duplicated an existing finding). It shows the plumbing works end to end with a
real model and that the model can apply a plainly worded local rule to quoted evidence. It
does not show how well rules written by someone else would be judged, how often a model
misreads a vague rule, or whether local rules would catch real incident-derived gaps. The
way to test that is the same as for the rest of the project: an outside tester writes a pack
and a rule, and the result is published whichever way it goes.

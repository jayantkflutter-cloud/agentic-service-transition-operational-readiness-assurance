# Phase 3 notes: core agents

Code is in `src/readiness/`. Run tests with `pytest` (no API key needed; a scripted fake model stands in).

## What exists

| Plan item | Where | How |
|---|---|---|
| Intake and tiering | `agents.intake` | Reads only `00-submission.md`; recommends a tier with citations. A human confirms via `--tier` or `--accept-recommended-tier`. |
| Evidence reviewers (one per area) | `agents.review_area` | One model call per area. The required criteria come from `criteria.py`, never from the model. |
| Cross-checker | `agents.cross_check` + `rules.py` | Model pass plus deterministic scans (placeholders, embedded instructions, stale dates). Each finding records `source`: `rule`, `model` or `rule+model`. |
| Gaps and rework | `agents.draft_findings`, `pipeline.rework` | Drafts findings (owner, due date, blocking flag). Rework re-reviews only criteria with open findings or citing changed files. |

## Decisions worth knowing

- **Blocking flags and due dates are set in code**, from the criteria table and the submission's decision date. The model only drafts wording and suggests an owner.
- **A `met` without a valid citation is rejected in code** and recorded as `no_evidence` with a note. Whether a quote is actually verbatim is deliberately NOT checked here: that is the Assurance Challenger's job in phase 5, so the orchestrator never marks its own homework.
- **Document text is always inside `<document>` or `<evidence>` tags** and every system prompt says it is data. A test fails if injected text appears outside a tag in any prompt.
- **The review-complete gate** reports `rework_required` while any blocking finding is open. It makes no go-live decision; phase 4 builds the decision pack.
- **Humans own risk acceptance.** Rework never changes a finding a human has set to `risk_accepted`.
- **The API wrapper has no tools.** Model calls return JSON only; nothing can approve, edit or send.

## Not yet verified

- Nothing has been run against the live API (no key yet). `llm.py` is unit-tested with a stub client only.
- `READINESS_REFUSAL_FALLBACK=1` (default) sends the server-side fallback beta. If the API rejects it, set it to `0`.
- Prompts are a first draft (`PROMPT_VERSION = "p3-1"`); the phase 5 evaluation is what measures them.

## Known gaps to revisit

- A single flaw can raise two findings (for example a `TBD` raises both `MON-03` and `XDOC-02`). Left separate for now; the evaluation should count flaws, not findings.
- Rework matches findings by `ref`; if a document is renamed, its old findings close and new ones open.

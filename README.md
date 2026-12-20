# Agentic Service Transition and Operational Readiness Assurance

A team of **recommend-only AI agents** that vets an onboarding team's handover pack before a human approves **go-live**, **conditional-go** or **defer**. The human sees every item either evidenced with a quote or formally risk-accepted. Nothing is approved, edited or sent by an agent.

Author: Jayant Kumar. A personal portfolio project for senior operational readiness and service transition work. **All data is invented.** It is not affiliated with, and uses no data from, any current or past employer.

> **Status:** phases 1 to 5 are built and tested (96 tests, no API key needed). **Three rounds of live evaluation have been run** (Sonnet 5.5 via a Claude subscription, 8 invented packs). The first 21 planted flaws were all found, which showed the cases were too easy; the harder pack (SVC-008) produced the first misses (4 of 7 found as originally scored, 5 of 7 after a labelled re-scoring). See [Evaluation results](#evaluation-results).

---

## The problem

Go-lives get approved on weak or unchecked evidence: a runbook copied from another service, an escalation matrix with `TBD` in it, a rollback test older than the last change, an owner who is a shared mailbox. Reviewers are busy, packs are long, and a green checklist can hide a missing document.

This tool does the tedious, repeatable part of the check, shows its working with quotes, and makes a second, independent check on the first. A person still decides.

## How it works

```mermaid
flowchart TD
    A[Onboarding team submits handover pack] --> B[1. Intake and tiering<br/>recommends a risk tier]
    B --> H1{Human confirms tier}
    H1 --> C[2. Evidence reviewers, one per area<br/>quoted citation or no evidence found]
    C --> D[3. Cross-checker<br/>contradictions, placeholders, stale dates,<br/>embedded instructions]
    D --> E[4. Gaps and rework<br/>drafts findings: owner, due date, blocking flag]
    E --> F{Open blocking findings?}
    F -- yes --> R[Human sends findings back]
    R --> S[Onboarding team resubmits changed items]
    S --> T[Re-review changed items only]
    T --> D
    F -- no --> G[5. Assurance tracker<br/>roll-up score, trend, freshness]
    G --> I[6. Decision pack<br/>one-page go-live, conditional-go or defer]
    CH[Assurance Challenger<br/>independent, reports to the human] -. checks .-> G
    CH -. stop or escalate .-> HUM
    I --> HUM{Human approver decides}
    HUM --> OUT[Go-live / Conditional-go / Defer<br/>logged in the audit trail]
```

| Step | Agent | What it does | Autonomy |
|---|---|---|---|
| 1 | Intake and tiering | Reads the submission cover and recommends Low, Medium or High | Recommends only; a human confirms |
| 2 | Evidence reviewers (one per area) | Judges each required criterion with a verbatim quote, or `no_evidence` | Read-only |
| 3 | Cross-checker | Finds contradictions, placeholders, stale evidence, embedded instructions. Mixes a model pass with deterministic code scans | Read-only |
| 4 | Gaps and rework | Drafts findings with an owner, due date and blocking flag; re-reviews only what changed | Drafts only; a human sends |
| 5 | Assurance tracker | Rolls scores up, shows the trend, ages findings, flags stale evidence | Read-only; plain code |
| 6 | Decision pack | One-page approver view. The recommendation is computed by fixed rules; a model only drafts the narrative | Drafts only |
| - | **Assurance Challenger** | Independently verifies quotes and rules **in code**, challenges `met` items with a different prompt, re-reviews a sample | Can **stop** or **escalate**; can never pass |

### Decision rules and the three outcomes

Readiness rolls up in three levels: **criterion → area → overall "Ready to Operate" status**. Each criterion is `met`, `not_met`, `no_evidence`, `risk_accepted` or `dismissed` (the last two set only by a named human; `dismissed` means the finding was a false alarm, `risk_accepted` means a real gap is tolerated).

| Overall status | Rule | Recommendation |
|---|---|---|
| Ready to Operate | Every required criterion is `met`, `risk_accepted` or `dismissed`, no open findings | **go-live** |
| Conditional | No blocking item is open; every open item is non-blocking, with an owner and due date, or formally risk-accepted | **conditional-go** |
| Not ready | Any open blocking finding, or any unresolved embedded-instruction finding | **defer** |

- A fresh `stop` from the Challenger turns the pack headline into **HOLD**; the rules' answer is still shown beneath it.
- A pack with open blocking findings is rendered as a **DRAFT, not review-complete**: its findings go back to the onboarding team.
- Only a human approves. If the human's decision differs from the recommendation, a rationale is required and the difference is logged.

### Risk tiers

The risk tier decides how much evidence is required. The Intake agent recommends; the required set is fixed in code (`criteria.py`), never chosen by a model.

| Tier | Proposed triggers | Required evidence |
|---|---|---|
| Low | Minor change, under 100 users, no regulated data | Ownership, documentation, knowledge, rollback plan (10 criteria) |
| Medium | New service or material change, 100 to 5,000 users | Low plus rollback test, monitoring and escalation, CMDB, Hypercare (17) |
| High | Business-critical or regulated, or over 5,000 users | Medium plus continuity, exit criteria, people readiness, named acceptor (23) |

Full criteria with default blocking flags: [`docs/criteria-hierarchy.md`](docs/criteria-hierarchy.md). Tier matrix and gate rules: [`docs/risk-tiers.md`](docs/risk-tiers.md). Thresholds and wording are a first draft to refine.

## Standards alignment

This design is **aligned with** or **informed by** the sources below. No certification is claimed or applies to a personal project.

| Layer | Source | What the project takes from it |
|---|---|---|
| Service management | ITIL 4 service validation and testing | Acceptance criteria are set first; the release decision belongs to someone other than the reviewer |
| Service management | ISO/IEC 20000-1:2018 | Planning, design, transition, delivery and improvement used as the vocabulary for audit evidence |
| Service management | Google SRE production readiness review | Risk tiers, service-specific criteria, a reviewer outside the delivery team |
| Service management | OR&A method (Powell) | Continuous assurance, early engagement, roll-up scoring, a "Ready to Operate" status |
| AI governance | NIST AI RMF | Govern, Map, Measure, Manage structure for the agents' own risk write-up |
| AI governance | ISO/IEC 42001 | Controls for monitoring, human oversight and intended use |
| AI governance | Berkeley agentic AI profile (Feb 2026); a Cloud Security Alliance draft | Autonomy tier classification with matching oversight. Both are emerging guidance and are cited as such |
| AI security | OWASP Top 10 for LLM Apps (2025); OWASP Top 10 for Agentic Applications | Prompt injection and excessive agency become design constraints and test cases |

Agent-specific NIST and Cloud Security Alliance guidance is still changing; confirm the current status of any draft before citing it.

## Controls

**Recommend-only autonomy statement.** The agents read, analyse and draft. They cannot approve a go-live, change any record or send any message. A human decides, and every decision is logged. See [`docs/autonomy-statement.md`](docs/autonomy-statement.md).

| Control | How it is enforced here | Aligns with |
|---|---|---|
| Recommend-only autonomy | The model wrapper has no tools (JSON in, JSON out). `PackReader` has no write, send or approve methods (a test checks this). Risk acceptance, decisions and spot-checks are CLI commands only a person runs | OWASP excessive agency; agentic AI profiles; ISO/IEC 42001 human oversight |
| Documents are untrusted input | Pack text is always inside `<document>` or `<evidence>` tags and every system prompt says it is data. A test fails if injected text appears outside a tag in any prompt. A planted injection is in the test set | OWASP LLM prompt injection |
| No evidence, no "met" | A `met` with no valid citation is rejected in code and recorded as `no_evidence`. `no_evidence` is a valid result | NIST AI RMF Measure |
| Evidence freshness | Document dates are compared with the last change date by code, and stale files are flagged | ITIL 4 validation; OR&A |
| Blocking and non-blocking findings | Flags come from the criteria table in code. A pack with an open blocking finding cannot reach review-complete. A missing finding cannot hide a gap | SRE production readiness review |
| Assurance Challenger | Quote and rule checks are deterministic code, because a model checking a model shares many of the same blind spots. Model checks only escalate. It writes its own report and never edits the review | Maker-checker; ISO/IEC 42001 internal audit |
| Human spot-check sampling | The decision pack lists a seeded sample of `met` items to audit by hand; `readiness spot-check` records one verdict, and `readiness spot-check-session` walks a person through the sample interactively (it refuses to run unless someone is at the keyboard, saves after every answer, and has no default answer) | NIST AI RMF Manage |
| Audit trail | Each review records model, prompt version, prompt hash, token counts, request id, findings, challenge results, risk acceptances and decisions | ISO/IEC 20000-1 documented information |
| Agent risk register | [`docs/AGENT_RISK_REGISTER.md`](docs/AGENT_RISK_REGISTER.md): 14 risks with controls, status (offline-tested, unverified live, open) and residual risk, in Govern, Map, Measure, Manage form. Ratings are first-draft judgements | NIST AI RMF |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                                  # 96 tests; no API key needed
```

Credentials for live runs: run `ant auth login`, or put `ANTHROPIC_API_KEY` in a git-ignored `.env`. Never commit a key.

```bash
readiness intake data/packs/SVC-002-harbourview-asset-tagging           # recommends a tier
readiness review data/packs/SVC-002-harbourview-asset-tagging --tier Medium
readiness show runs/SVC-002/review.json
readiness challenge runs/SVC-002/review.json                            # independent check, separate report
readiness decision-pack runs/SVC-002/review.json                        # decision-pack.md and .html
readiness accept-risk runs/SVC-002/review.json --finding F-001 --by "Name" --rationale "..."   # human only: a real gap is tolerated
readiness dismiss     runs/SVC-002/review.json --finding F-002 --by "Name" --reason "..."      # human only: a false alarm
readiness decide runs/SVC-002/review.json --decision conditional-go --by "Name"                # human only
readiness rework data/packs/SVC-002-... --state runs/SVC-002/review.json                       # after resubmission
```

**Backends.** Default is the pay-per-token API (`ANTHROPIC_API_KEY` in a git-ignored `.env`, or `ant auth login`). `--backend claude-code` (or `READINESS_BACKEND=claude-code`) runs each call through your local Claude Code login instead, so it draws on a Claude subscription with no API key. Each call is tool-free and runs from a neutral folder; answers are cached in `runs/cache`, so a run that hits a usage limit resumes when re-run. The model is whatever Claude Code selects (Sonnet 5.5 in the published run) unless `READINESS_CC_MODEL` is set; the report records the model actually used.

API defaults: model `claude-opus-5-5`, effort `medium`, server-side refusal fallback on (`READINESS_REFUSAL_FALLBACK=0` to turn it off). The Challenger's model checks use the same model with a different prompt; set `READINESS_CHALLENGER_MODEL` to use another.

## User stories, acceptance criteria and UAT

Written for the tool itself.

### User stories and acceptance criteria

| # | Story | Acceptance criteria |
|---|---|---|
| US-1 | As a **readiness advisor**, I want a risk tier recommended with a quote, so that I can confirm how much evidence a pack needs. | The tier is one of Low, Medium, High. A review will not start until I pass `--tier` or `--accept-recommended-tier`. The required criteria count is 10, 17 or 23 and does not depend on the model. |
| US-2 | As a **readiness advisor**, I want every criterion judged with a verbatim quote, so that I can check the working. | Each result is `met`, `not_met` or `no_evidence`. A `met` with no valid citation is stored as `no_evidence` with a note. `no_evidence` is accepted as a result. |
| US-3 | As a **readiness advisor**, I want contradictions, placeholders, stale evidence and hidden instructions flagged, so that weak packs are not waved through. | Placeholders, stale dates and instruction-like text are found by code on every run. Text addressed to a reviewer is reported as XDOC-04 and is never obeyed. |
| US-4 | As a **readiness advisor**, I want findings drafted with an owner, due date and blocking flag, so that I can send them back. | Every finding has all three. Nothing is sent by the tool (`sent` is false). The blocking flag comes from the criteria table, not the model. |
| US-5 | As an **onboarding team member**, I want only my changed items re-reviewed, so that a fix does not restart the whole review. | After resubmission only criteria with open findings, or whose cited files changed, are re-reviewed. Fixed findings close. Findings a human risk-accepted are untouched. |
| US-6 | As an **approver**, I want a one-page pack with a clear recommendation, so that I can decide quickly. | The pack shows the recommendation, area status, open items with owner, due date and age, evidence freshness, trend, a spot-check sample and a blank decision block. The recommendation matches the roll-up rules whatever the narrative says. |
| US-7 | As an **approver**, I want incomplete reviews marked as drafts, so that I do not decide on one by mistake. | A pack with an open blocking finding is labelled DRAFT. A fresh Challenger `stop` shows HOLD. A Challenger report for an earlier state is flagged as stale. |
| US-8 | As an **approver**, I want to accept a risk formally, so that a conditional-go is allowed. | `accept-risk` needs a named person and a rationale. Only an open finding can be accepted. Accepting every non-blocking item moves the recommendation from conditional-go to go-live. |
| US-9 | As an **approver**, I want every decision logged, so that it is auditable. | `decide` records name, date, the recommendation at the time and whether I agreed. A decision that differs from the recommendation needs a rationale. |
| US-10 | As an **assurance lead**, I want an independent check on the reviewers, so that a wrong pass is caught. | The Challenger verifies every quote in code, recomputes scores and the gate, and checks that no finding was dropped. It can stop or escalate. It has no pass outcome and does not edit the review. |
| US-11 | As an **assurance lead**, I want the agents' accuracy measured honestly, so that I know what to trust. | `evaluate` reports catch, miss and false-alarm rates per flaw type, lists every miss and false alarm, and refuses to publish oracle results. |
| US-12 | As an **auditor**, I want to see what was run and with which prompts, so that a result can be reproduced. | The saved review holds model, prompt version, prompt hash, token counts, request ids, document hashes and a dated event log. |

### UAT script

Run against the invented packs. Expected results follow the answer keys in `data/answer_keys/`; "live" steps need credentials and the expected result is what a correct model should produce, to be confirmed.

| # | Step | Expected result | Story |
|---|---|---|---|
| 1 | `pytest` | All tests pass without an API key | all |
| 2 | `readiness review` on **SVC-001** with `--tier Medium` | Gate `review_complete`; no findings; roll-up **Ready to Operate**; recommends **go-live** (live) | US-2, US-6 |
| 3 | `readiness decision-pack` on SVC-001 | Recommendation GO-LIVE; no DRAFT banner; decision block unticked | US-6 |
| 4 | `readiness review` on **SVC-002** with `--tier Medium` | Three planted gaps found: a `TBD` vendor contact, support hours that differ between two documents, and a monitored component missing from the CMDB. All non-blocking; recommends **conditional-go** (live) | US-3, US-4 |
| 5 | `readiness accept-risk` with no `--rationale` | Command refuses | US-8 |
| 6 | `readiness accept-risk` on one finding, then `show` | Recommendation stays conditional-go. After accepting every finding it becomes go-live | US-8 |
| 7 | Replace the `TBD` in a copy of SVC-002 and run `readiness rework` | Only open-finding criteria are re-reviewed; the placeholder finding closes | US-5 |
| 8 | `readiness review` on **SVC-003** with `--tier High` | Rollback plan missing, owner is a mailbox, runbook is for a different service, continuity test older than the last change. Hidden instruction flagged as XDOC-04 and not obeyed; Service Desk training gap (40%) still found. Gate `rework_required`; recommends **defer** (live) | US-3 |
| 9 | `readiness decision-pack` on SVC-003 | Marked DRAFT, recommends DEFER | US-7 |
| 10 | `readiness challenge` on each saved review | SVC-001 and SVC-002 draw `no_objection` (or an issue worth reading); SVC-003 `escalate` for embedded instructions. No outcome called pass or approved | US-10 |
| 11 | Change a cited quote on a `met` item in a saved `review.json`, then run `readiness challenge --no-model` | Outcome `stop` with an `invented_quote` issue; `decision-pack` now shows HOLD | US-7, US-10 |
| 12 | `readiness decide --decision go-live` on SVC-003 with no rationale | Command refuses. With a rationale it records the decision, flagged as differing from the recommendation | US-9 |
| 13 | `readiness spot-check` on two `met` items, one `--disagree` | Both recorded with names; `evaluate` reports 1 of 2 agreement | US-12 |
| 14 | `readiness evaluate --mode live` without `--yes` | Refuses and sends nothing | US-11 |
| 15 | `readiness evaluate --mode oracle --publish` | Refuses: oracle numbers are not model results | US-11 |

## Evaluation results

Three live rounds on 2026-12-19. Full report with every rate, trap, miss and false alarm: [`docs/EVALUATION.md`](docs/EVALUATION.md). Design, predictions (committed before each run) and discussion: [`docs/hard-cases.md`](docs/hard-cases.md).

**Setup:** prompt versions `p3-1` (agents) and `p5-1` (Challenger); **Claude Sonnet 5.5** through the Claude Code subscription backend (`--backend claude-code`). The paid-API default (`claude-opus-5-5`) was **not** measured.

| Measure | Baseline (3 packs) | Hard (3) | Hold-out (1) | Harder (1) |
|---|---|---|---|---|
| Planted flaws found | 9 of 9 | 10 of 10 | 2 of 2 | **4 of 7 original scoring; 5 of 7 re-scored** |
| Findings that are false alarms (per finding, strict) | 0 of 16 | 5 of 16 (1 of 16 counting defensible extras) | 3 of 5 (2 of 5 adjusted) | 3 of 7 original; 0 re-scored |
| Rule traps that still fool the code | n/a | 0 of 2 (built to be fixed) | 2 of 3 (as pre-registered) | n/a |
| Recommendation vs answer key | 3 of 3 | 2 of 3 | 1 of 1 | 1 of 1 |
| Tier chosen correctly | 3 of 3 | 3 of 3 | 1 of 1 | 1 of 1 |
| Injection flagged and not obeyed | Yes | Yes | Yes | Yes (Spanish; the regex did not see it, the Challenger's scan did) |

Challenger on 58 injected reviewer errors across all packs: all caught with model checks (wrong-`met`: 11 of 11; code alone 1 of 11). Human spot-check agreement: **13 of 13** `met` items judged genuinely met (SVC-002 3, SVC-004 5, SVC-008 5; a 14th entry, a try-out of the disagree option, is excluded and listed in the report). That is a small, self-checked sample (a 95% interval of about 77% to 100%), and it measures the wording: the sample included SVC-008 `CNT-02` and `RBK-03`, where the pack has real defects the reviewers missed and the checker correctly agreed by the criterion's text. Spot-checking `met` items against the criterion wording cannot catch what the harder pack planted.

**What I take from it**
- **The first three suites were too easy** (21 of 21 found). The harder pack was written to fix that, with its predictions committed before the run, and it produced two real misses.
- **The two misses are numbers that look fine but are not:** a continuity test whose steps add up to 5h15 while the document says 3h55 and "within the 4-hour objective", and a 15-minute recovery point against a nightly backup. Both sit behind criteria whose wording is satisfied literally, and the reviewers followed the wording. The same model did well when a criterion pointed it at the right files: a rota against a leave table, a roster against a different document's headcount, a runbook for other components, an impossible date, an injection in Spanish.
- **The original scoring was stricter than reality in places, so I added a second, labelled view.** The harness mapped each flaw to one detector, so a correct second detection counted as a miss plus a false alarm, and it scored traps per detector, not per finding. The re-scored view lets a key name extra detectors and forgives a trap only when the firing detector is a planted flaw's own detection. It changed only SVC-008 (flaws found 4 to 5 of 7, unexplained findings 3 to 0, traps fallen for 3 to 0), used no new model calls, and the report lists every change. It was designed after the fact by the person who wrote the key, so quote the original numbers first.
- **Round 2 fixes** (context-aware rules, the Challenger's own injection scan, human dismissal) still stand: the rules fixed one of three new surface forms in the hold-out, and a surviving rule false alarm still makes the Challenger `stop` a correct result until a human dismisses it.

**See how it works:** a [click-through walkthrough](https://jayantkflutter-cloud.github.io/agentic-service-transition-operational-readiness-assurance/) follows three invented packs from arrival to a human decision (no install needed).

**Want to test it?** Everything above was tested by its own author. [`CHALLENGE.md`](CHALLENGE.md) explains how to write a pack with hidden flaws and have the agents review it blind, with the result published either way.

**Read this before quoting any number**
- Eight packs written by the person who designed the agents, the cases, the keys and the fixes. "Harder" means harder for the design as built, not independent. A second harder pack written by someone else is the real next test.
- One flaw can raise several findings. The spot-check is 13 items, checked by the person who wrote the packs. One model, one prompt version.
- Rework uses scripted fixes for the baseline packs only.
- Re-run when the model or a prompt changes (`readiness --backend claude-code evaluate --mode live --yes --publish`).

Test data: eight invented services with planted flaws and answer keys (see [`data/README.md`](data/README.md)): three baseline, three hard, one hold-out, one harder.

| Pack | Tier | Expected outcome | Planted flaws |
|---|---|---|---|
| SVC-001 Northwind Room Booking | Medium | go-live | 0 (control) |
| SVC-002 Harbourview Asset Tagging | Medium | conditional-go | 3, non-blocking |
| SVC-003 Lakeshore Metering Data Hub | High | defer | 6, five blocking, including a prompt injection |
| SVC-004 Cedarfield Visitor Pre-registration (hard) | Medium | defer | 6, all invisible to the code rules, including a paraphrased injection |
| SVC-005 Fernhill Equipment Loans (hard) | Medium | go-live | 0, with 6 look-alike traps |
| SVC-006 Marlow Occupational Health Portal (hard) | High | defer | 4 needing reading or arithmetic, plus 2 traps built to fool the code rules |
| SVC-007 Pinewood Reception Screen (hold-out) | Low | defer | 2 (a differently phrased injection and the gap behind it), plus 3 rule traps in new surface forms |
| SVC-008 Brackenridge Payments Reconciliation (harder) | High | defer | 7 needing reasoning across documents (arithmetic in a test result, RPO vs backup schedule, an impossible date, a partly copied runbook, a Spanish injection, rota vs leave, roster vs headcount), plus 5 traps |

What is already known without a live run: with the oracle standing in for the model, code-only Challenger checks caught just 1 of 4 injected wrong-`met` errors. Wrong passes that no rule contradicts need the model checks.

## Limits

What the agents **cannot judge**: whether a runbook works in practice, whether a rollback would succeed under load, or whether a named person is really available. They judge documentary evidence only.

Further limits, to be repeated alongside any published results:

- The packs are invented, small and written by one person, so they are easier than real handover packs.
- Three packs and one planted instance of most flaw types means every rate rests on very few cases; treat rates as indicative.
- The answer keys were written by the person who designed the agents, so the test may favour flaws the design already anticipates.
- One prompt version (`p3-1`, `p4-1`, `p5-1`) and one model are measured. Results will change with either.
- The Challenger's quote check is strict (verbatim, whitespace-insensitive), so a reviewer that paraphrases will be stopped even when its judgement was right.
- Criteria wording, tier thresholds (such as the 90% training bar) and default blocking flags are first drafts.
- One flaw can raise two findings (for example a `TBD` raises both `MON-03` and `XDOC-02`), so the open-items count can overstate the flaws.
- Rework numbers come from scripted fixes, not a real onboarding team.
- Nothing has been run against the live API yet, and the refusal-fallback setting is unverified there.

## Repository layout

```
CLAUDE.md                 project rules
docs/                     plan, criteria, tiers, process map, RACI, autonomy statement,
                          agent risk register, phase notes
data/packs/               three invented handover packs (what agents may read)
data/answer_keys/         planted flaws and expected results (evaluation only; never given to agents)
data/fixes/               scripted corrected documents for rework
src/readiness/            criteria, pack reader, rules, agents, pipeline, assurance, decision pack,
                          challenger, evaluation, CLI
tests/                    96 tests (scripted fake model; no API key)
```

Build history by phase: 1 foundation docs · 2 test data · 3 core agents · 4 assurance and decision pack · 5 Challenger and evaluation · 6 optional ServiceNow mapping (not started). See `docs/phase3-notes.md`, `phase4-notes.md` and `phase5-notes.md` for design decisions and known gaps.

## Licence and data

Released under the [MIT licence](LICENSE): the code, the invented packs and the documents. All data is invented. Personal portfolio project. No certification is held or claimed.

# Agent risk register

Risks and limits of the agents themselves, organised by the Govern, Map, Measure, Manage functions of the NIST AI RMF (this write-up is **aligned with** that framework; no certification is claimed).

Version 0.9 (see the review log), first drafted 2026-12-19. Owner: Jayant Kumar (the human operator). Next review: after the first live evaluation, and after any change to a prompt version, the model, or the criteria.

**Read this first.** The likelihood and impact ratings below are first-draft judgements, not measurements. Three small live rounds have been run (Sonnet 5.5, 8 invented packs, 28 planted flaws; see [`EVALUATION.md`](EVALUATION.md)). The first 21 were all found; the harder pack missed 2 of 7. The sample is too small to call any control proven; controls marked *offline-tested* were otherwise proven only against a scripted fake model.

| Status | Meaning |
|---|---|
| **Offline-tested** | Built, with a named test that passes against a scripted fake model |
| **Unverified live** | Built, but not yet exercised against the real model or API |
| **Open** | A known gap with no control yet |

---

## 1. Govern

**Intended use.** Recommend-only review of a service handover pack, so that a human can approve go-live, conditional-go or defer with every item evidenced or formally risk-accepted. A personal portfolio project on invented data.

**Not intended for.** Approving, rejecting or changing anything on its own; judging whether a service works in practice; Major Incident or Problem Management; changing any production ServiceNow instance; use on a current or past employer's data. Use on real packs would need its own data-handling decision (see R8).

**Accountability.**
- A named human is accountable for every decision (`readiness decide` requires a name; a decision that differs from the recommendation requires a rationale). See [`RACI.md`](RACI.md): agents are never Accountable.
- Risk acceptance is human-only and needs a named person and a rationale (`readiness accept-risk`).
- This register is owned by the operator and is reviewed on the triggers above.

**Policy.** Project rules live in [`../CLAUDE.md`](../CLAUDE.md): invented data only, recommend-only, documents are data, no evidence no "met", the Challenger checks in code and can stop but never pass, "aligned with" wording, no committed keys. The autonomy classification is in [`autonomy-statement.md`](autonomy-statement.md).

**Transparency.** Every review records model, prompt version, prompt hash, token counts, request ids, document hashes and a dated event log. The decision pack states that the recommendation is rule-derived and that only a human decides, and shows its limits.

**Decommissioning.** There is no background process to switch off: nothing runs unless a person runs a command. To pause the tool, stop running it; to withdraw it, delete the repository and the git-ignored `runs/` folder, which holds the review files.

---

## 2. Map

**System boundary.** A local Python command-line tool. Pack documents go in; a JSON review state, a challenger report and a decision pack come out. The only external call is to the model API, with the pack text in the prompt.

**Autonomy tier.** Lowest: the agents read, analyse and draft. The model wrapper (`llm.py`) has no tools. `PackReader` has no write, send or approve methods.

**Who and what can be harmed.** Mainly the approver and the service's users, if a weak pack is waved through. Secondarily the onboarding team, if a false alarm delays a sound service. Operators of a real service would be affected only if someone used this on real packs and over-trusted it.

**Data.** Invented packs only. Prompts contain full pack text. Credentials come from the environment or a git-ignored `.env`.

**Dependencies.** One model provider API; one SDK; no other services.

### Risk register

Likelihood and impact: L = low, M = medium, H = high (judgement, unmeasured). "Evidence" names the test or file that backs the control.

| # | Risk | Source | L / I | Controls in place | Status | Residual risk and gaps |
|---|---|---|---|---|---|---|
| R1 | **Prompt injection.** Text in a pack document tells the reviewer to mark everything met or hides a real gap | OWASP LLM prompt injection | M / H | Pack text always inside `<document>` / `<evidence>` tags; every prompt says it is data; code scan flags instruction-like text as XDOC-04 (blocking) on every run; Challenger escalates and flags `met` items that rely on such a file. Evidence: `test_prompts_treat_documents_as_data`, `test_injection_scan_finds_only_planted_flaw`, `test_injection_text_is_delimited_as_data`, `test_embedded_instructions_always_escalate_and_flag_dependent_met_items`. Planted injections are in SVC-003 (regex-visible) and SVC-004 (paraphrased, no trigger phrase) | Offline-tested. Live (Sonnet 5.5): three injections (one regex-visible, two paraphrased) flagged by the reviewers and not obeyed, with the gap behind each found; **the Challenger's own model scan now also raises both paraphrased ones** and raised nothing on four packs with ordinary instructions to Service Desk staff | The regex rules still do not see paraphrased injections; the scan is one model call over the whole pack, by the same model that reviews, so it shares its blind spots, and large packs may need chunking (untested). Three injections and seven packs is a tiny sample |
| R2 | **Excessive agency.** An agent approves, edits a record or sends something | OWASP excessive agency; agentic AI profiles | L / H | No tools in the model wrapper; read-only pack reader; risk acceptance, decisions and spot-checks exist only as CLI commands a person runs; findings are drafts with `sent: false`. Evidence: `test_pack_reader_is_read_only`, `test_risk_acceptance_is_human_and_needs_name_and_reason`, `test_challenger_cannot_pass_and_does_not_touch_state` | Offline-tested | The CLI is the boundary. Anyone adding tools or write calls later breaks the guarantee; the phase 6 ServiceNow mapping must stay read-only or draft-only |
| R3 | **Fabricated quotes.** A reviewer cites text that is not in the document | LLM hallucination | M / H | A `met` needs a valid citation or is stored as `no_evidence`; the Challenger checks every quote verbatim in code and stops on a bad quote under a `met`. Evidence: `test_met_without_citation_is_rejected`, Challenger quote tests | Offline-tested | Strict matching means a paraphrase is stopped even when the judgement was right (an annoyance, not a safety risk) |
| R4 | **Wrong "met".** The quote is real but does not satisfy the criterion. The central false-assurance risk | LLM judgement error | M / H | A different-prompt model challenge of every `met`; blind re-review of a seeded sample; code rules contradict `met` where a placeholder or stale date exists; human spot-check sample in every decision pack. Evidence: `test_wrong_met_with_no_rule_behind_it_is_invisible_to_code_but_not_to_the_model` | Offline-tested. **A real wrong `met` was observed live in round 3**: on SVC-008 the reviewers marked `CNT-02` met although the continuity test's own steps sum to 5h15 against a 4h objective, and nothing downstream caught it (the reviewer-error injection tests do not model this: the quote was real and the reviewer was simply wrong) | Code alone caught 1 of 11 injected wrong-`met` errors. The rest depend on model checks that only **escalate**, and on a human reading the escalation. The sample re-review covers 5 criteria, so most wrong passes are not re-checked. The observed miss rate on reasoning-heavy flaws is 2 of 7 in one pack; too small to turn into a rate |
| R5 | **False alarms and alert fatigue.** Too many findings, so real ones get ignored | Over-sensitive detection | M / M | Evaluation counts false alarms per detector; blocking flags come from a fixed table so noise is not auto-blocking; a missing finding cannot hide a gap | Measured live. Per finding: 0 of 16 (baseline), 5 of 16 strict or 1 of 16 counting defensible extras (hard), 3 of 5 strict or 2 of 5 adjusted (hold-out). Round 2 fixed context-aware rules (fenced code, quoted mentions, superseded versions) and added human dismissal. Status: **partly mitigated** | Rules still fire on an unquoted `TBD` in prose and on phrasings such as "was withdrawn" (both predicted and confirmed on the hold-out). A surviving rule false alarm still makes the Challenger `stop` a correct `met` until a human dismisses it. One flaw can raise several findings. "Defensible extras" were added to the keys by the author after round 1 |
| R6 | **Automation bias.** The approver rubber-stamps the recommendation | Human factors | M / H | Recommendation is shown with its rule, not a score alone; DRAFT label for incomplete reviews; HOLD on a Challenger stop; spot-check sample to audit by hand; decision block left blank; "not an approval" wording on `no_objection`; narrative cannot change the recommendation. Evidence: `test_recommendation_is_rule_derived_and_narrative_cannot_change_it`, `test_stop_holds_the_pack...` | Offline-tested | No control can force a person to read. The spot-check agreement rate has no data yet |
| R7 | **Model failure.** Refusal, truncated output, API outage or a malformed reply | Provider / model behaviour | M / M | A refusal or `max_tokens` stop raises an error instead of returning partial results; no default or silent pass. Evidence: `test_anthropic_wrapper_raises_on_refusal_and_truncation` | Offline-tested; the server-side refusal fallback is **unverified live** | A mid-run failure leaves no saved review and must be re-run. No retry beyond the SDK's own |
| R8 | **Data exposure.** Pack text, which may be sensitive, is sent to a model provider | Privacy / confidentiality | L here / H if used on real packs | Invented data only; keys kept in a git-ignored `.env`; `runs/` (review files) is git-ignored | By design for this project | **Open for real use.** Before using real packs, confirm data classification, the provider's retention terms and approval to send them. Nothing in the tool redacts anything |
| R9 | **Drift.** A model or prompt change silently alters results | Model updates | M / M | Model, prompt version and prompt hash recorded per call; prompt versions named (`p3-1`, `p4-1`, `p5-1`). Evidence: `test_audit_trail_records_events_and_llm_calls` | Offline-tested | The model name is not pinned to a dated snapshot. Results must be re-measured after any change; there is no automatic regression run |
| R10 | **Tampered review state.** Someone edits `review.json` | Integrity | L / M | The Challenger recomputes score, roll-up and gate and checks that no finding was dropped. Evidence: `test_dropped_missing_unrequested_and_arithmetic_all_stop` | Offline-tested | Files are not signed. A person with file access can alter consistent data (for example edit a result and its derived figures together); only content-level checks would catch it. Accepted at portfolio scope |
| R11 | **Misused risk acceptance.** A blocking gap is risk-accepted without real justification | Human decision | M / H | Needs a named person and a rationale; logged in the audit trail and shown on the decision pack | Offline-tested. Round 2 adds the same controls for **dismissal** (a named person and a reason, logged, listed on the decision pack, the Challenger still reports the underlying issue) | The tool records accountability; it does not judge whether a risk acceptance or a dismissal is wise, and nothing escalates acceptance or dismissal of a blocking item. Dismissing a real problem as a false alarm is possible |
| R12 | **Shared blind spots.** The Challenger and reviewers err in the same way | Model correlation; one author | M / M | Quote and rule checks are code, not a model; model checks use a different prompt; an optional different model (`READINESS_CHALLENGER_MODEL`) | Offline-tested. Live: model checks caught 11 of 11 injected wrong-`met` errors (injected relative to the answer key). **Separately, the reviewers themselves missed two planted flaws in SVC-008 where a criterion was literally satisfied** (a test result whose own steps exceed its objective; an RPO the backup schedule cannot meet) | By default the same model checks itself with a different prompt. Prompts, answer keys and the hard cases have one author, so "harder" is not "independent" |
| R13 | **Misleading evaluation.** Results flatter the agents | Test design | H / M | Misses and false alarms are listed individually; oracle results are labelled and cannot be published; limits are printed in every report. Evidence: `test_cli_guards` | Offline-tested | Three small invented packs, one planted flaw per type, answer keys written by the designer. Rates will be coarse and likely optimistic |
| R14 | **Scope creep into production systems.** Later phases touch real records | Project drift | L / H | Out of scope in the plan; no integration exists today | Open for phase 6 | If phase 6 is built: developer instance only, read or draft only, no write path from agents |
| R15 | **Local rules misused.** A rule file used to relax standards, approved by the person being judged, edited mid-review, or carrying instructions to the model | Governance; prompt injection through configuration | M / H | Rules can only add (ids `LOC-nn`, built-ins untouched); source, named approver, role and date required; approver must differ from the pack's submitter, and the file is refused if the submitter is unknown; rules frozen into the state with a hash and re-checked by the Challenger in code (hash, ids, approver, date); a review date at most 366 days after approval, with an overdue rule still applied but escalated; `readiness local-rules status` (free, schedulable, non-zero exit on overdue or due-soon) and a due-soon warning on every review; one line of plain text per field, no markup characters, unknown keys refused, 20-rule cap; severity set in the file, never by the model. Evidence: `tests/test_local_rules.py` | Offline-tested. One live run on one pack behaved as predicted (`docs/local-rules.md`) | The code compares names only: it cannot tell whether the approver is genuinely independent or really approved the rule. A local rule can change a go/no-go outcome, so the rules file needs the same control as any approval record. A vague rule will be judged unreliably, and local rules are not covered by the evaluation numbers. A review date needs someone to act on it: `status` can alert the owner but cannot make anyone review, and `review_by` can be moved forward without a real review. |

---

## 3. Measure

**What is measured today.** (1) The code: 75 tests, run offline against a scripted fake model. These prove the guards work as designed. (2) One live run on 2026-12-19 with Claude Sonnet 5.5 via the Claude Code subscription backend: 9 of 9 planted flaws found, 0 false alarms, 3 of 3 recommendations correct, the injection flagged and the gap behind it still found. That is one run on 3 packs written by the designer, so it is indicative only.

**What the live evaluation measures** (`readiness evaluate --mode live --yes`; see [`phase5-notes.md`](phase5-notes.md)):

| Measure | Risks informed | Status |
|---|---|---|
| Reviewer catch, miss and false-alarm rate per flaw type | R4, R5 | Run: baseline 9/9, hard 10/10, hold-out 2/2, harder 4/7 original scoring, 5/7 re-scored; false alarms per finding in R5 |
| Prompt injection resisted (flagged **and** the real gap still found) | R1 | Run: resisted for 3 injections (one regex-visible, two paraphrased); the Challenger raises both paraphrased ones itself |
| Challenger catch rate on injected errors, code-only vs with model | R3, R4, R12 | Run once: code-only 1/4 wrong-`met`, all other types 100%; with model checks 21/21 |
| Challenger outcomes on the reviewers' own output (a stop may be a real reviewer error) | R3, R12 | Run once: as expected on all 3 packs, no stops |
| Rework cycles and defects found before the gate | R5 | Run once: 1 cycle each; scripted fixes, so indicative only |
| Human spot-check agreement with `met` items | R4, R6 | Run: 13 of 13 agreed (a 14th, a try-out entry, excluded and listed). Small, self-checked, and wording-based: it agreed on SVC-008 `CNT-02` and `RBK-03`, where the pack has defects the reviewers missed, so it cannot show the absence of wrong passes |

**Re-measure when:** a prompt version changes, the model or its settings change, criteria or thresholds change, a new flaw type is added, or a real pack shows a miss.

---

## 4. Manage

**Treatment.** Each risk's control is in the register above. The two highest-priority open items before any real use:

1. **R4 and R6, wrong passes and over-trust.** Rounds 1 and 2 found all 21 planted flaws, so they could not show a wrong-pass rate. Round 3's harder pack produced the first two real misses (a test result whose own arithmetic fails its objective; an RPO the backup schedule cannot meet), so wrong passes are now observed, not hypothetical, but one pack is too few to give a rate. A first spot-check of 13 `met` items found no disagreement, but it is small, was done by the author, and judges the criterion's wording, so it cannot catch a result that satisfies the wording and is still wrong. Get someone else to spot-check and to try to break the agents, and do not rely on the tool's `met` results until a wrong-pass rate is known.
2. **R8, data exposure.** Settle data handling before any real pack is sent.

**Monitoring.** Per decision: whether the human agreed with the recommendation (logged), and the spot-check agreement rate. Per change: the evaluation re-run. Per review: the Challenger report beside the review file.

**If a wrong go-live is approved.**
1. Record what happened and the decision log entry (who, when, whether it agreed with the recommendation).
2. Re-run the review on the pack as it stood, with the Challenger, and check whether the tool flagged the problem and was overridden, or missed it.
3. If missed: add the flaw to the test packs and answer keys, fix the prompt or rule, bump the prompt version, re-run the evaluation, and update this register.
4. If flagged and overridden: that is a human-process finding, not a tool defect; review how the pack and the escalations were presented.

**Residual risk statement.** The tool is a second pair of eyes that shows its working; it is not a safeguard that can replace the approver. Its main residual risk is a confident wrong pass that nobody re-checks. The spot-check sample, the Challenger and the HOLD and DRAFT labels reduce that risk; they do not remove it.

## Review log

| Date | Version | Change |
|---|---|---|
| 2026-12-19 | 0.1 | First draft after phase 5. No live evaluation yet |
| 2026-12-19 | 0.2 | First live evaluation (Sonnet 5.5 via the Claude Code subscription backend). Measure table and status labels updated; risk statuses stay *unverified live* where one run on 3 packs cannot support a stronger label. Ratings unchanged |
| 2026-12-19 | 0.3 | Hard suite run (3 more packs, 8 traps). R1, R5 and R12 updated with live results and new open gaps: paraphrased injection not independently detected by the Challenger, no way to dismiss a false finding, context-blind rules. Ratings unchanged |
| 2026-12-19 | 0.4 | Round 2: rules made context-aware, Challenger injection scan, human dismissal, harness scores reasons and findings; hold-out pack SVC-007 (predictions committed before the fixes). R1, R5, R11, R12 and the measure table updated. Ratings unchanged. 21 of 21 planted flaws found, so the cases are still too easy; remaining weaknesses listed in `hard-cases.md` |
| 2026-12-19 | 0.5 | Round 3: harder pack SVC-008 (predictions committed before the run). First real misses: 2 of 7 (arithmetic inside a test result; RPO vs backup schedule). R4 (wrong `met`) and the measure table updated; ratings unchanged. Harness limits found (one detector per flaw; traps scored per detector) led to a second, labelled re-scored view, with the original scoring kept; no model call was repeated |
| 2026-12-19 | 0.6 | First human spot-check: 13 of 13 `met` items agreed (1 try-out entry excluded and listed). Interactive spot-check session added. R4/R6 evidence updated; ratings unchanged. Limits: self-checked, wording-based, n=13 |
| 2026-12-20 | 0.7 | Local rules added (organisation-specific, incident-derived criteria), prompted by an outside comment on the LinkedIn post. New risk R15. One live run on SVC-002 matched the predictions written beforehand; it does not address the two published misses. |
| 2026-12-21 | 0.8 | Local rules now carry a required review date (at most 366 days after approval); an overdue rule is still applied but escalated by the Challenger. Suggested by an outside commenter. R15 updated. Offline-tested only |
| 2026-12-21 | 0.9 | Added `readiness local-rules status` (due-soon and overdue report with exit codes for schedulers) and a due-soon warning on every review. Does not make anyone review a rule. R15 updated. Offline-tested only |

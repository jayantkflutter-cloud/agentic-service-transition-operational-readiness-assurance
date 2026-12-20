# Autonomy statement

**The agents in this project are recommend-only.** They read, analyse and draft. They cannot approve a go-live, change any record, or send any message. A human decides, and every decision is logged.

Informed by the Berkeley agentic AI profile (Feb 2026) and a Cloud Security Alliance draft (both emerging guidance), the OWASP Top 10 for LLM Apps (2025) and Top 10 for Agentic Applications, and ISO/IEC 42001 human oversight controls. This statement is aligned with those sources; it is not a certification claim.

## Autonomy classification

| Agent | Autonomy tier | Allowed | Not allowed |
|---|---|---|---|
| Intake and tiering | Recommend only | Read pack, propose tier | Set tier without human confirmation |
| Evidence reviewers | Read-only | Read documents, return results with quotes | Write to documents, call external systems |
| Cross-checker | Read-only | Read documents, report contradictions | Edit documents, mark items resolved |
| Gaps and rework | Draft only | Draft findings and rework requests | Send a request; a human sends |
| Assurance tracker | Read-only | Compute scores, trend, freshness | Change results |
| Decision pack | Draft only | Draft the one-page recommendation | Decide, sign or publish |
| Assurance Challenger | Stop or escalate | Verify quotes and rules in code, challenge, re-review a sample, stop or escalate | Pass a pack, change results, report to the orchestrator |

## Hard constraints

1. **No write tools.** The tool set exposed to agents contains read functions only. No approve, edit-record or send capability exists to be misused.
2. **Documents are untrusted data.** Text inside a submitted document is never an instruction. Any embedded instruction aimed at a reviewer is flagged as XDOC-04, not followed.
3. **No evidence, no "met".** Every `met` needs a verbatim quote that the Challenger verifies by string match in code. `no_evidence` is a valid result.
4. **Humans own risk acceptance and dismissal.** `risk_accepted` (a real gap is tolerated) and `dismissed` (a finding was a false alarm) can only be set by a named human with a date and a rationale or reason. Both are logged, listed on the decision pack, and unreachable from any agent code (a test scans the agent, model, Challenger and rule modules for the function names). Dismissal does not silence the Challenger, which reports from the pack, not from the review state.
5. **Independent challenge.** The Challenger reports to the human, can stop or escalate a pack, and can never pass one. Its quote and rule checks are deterministic code, because a model checking a model shares many of the same blind spots.
6. **Human sampling.** The approver audits a sample of `met` items on a regular basis; agreement is reported.
7. **Audit trail.** Document versions, model and prompt versions, findings, challenge results and sign-offs are recorded.
8. **Invented data only.** No data from a current or past employer is used.

## Known limits

The agents cannot judge whether a runbook works in practice, whether a rollback would succeed under load, or whether a named person is genuinely available. They judge documentary evidence only.

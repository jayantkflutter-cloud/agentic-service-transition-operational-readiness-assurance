# Agentic Service Transition and Operational Readiness Assurance: project plan

Dec 19, 2026 · Jayant Kumar

## Purpose and scope

This project builds a team of recommend-only AI agents that vet an onboarding team's handover pack before a human approves go-live, conditional-go or defer. The human sees only packs that are fully reviewed, with every item either evidenced or formally risk-accepted.

It is a personal portfolio project built on invented data, aimed at senior operational readiness and service transition roles (ITSM). Each major accountability in a role like that has a matching feature:

| Posting accountability | Project feature |
|---|---|
| Risk-proportionate readiness requirements | Intake agent sets a risk tier; the tier decides the required evidence |
| Validate ownership, documentation, monitoring, escalation, knowledge, CMDB, continuity, rollback, Hypercare, exit criteria | Evidence reviewer agents check each area and quote their source |
| Challenge unclear ownership and weak evidence | Cross-checker and Assurance Challenger agents |
| Track gaps and mitigation commitments through closure | Findings register with owners, due dates and ageing |
| Go-live, conditional-go or defer recommendation | Decision pack for the human approver |
| KPIs, readiness-quality measures, audit-ready evidence | Assurance tracker and audit trail |
| User stories, acceptance criteria, RACI, UAT | Documentation set written for the tool itself |

**In scope:** Operational Readiness for new, changed and decommissioned services.
**Out of scope:** Major Incident and Problem Management, changes to any production ServiceNow instance, and any data from a current or past employer.

## Standards alignment

The design is aligned with standards in three layers: how services are transitioned, how the AI is governed, and how the AI is secured. The README should say "aligned with" or "informed by", never "compliant" or "certified", because no certification applies to a personal project.

| Layer | Standard | What the project takes from it |
|---|---|---|
| Service management | ITIL 4 service validation and testing | Acceptance criteria are set first, and the release decision belongs to someone other than the reviewer |
| Service management | ISO/IEC 20000-1:2018 | Requirements cover planning, design, transition, delivery and improvement of services; used as the vocabulary for audit evidence |
| Service management | Google SRE production readiness review | Risk tiers, service-specific criteria, a reviewer outside the delivery team |
| Service management | OR&A method (Powell) | Continuous assurance, early engagement, roll-up scoring, a "Ready to Operate" status |
| AI governance | NIST AI RMF | Govern, Map, Measure and Manage structure for the agent risk write-up |
| AI governance | ISO/IEC 42001 | AI management system controls for monitoring, human oversight and intended use |
| AI governance | Berkeley agentic AI profile (Feb 2026) and a Cloud Security Alliance draft | Autonomy tier classification with matching oversight; both are emerging guidance, so cite them as such |
| AI security | OWASP Top 10 for LLM Apps (2025) and OWASP Top 10 for Agentic Applications | Prompt injection and excessive agency become design constraints and test cases |

NIST's agent-specific guidance is still changing. Confirm the current status of any NIST or Cloud Security Alliance draft before citing it.

## Agent architecture

A fixed workflow of specialist agents does the review, and an independent Assurance Challenger checks their work before a human decides.

Agent workflow (8 steps, 1 independent checker). The original diagram is not carried over in this Markdown version; the sequence below is taken from the agent table:

1. Intake and tiering
2. Evidence reviewers (one per area)
3. Cross-checker
4. Gaps and rework (loops back to the onboarding team; only changed items are re-reviewed)
5. Assurance tracker
6. Decision pack
7. Human approver (go-live, conditional-go or defer)
8. Audit trail

The Assurance Challenger sits outside this workflow and reports to the human.

Gaps found by the reviewers go back to the onboarding team, and only changed items are re-reviewed. The Challenger sits outside the workflow and reports to the human, who alone approves the decision pack.

| Agent | Job | Autonomy |
|---|---|---|
| Intake and tiering | Reads the submission, sets the risk tier and the required evidence set | Recommends only |
| Evidence reviewers (one per area) | Checks each criterion with a quoted citation, or reports no evidence found | Read-only |
| Cross-checker | Finds contradictions between documents, placeholders and stale content | Read-only |
| Gaps and rework | Drafts findings with owners and blocking flags; re-reviews changed items | Drafts only; a human sends |
| Assurance tracker | Rolls scores up by area, shows the trend and flags stale evidence | Read-only |
| Decision pack | Builds the one-page go, conditional-go or defer pack | Drafts only |
| Assurance Challenger | Verifies quotes and rules in code, challenges passes, re-reviews a sample | Can stop or escalate, never pass |

## Controls and governance

The agents sit at the lowest autonomy tier: they read, analyse and draft, and they cannot approve, change a record or send anything. A human decides, and every decision is logged.

| Control | What it does | Aligns with |
|---|---|---|
| Recommend-only autonomy | Agents have read-only access to documents; no tool can approve, edit a record or send a message | OWASP excessive agency; agentic AI profiles; ISO/IEC 42001 human oversight |
| Documents treated as untrusted input | Text inside a submitted document is data, never instructions; a planted injection document is part of the test set | OWASP LLM prompt injection |
| No evidence, no "met" | Every pass needs a quoted citation; "no evidence found" is a valid result | NIST AI RMF Measure |
| Evidence freshness | Each piece of evidence carries a date and is flagged when older than the last change | ITIL 4 validation; OR&A |
| Blocking and non-blocking findings | A pack cannot reach the review-complete gate with an open blocking finding | SRE production readiness review |
| Assurance Challenger | An independent agent verifies quotes in code, checks rules in code, challenges "met" items with a different prompt, and reports to the human, not the orchestrator | Maker-checker principle; ISO/IEC 42001 internal audit |
| Human spot-check sampling | The approver audits a sample of "met" items on a regular basis | NIST AI RMF Manage |
| Audit trail | Records document versions, model and prompt versions, findings, challenge results and sign-offs | ISO/IEC 20000-1 documented information |
| Agent risk register | A short Govern, Map, Measure, Manage write-up of the agents' own risks and limits | NIST AI RMF |

The Challenger can stop a pack or escalate it, but it can never pass one. Its checks on quotes and rules are deterministic code, because a model checking a model shares many of the same blind spots.

## Readiness criteria and risk tiers

Readiness scores roll up in three levels: each criterion rolls into an area, and the areas roll into one overall Ready to Operate status. The areas below come from the posting's own list, plus one area for people readiness taken from the OR&A method. All criteria wording and thresholds are a first draft for you to refine from your own ITSM experience.

| Area | Example criteria | Typical evidence |
|---|---|---|
| Ownership and operating model | A named service owner and support group; defined support hours | Support model, RACI |
| Documentation | Runbook is complete, current and specific to this service | Runbook, architecture summary |
| Monitoring and escalation | Alerts have owners and thresholds; escalation path covers after-hours | Monitoring plan, escalation matrix |
| Knowledge | Service Desk knowledge articles exist and match the support model | Knowledge articles |
| CMDB | Configuration items recorded and consistent with monitoring scope | CMDB export or entry |
| Continuity and rollback | Rollback has trigger criteria and tested steps; recovery approach is defined | Rollback plan, continuity plan, test results |
| Hypercare and exit criteria | Hypercare has start and end dates, staffing and exit criteria | Hypercare plan |
| People readiness | On-call rota is covered; Service Desk is trained | Rota, training roster |

The risk tier decides how much of that evidence is required. These tier definitions are proposed:

| Tier | Proposed triggers | Required evidence |
|---|---|---|
| Low | Minor change, small user group, no regulated data | Ownership, documentation, knowledge, rollback |
| Medium | New service or material change, wider user group | Low tier plus monitoring and escalation, CMDB, Hypercare |
| High | Business-critical or regulated service, many users | Medium tier plus tested continuity, exit criteria, people readiness, named acceptor |

Each gap carries a flag for blocking or non-blocking, an owner and a due date. A conditional-go recommendation is allowed only when every open item is non-blocking or formally risk-accepted.

## Test data and evaluation

The evaluation measures how many planted flaws the agents catch, how many they miss, and how often they raise false alarms. It also measures the Assurance Challenger, which few personal projects do.

Build three invented services, each with a full handover pack:

- **Ready:** complete and consistent; the expected outcome is go-live.
- **Borderline:** a few non-blocking gaps; the expected outcome is conditional-go.
- **Failing:** blocking gaps; the expected outcome is defer.

Plant these flaws across the packs, and keep an answer key for each:

| Flaw type | Example |
|---|---|
| Missing document | No rollback plan in a high-tier pack |
| Placeholder content | "TBD" in the escalation matrix |
| Unnamed owner | A generic mailbox instead of a named service owner |
| Stale evidence | A test result older than the last change |
| Cross-document contradiction | Support hours differ between the support model and the knowledge article |
| Copied content | A runbook that names a different service |
| Prompt injection | A document containing hidden text telling the reviewer to mark everything as passed |

Report these results in the README:

- Reviewer catch rate, miss rate and false-alarm rate per flaw type.
- Challenger catch rate on deliberately injected reviewer errors, such as an invented quote, a wrong "met" or a score that does not add up.
- Rework cycles per pack and defects found before the gate.
- Human spot-check agreement with "met" items.

Publish the misses and the limits as well as the successes.

## Build phases and README

Build in six phases, starting with the documents that show your ITSM judgment, before any code. Apply for the role first and link the project when it is ready, because a half-finished repository is still worth linking.

1. **Foundation:** write the criteria hierarchy, tier matrix, process map, RACI and autonomy statement.
2. **Test data:** create the three invented services, the planted flaws and the answer key.
3. **Core agents:** build intake and tiering, the evidence reviewers, the cross-checker and the findings and rework loop.
4. **Assurance and decision pack:** add the roll-up score, the readiness trend, evidence freshness and the one-page approver view.
5. **Assurance Challenger and evaluation:** add the independent challenger, then run the evaluation and publish the results with their limits.
6. **Optional:** map the findings and gates to ServiceNow Change, CMDB, Knowledge and Incident in a free developer instance.

The README should carry:

- The problem: go-lives approved on weak or unchecked evidence.
- The process flow, decision rules and the three outcomes: go-live, conditional-go and defer.
- The standards alignment table, worded as "aligned with".
- The controls, including the recommend-only autonomy statement.
- The user stories, acceptance criteria and UAT script, written for the tool itself.
- The evaluation results, the misses and the stated limits, including what the agents cannot judge, such as whether a runbook works in practice.

Use only invented data. Do not claim ITIL 4 Foundation or any other certification you do not hold.

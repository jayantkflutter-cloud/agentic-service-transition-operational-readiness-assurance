# Risk tier matrix

Proposed definitions, aligned with the risk-proportionate approach of the Google SRE production readiness review. The Intake agent **recommends** a tier with a quoted rationale; a human confirms it.

## Tiers

| Tier | Proposed triggers | Required areas |
|---|---|---|
| Low | Minor change, small user group (under 100 users), no regulated data | Ownership, Documentation, Knowledge, Rollback (plan only) |
| Medium | New service or material change, wider user group (100 to 5,000 users), internal data only | Low tier plus RBK-03, Monitoring and escalation, CMDB, Hypercare (HYP-01) |
| High | Business-critical or regulated service, or more than 5,000 users | Medium tier plus Continuity (CNT-01, CNT-02), HYP-02, People readiness |

The highest trigger met decides the tier. When signals conflict, the Intake agent picks the higher tier and says why.

## Required criteria by tier

| Criteria | Low | Medium | High |
|---|:-:|:-:|:-:|
| OWN-01, OWN-02, OWN-03 | ✔ | ✔ | ✔ |
| DOC-01, DOC-02, DOC-03 | ✔ | ✔ | ✔ |
| KNO-01, KNO-02 | ✔ | ✔ | ✔ |
| RBK-01, RBK-02 | ✔ | ✔ | ✔ |
| RBK-03 | | ✔ | ✔ |
| MON-01, MON-02, MON-03 | | ✔ | ✔ |
| CMD-01, CMD-02 | | ✔ | ✔ |
| HYP-01 | | ✔ | ✔ |
| HYP-02 | | | ✔ |
| CNT-01, CNT-02 | | | ✔ |
| PPL-01, PPL-02, PPL-03 | | | ✔ |
| XDOC-01 to XDOC-04 (cross-checker) | ✔ | ✔ | ✔ |

## Decision rules

- **Go-live:** overall status is `Ready to Operate`: every required criterion `met` or `risk_accepted`, no open findings.
- **Conditional-go:** allowed only when every open item is non-blocking or formally risk-accepted by a named human. Each open item needs an owner and a due date.
- **Defer:** any open blocking finding, any unresolved XDOC-04 finding, or any pack the Challenger has stopped.
- **Review-complete gate:** a pack cannot reach the human with an open blocking finding that has not been through the rework loop, or with any criterion lacking a result.
- Only a human approves. Agents recommend.

## Findings flags

Each finding carries: `id`, `criterion`, `blocking` (true/false), `owner`, `due_date`, `status` (open, in rework, closed, risk-accepted, dismissed), `evidence_quote`, `opened_date` (for ageing).

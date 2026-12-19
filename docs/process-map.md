# Process map

End-to-end flow from handover pack submission to human decision. The Assurance Challenger sits **outside** the orchestrated workflow and reports to the human.

```mermaid
flowchart TD
    A[Onboarding team submits handover pack] --> B[1. Intake and tiering agent<br/>recommends risk tier and required evidence set]
    B --> H1{Human confirms tier}
    H1 --> C[2. Evidence reviewer agents, one per area<br/>quoted citation or no evidence found]
    C --> D[3. Cross-checker agent<br/>contradictions, placeholders, stale content, embedded instructions]
    D --> E[4. Gaps and rework agent<br/>drafts findings: owner, due date, blocking flag]
    E --> F{Open blocking findings?}
    F -- yes --> R[Human sends findings to onboarding team]
    R --> S[Onboarding team fixes and resubmits changed items]
    S --> T[Re-review changed items only]
    T --> D
    F -- no --> G[5. Assurance tracker agent<br/>roll-up score, trend, evidence freshness]
    G --> CH[Assurance Challenger<br/>verifies quotes and rules in code,<br/>challenges met items, re-reviews a sample]
    CH -- stop or escalate --> HUM
    CH -- findings attached --> I[6. Decision pack agent<br/>one-page go-live, conditional-go or defer]
    I --> HUM{Human approver decides}
    HUM -- go-live --> OUT1[Go-live]
    HUM -- conditional-go --> OUT2[Conditional-go with tracked open items]
    HUM -- defer --> OUT3[Defer, back to onboarding team]
    HUM --> AUD[Audit trail: versions, findings, challenge results, sign-off]
    HUM -. regular sample .-> SPOT[Human spot-check of met items]
```

## Steps

| # | Step | Actor | Output |
|---|---|---|---|
| 1 | Intake and tiering | Intake agent (recommends) + human confirms | Risk tier, required criteria set |
| 2 | Evidence review | One reviewer agent per area (read-only) | Result per criterion with quoted citation |
| 3 | Cross-check | Cross-checker agent (read-only) | XDOC findings |
| 4 | Gaps and rework | Gaps agent drafts; **human sends** | Findings register; changed items re-reviewed only |
| 5 | Assurance roll-up | Assurance tracker (read-only) | Area scores, overall status, trend, stale evidence flags |
| 6 | Independent challenge | Assurance Challenger (code checks plus a different-prompt review) | Verified/failed quotes, challenged passes, sample re-review; can stop or escalate, never pass |
| 7 | Decision pack | Decision pack agent drafts | One-page recommendation |
| 8 | Decision | Human approver | Go-live, conditional-go or defer, logged |

## Gates

- **Review-complete gate** (before step 7): all required criteria have a result; no open blocking finding outside the rework loop; Challenger has not stopped the pack.
- **Decision gate:** human only.

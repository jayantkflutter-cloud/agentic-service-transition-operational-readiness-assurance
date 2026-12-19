# RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed. Exactly one A per row. **Agents are never Accountable and never approve.**

Roles:

- **Onboarding team**: delivery team handing the service over (includes the service owner).
- **Readiness advisor**: the human operating the tool (Senior Operational Readiness and Service Transition Advisor role).
- **Approver**: the human release/transition authority who decides go-live, conditional-go or defer.
- **Service Desk / Ops support**: receiving support teams.
- **Agents**: the recommend-only agent team.
- **Challenger**: the Assurance Challenger (independent; reports to the human).

| Activity | Onboarding team | Readiness advisor | Approver | Service Desk / Ops support | Agents | Challenger |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Prepare and submit handover pack | A/R | C | I | C | | |
| Confirm risk tier | C | A/R | I | | R (recommends) | |
| Review evidence per criterion | | A | I | | R | |
| Cross-check documents | | A | I | | R | |
| Draft findings and blocking flags | | A | I | | R (drafts) | |
| Send findings to onboarding team | I | A/R | | | | |
| Fix gaps and resubmit changed items | A/R | C | I | C | | |
| Accept a risk formally (`risk_accepted`) | C | R | A | C | | |
| Roll-up score and trend | | A | I | | R | |
| Independent challenge of reviewer results | | I | I | | | A/R |
| Stop or escalate a pack | | I | I | | | A/R |
| Build decision pack | | A | I | | R (drafts) | |
| Go-live, conditional-go or defer decision | C | C | A/R | C | | |
| Human spot-check of `met` items | | R | A | | | |
| Maintain audit trail | | A | I | | R | R |
| Close conditional-go items | R | A | I | C | | |

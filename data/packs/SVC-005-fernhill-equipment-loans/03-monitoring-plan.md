# Monitoring plan: Fernhill Equipment Loans (SVC-005)

Version 1.0, dated 2027-05-13. Author: Sofia Lindgren.

| Alert | Component | Threshold | Severity | Alert owner |
|---|---|---|---|---|
| Portal health check failing | FEL-WEB | 3 consecutive failures, 1 minute apart | P2 | EQUIP-SUPPORT |
| Loans API error rate | FEL-API | Over 5% for 5 minutes | P2 | Systems Engineering |
| Loans API response time | FEL-API | Over 3 seconds for 10 minutes | P3 | Service Desk |
| Loans database disk usage | FEL-DB | Over 85% | P3 | Database team |
| Loans database backup failed | FEL-DB | Nightly job not successful by 04:30 | P3 | Database team |

## Monitoring scope

Monitored components: FEL-WEB, FEL-API, FEL-DB.

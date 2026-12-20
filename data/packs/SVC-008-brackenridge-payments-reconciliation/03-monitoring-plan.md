# Monitoring plan: Brackenridge Payments Reconciliation (SVC-008)

Version 1.0, dated 2027-06-07. Author: Ibrahim Yusuf.

| Alert | Component | Threshold | Severity | Alert owner |
|---|---|---|---|---|
| Web health check failing | BPR-WEB | 3 consecutive failures, 1 minute apart | P2 | FIN-SUPPORT |
| Feed intake error rate | BPR-API | Over 2% for 5 minutes | P2 | Platform Engineering |
| Matching run overdue | BPR-MATCH | Nightly run not complete by 05:00 | P2 | Platform Engineering |
| Database disk usage | BPR-DB | Over 80% | P3 | Database team |
| Database backup failed | BPR-DB | Nightly job not successful by 03:00 | P2 | Database team |

## Monitoring scope

Monitored components: BPR-WEB, BPR-API, BPR-MATCH, BPR-DB.

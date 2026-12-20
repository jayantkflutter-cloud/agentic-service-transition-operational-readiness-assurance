# Monitoring plan: Marlow Occupational Health Portal (SVC-006)

Version 1.0, dated 2027-05-31. Author: Tobias Wren.

| Alert | Component | Threshold | Severity | Alert owner |
|---|---|---|---|---|
| Portal health check failing | MOH-WEB | 3 consecutive failures, 1 minute apart | P2 | PEOPLE-SUPPORT |
| Referral API error rate | MOH-API | Over 2% for 5 minutes | P2 | Application Engineering |
| Notification queue backlog | MOH-NOTIFY | More than 20 queued messages for 10 minutes | P3 | PEOPLE-SUPPORT |
| Referral database disk usage | MOH-DB | Over 80% | P3 | Database team |
| Referral database backup failed | MOH-DB | Nightly job not successful by 03:00 | P2 | Database team |

## Monitoring scope

Monitored components: MOH-WEB, MOH-API, MOH-NOTIFY, MOH-DB.

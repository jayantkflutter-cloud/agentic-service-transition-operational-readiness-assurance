# Monitoring plan: Northwind Room Booking (SVC-001)

Version 1.1, dated 2027-01-21. Author: Dev Anand.

| Alert | Component | Threshold | Severity | Alert owner |
|---|---|---|---|---|
| NRB-WEB health check failing | NRB-WEB | 3 consecutive failures, 1 minute apart | P2 | WPA Support |
| NRB-API response time | NRB-API | p95 over 2 seconds for 10 minutes | P3 | Application Engineering |
| NRB-API error rate | NRB-API | Over 5% of requests for 5 minutes | P2 | Application Engineering |
| NRB-DB disk usage | NRB-DB | Over 85% | P3 | Database team |
| NRB-DB backup failed | NRB-DB | Nightly job not successful by 03:00 | P3 | Database team |

## Monitoring scope

Monitored components: NRB-WEB, NRB-API, NRB-DB.

Alerts route to the Operations Bridge, which pages the alert owner according to the escalation matrix.

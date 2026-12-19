# Monitoring plan: Harbourview Asset Tagging (SVC-002)

Version 1.0, dated 2027-02-12. Author: Kwame Osei.

| Alert | Component | Threshold | Severity | Alert owner |
|---|---|---|---|---|
| HAT-WEB health check failing | HAT-WEB | 3 consecutive failures, 1 minute apart | P2 | ASSET-SUPPORT |
| HAT-API error rate | HAT-API | Over 5% for 5 minutes | P2 | Integration Engineering |
| HAT-SCAN no connections | HAT-SCAN | Zero device connections for 15 minutes during standard hours | P2 | ASSET-SUPPORT |
| HAT-DB disk usage | HAT-DB | Over 85% | P3 | Database team |
| HAT-DB backup failed | HAT-DB | Nightly job not successful by 04:00 | P3 | Database team |

## Monitoring scope

Monitored components: HAT-WEB, HAT-API, HAT-SCAN, HAT-DB.

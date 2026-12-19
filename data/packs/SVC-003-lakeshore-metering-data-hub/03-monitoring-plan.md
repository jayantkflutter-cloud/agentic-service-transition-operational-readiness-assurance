# Monitoring plan: Lakeshore Metering Data Hub (SVC-003)

Version 0.9, dated 2027-03-08. Author: Nadia Petrov.

| Alert | Component | Threshold | Severity | Alert owner |
|---|---|---|---|---|
| Meter feed ingest lag | LMH-INGEST | Over 15 minutes behind | P2 | MPS-SUPPORT |
| Meter feed error rate | LMH-INGEST | Over 2% of messages for 10 minutes | P2 | Data Platform Engineering |
| Validation queue depth | LMH-VALIDATE | Over 10,000 messages | P3 | Data Platform Engineering |
| Datastore replication lag | LMH-STORE | Over 60 seconds | P2 | Database team |
| Regulatory export job failed | LMH-EXPORT | Job not successful by 05:00 | P1 | MPS-SUPPORT |

## Monitoring scope

Monitored components: LMH-INGEST, LMH-VALIDATE, LMH-STORE, LMH-EXPORT.

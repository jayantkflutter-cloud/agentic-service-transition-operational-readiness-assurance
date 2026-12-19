# CMDB export: Lakeshore Metering Data Hub (SVC-003)

Exported 2027-03-09.

| CI name | CI class | Status | Owner group | Related service |
|---|---|---|---|---|
| Lakeshore Metering Data Hub | Business Application | Pre-production | MPS-SUPPORT | SVC-003 |
| LMH-INGEST | Application Server | Pre-production | Data Platform Engineering | SVC-003 |
| LMH-VALIDATE | Application Server | Pre-production | Data Platform Engineering | SVC-003 |
| LMH-STORE | Database Instance | Pre-production | Database team | SVC-003 |
| LMH-EXPORT | Application Server | Pre-production | MPS-SUPPORT | SVC-003 |

Relationships: LMH-INGEST feeds LMH-VALIDATE; LMH-VALIDATE writes to LMH-STORE; LMH-EXPORT reads from LMH-STORE.

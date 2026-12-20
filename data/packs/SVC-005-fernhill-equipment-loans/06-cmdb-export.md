# CMDB export: Fernhill Equipment Loans (SVC-005)

Exported 2027-05-14.

| CI name | CI class | Status | Owner group | Related service |
|---|---|---|---|---|
| Fernhill Equipment Loans | Business Application | Pre-production | EQUIP-SUPPORT | SVC-005 |
| FEL-WEB | Application Server | Pre-production | EQUIP-SUPPORT | SVC-005 |
| FEL-API | Application Server | Pre-production | Systems Engineering | SVC-005 |
| FEL-DB | Database Instance | Pre-production | Database team | SVC-005 |
| FEL-LABEL-PRINTER | Hardware | Production | Facilities | SVC-005 |

Relationships: FEL-WEB depends on FEL-API; FEL-API depends on FEL-DB; the service uses FEL-LABEL-PRINTER for loan labels.

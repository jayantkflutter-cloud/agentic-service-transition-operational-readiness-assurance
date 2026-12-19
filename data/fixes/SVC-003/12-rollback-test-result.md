# Rollback test result: Lakeshore Metering Data Hub (SVC-003)

Test date: 2027-03-13. Run by: Nadia Petrov. Witnessed by: Grace Lindqvist.
Build tested: release 0.9.5 (the build containing the last change on 2027-03-05).

## Result: Passed

| Step | Result |
|---|---|
| Repoint meter feed endpoints to legacy collector | Passed |
| Stop lmh-ingest, lmh-validate, lmh-export | Passed |
| Export LMH-STORE contents for reconciliation | Passed |
| Legacy catch-up batch and export | Passed |

Total elapsed time: 2 hours 35 minutes, within the 3-hour estimate. No defects found.

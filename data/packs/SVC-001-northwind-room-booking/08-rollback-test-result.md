# Rollback test result: Northwind Room Booking (SVC-001)

Test date: 2027-01-23. Run by: Dev Anand. Witnessed by: Marcus Webb.
Build tested: release 1.0.3 (the build containing the last change on 2027-01-20).

## Result: Passed

| Step | Result |
|---|---|
| Redirect intranet link to legacy page | Passed |
| Stop nrb-web and nrb-api | Passed |
| Restore NRB-DB from snapshot | Passed, 18 minutes |
| Legacy calendar page verified | Passed |

Total elapsed time: 38 minutes, within the 45-minute estimate. No defects found.

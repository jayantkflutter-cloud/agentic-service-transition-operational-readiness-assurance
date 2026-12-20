# Rollback test result: Cedarfield Visitor Pre-registration (SVC-004)

Test run on 14 April 2027. Run by: Dev Malhotra. Witnessed by: Yusuf Adeyemi.
Build tested: release 1.4.1.

## Result: Passed

| Step | Result |
|---|---|
| Stop vpr-web, vpr-api, vpr-print | Passed |
| Restore VPR-DB from snapshot | Passed, 19 minutes |
| Export of post-go-live registrations to spreadsheet | Passed |
| Reception resumed paper visitor book | Passed |

Total elapsed time: 41 minutes, within the 45-minute estimate.

# Rollback test result: Brackenridge Payments Reconciliation (SVC-008)

Test date: 2028-06-05. Run by: Ibrahim Yusuf. Witnessed by: Camille Dubois.
Build tested: release 3.0.2, the build that contains the last change.

## Result: Passed

| Step | Result |
|---|---|
| Stop bpr-web, bpr-api, bpr-match | Passed |
| Restore BPR-DB from snapshot | Passed, 44 minutes |
| Secure export of post-go-live matches | Passed |
| Finance staff resumed the manual spreadsheet process | Passed |

Total elapsed time: 71 minutes, within the 90-minute estimate.

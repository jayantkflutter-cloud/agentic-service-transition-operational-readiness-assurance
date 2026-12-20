# Rollback test result: Fernhill Equipment Loans (SVC-005)

Test date: 2027-05-12. Run by: Sofia Lindgren. Witnessed by: Chidi Okeke.
Build tested: release 2.3.0, the build that contains the last change.

## Result: Passed

| Step | Result |
|---|---|
| Stop fel-web and fel-api | Passed |
| Restore FEL-DB from snapshot | Passed, 17 minutes |
| Export of post-go-live loans to spreadsheet | Passed |
| Equipment desk resumed paper sign-out sheet | Passed |

Total elapsed time: 38 minutes, within the 45-minute estimate.

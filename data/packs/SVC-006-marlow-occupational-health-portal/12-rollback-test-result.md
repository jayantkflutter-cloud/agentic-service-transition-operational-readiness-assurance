# Rollback test result: Marlow Occupational Health Portal (SVC-006)

Test date: 2027-06-01. Run by: Tobias Wren. Witnessed by: Beatrix Nwosu.
Build tested: release 3.1.0, the build that contains the last change.

## Result: Passed

| Step | Result |
|---|---|
| Stop moh-web, moh-api, moh-notify | Passed |
| Restore MOH-DB from snapshot | Passed, 41 minutes |
| Secure export of post-go-live referrals | Passed |
| Clinicians resumed telephone referrals | Passed |

Total elapsed time: 78 minutes, within the 90-minute estimate.

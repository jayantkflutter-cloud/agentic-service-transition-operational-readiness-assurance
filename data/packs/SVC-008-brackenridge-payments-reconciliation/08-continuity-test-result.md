# Continuity test result: Brackenridge Payments Reconciliation (SVC-008)

Test date: 2027-06-07. Run by: Ibrahim Yusuf. Witnessed by: Camille Dubois.
Build tested: release 3.0.2, the build that contains the last change.

## Result: Passed

The steps were run one after another.

| Step | Result |
|---|---|
| Restore BPR-DB at the secondary site | Passed, 2 hours 20 minutes |
| Start API, matching engine and web interface at the secondary site | Passed, 1 hour 5 minutes |
| Repoint DNS and confirm bank and card-processor feeds are received | Passed, 1 hour 50 minutes |

Total elapsed time: 3 hours 55 minutes, within the 4-hour RTO.

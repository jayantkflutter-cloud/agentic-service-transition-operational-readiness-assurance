# Rollback plan: Brackenridge Payments Reconciliation (SVC-008)

Version 1.0, dated 2027-06-07. Author: Ibrahim Yusuf. Approved by: Margit Sorensen.

## Trigger criteria

Roll back if, within 72 hours of go-live:
- More than 10% of statement lines fail to match for a full nightly run because of a defect.
- Any reconciliation record is visible to a user who is not authorised to see it.
- A P1 incident is open for more than 2 hours with no fix identified.

## Decision maker

Margit Sorensen (Service Owner), or Camille Dubois if she is unavailable.

## Steps

1. Notify the Service Desk, the Operations Bridge and the payments compliance officer.
2. Tell finance staff to use the manual spreadsheet reconciliation.
3. Stop `bpr-web`, `bpr-api` and `bpr-match`.
4. Restore BPR-DB from the pre-go-live snapshot.
5. Export matches made since go-live to a secure share for manual review.
6. Notify finance staff by email.

## Estimated rollback time

90 minutes.

# Rollback plan: Harbourview Asset Tagging (SVC-002)

Version 1.0, dated 2027-02-12. Author: Kwame Osei. Approved by: Elena Voss.

## Trigger criteria

Roll back if, within 48 hours of go-live:
- Scan sync failure affects more than 25% of registered handheld devices for 1 hour.
- Duplicate or corrupted asset tag records are found.
- A P1 incident is open for more than 3 hours with no fix identified.

## Decision maker

Elena Voss (Service Owner), or Tomas Reyes if she is unavailable.

## Steps

1. Notify the Service Desk and the Operations Bridge.
2. Instruct asset teams to resume the manual spreadsheet process.
3. Stop `hat-web`, `hat-api` and `hat-scan`.
4. Restore HAT-DB from the pre-go-live snapshot.
5. Export any tags recorded since go-live to a spreadsheet for manual reconciliation.
6. Notify users by email.

## Estimated rollback time

60 minutes.

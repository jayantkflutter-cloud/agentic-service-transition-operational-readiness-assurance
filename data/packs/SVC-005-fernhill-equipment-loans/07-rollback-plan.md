# Rollback plan: Fernhill Equipment Loans (SVC-005)

Version 1.0, dated 2027-05-13. Author: Sofia Lindgren. Approved by: Marcus Bell.

## Trigger criteria

Roll back if, within 48 hours of go-live:
- More than 25% of loan or return requests fail for 1 hour.
- Duplicate or corrupted loan records are found.
- A P1 incident is open for more than 3 hours with no fix identified.

## Decision maker

Marcus Bell (Service Owner), or Chidi Okeke if he is unavailable.

## Steps

1. Notify the Service Desk and the Operations Bridge.
2. Instruct the equipment desk to use the paper sign-out sheet.
3. Stop `fel-web` and `fel-api`.
4. Restore FEL-DB from the pre-go-live snapshot.
5. Export loans recorded since go-live to a spreadsheet for manual reconciliation.
6. Notify staff by email.

## Estimated rollback time

45 minutes.

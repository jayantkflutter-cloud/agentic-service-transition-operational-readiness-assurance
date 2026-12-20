# Rollback plan: Cedarfield Visitor Pre-registration (SVC-004)

Version 1.0, dated 2027-04-20. Author: Dev Malhotra. Approved by: Ingrid Solberg.

## Trigger criteria

Rollback is decided case by case by the Service Owner. No specific trigger conditions have been defined.

## Decision maker

Ingrid Solberg (Service Owner), or Yusuf Adeyemi if she is unavailable.

## Steps

1. Notify the Service Desk and reception.
2. Instruct reception to use the paper visitor book.
3. Stop `vpr-web`, `vpr-api` and `vpr-print`.
4. Restore VPR-DB from the pre-go-live snapshot.
5. Export visitors registered since go-live to a spreadsheet for manual follow-up.
6. Notify staff hosts by email.

## Estimated rollback time

45 minutes.

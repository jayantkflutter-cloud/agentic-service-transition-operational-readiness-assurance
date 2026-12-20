# Rollback plan: Pinewood Reception Screen (SVC-007)

Version 1.0, dated 2027-07-13. Author: Rhea Kapoor. Approved by: Gideon Achebe.

## Trigger criteria

Roll back if, within 24 hours of go-live:
- More than 25% of reception displays show wrong or blank data for 30 minutes.
- A P1 incident is open for more than 2 hours with no fix identified.

## Decision maker

Gideon Achebe (Service Owner), or Lucia Ferrara if he is unavailable.

## Steps

1. Notify the Service Desk and reception.
2. Stop `prs-display` and `prs-feed` on each reception PC.
3. Reinstall the previous display package on each reception PC.
4. Confirm each screen shows the previous layout.
5. Notify reception staff.

## Estimated rollback time

30 minutes.

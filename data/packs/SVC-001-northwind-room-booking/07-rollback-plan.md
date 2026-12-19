# Rollback plan: Northwind Room Booking (SVC-001)

Version 1.0, dated 2027-01-21. Author: Dev Anand. Approved by: Priya Raman.

## Trigger criteria

Roll back if, within 24 hours of go-live, any of the following occurs:
- The booking API error rate stays above 10% for 30 minutes.
- Data corruption is found in booking records.
- A P1 incident is open for more than 2 hours with no fix identified.

## Decision maker

Priya Raman (Service Owner), or Marcus Webb if she is unavailable.

## Steps

1. Announce rollback to the Service Desk and the Operations Bridge.
2. Redirect the booking intranet link back to the legacy shared calendar page.
3. Stop `nrb-web` and `nrb-api`.
4. Restore NRB-DB from the most recent pre-go-live snapshot (taken at 17:00 the day before go-live).
5. Confirm the legacy shared calendar page works.
6. Notify staff by the intranet banner and email.

## Estimated rollback time

45 minutes.

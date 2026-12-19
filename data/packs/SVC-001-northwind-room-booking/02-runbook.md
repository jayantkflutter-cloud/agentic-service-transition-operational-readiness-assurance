# Runbook: Northwind Room Booking (SVC-001)

Version 1.1, dated 2027-01-21. Author: Dev Anand. Reviewed by: Marcus Webb.

## Service overview

Northwind Room Booking lets staff reserve meeting rooms in the Toronto and Ottawa offices. Components: NRB-WEB (web front end), NRB-API (booking API), NRB-DB (booking database).

## Routine operations

- Nightly database backup of NRB-DB at 01:00 Eastern Time; verify the job status in the scheduler console each morning.
- Monthly review of room inventory with Facilities.

## Common procedures

### Restart the web front end (NRB-WEB)
1. Log in to the application host console.
2. Run the service restart for `nrb-web`.
3. Confirm the health page at /health returns "OK".

### Restart the booking API (NRB-API)
1. Run the service restart for `nrb-api`.
2. Confirm /health on the API returns "OK" and the queue depth drops below 50.

### Database connection failures (NRB-DB)
1. Check NRB-DB status in the database console.
2. If the database is down, escalate to the Database team using the escalation matrix.

## Contacts

See 04-escalation-matrix.md.

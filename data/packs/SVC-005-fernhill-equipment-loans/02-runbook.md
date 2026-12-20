# Runbook: Fernhill Equipment Loans (SVC-005)

Version 1.2, dated 2027-05-12. Author: Sofia Lindgren. Reviewed by: Chidi Okeke.

## Service overview

Fernhill Equipment Loans records the loan and return of laptops, cameras and meeting-room kit. Components: FEL-WEB (loans web application, also called "the portal"), FEL-API (loans API), FEL-DB (loans database). Loan labels are printed on the shared label printer, which is Facilities hardware and not part of this service's monitored components.

## Routine operations

- Nightly backup of FEL-DB at 02:30 Eastern Time; check the job status each morning.
- Each Friday, check that overdue-loan reminder emails were sent.

## Common procedures

### Restart the portal (FEL-WEB)
1. Log in to the web host.
2. Restart the `fel-web` service.
3. Open the portal and confirm the login page loads.

### Restart the loans API (FEL-API)
1. Restart the `fel-api` service.
2. Confirm /health returns "OK".

### Loans database full or unreachable (FEL-DB)
1. Check FEL-DB status in the database console.
2. Escalate to the Database team using the escalation matrix.

# Runbook: Cedarfield Visitor Pre-registration (SVC-004)

Version 1.0, dated 2027-04-20. Author: Dev Malhotra. Reviewed by: Yusuf Adeyemi.

## Service overview

Cedarfield Visitor Pre-registration lets staff invite visitors, lets visitors register in advance through an emailed link, and prints visitor badges at reception. Components: VPR-WEB (registration web form), VPR-API (registration API), VPR-DB (visitor database), VPR-PRINT (badge print service at the reception desks).

## Routine operations

- Nightly backup of VPR-DB at 01:30 Eastern Time; check the job status each morning.
- Each Monday, print a test badge on every reception printer through VPR-PRINT.

## Common procedures

### Restart the badge print service (VPR-PRINT)
1. Log in to the print host at reception.
2. Restart the `vpr-print` service.
3. Print a test badge and confirm it comes out.

### Restart the registration API (VPR-API)
1. Restart the `vpr-api` service.
2. Confirm /health returns "OK".

### Visitor database full or unreachable (VPR-DB)
1. Check VPR-DB status in the database console.
2. Escalate to the Database team using the escalation matrix.

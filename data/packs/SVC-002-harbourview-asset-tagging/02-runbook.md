# Runbook: Harbourview Asset Tagging (SVC-002)

Version 1.0, dated 2027-02-12. Author: Kwame Osei. Reviewed by: Tomas Reyes.

## Service overview

Harbourview Asset Tagging records the barcode tagging of physical IT assets. Components: HAT-WEB (web front end), HAT-API (tagging API), HAT-DB (asset tagging database), HAT-SCAN (scanner gateway that receives scans from handheld devices).

## Routine operations

- Nightly backup of HAT-DB at 02:00 Eastern Time; check the job status each morning.
- Weekly check that HAT-SCAN is accepting connections from all registered handheld devices.

## Common procedures

### Restart the scanner gateway (HAT-SCAN)
1. Log in to the gateway host.
2. Restart the `hat-scan` service.
3. Confirm at least one handheld device reconnects within 2 minutes.

### Restart the tagging API (HAT-API)
1. Restart the `hat-api` service.
2. Confirm /health returns "OK".

### Tagging database full or unreachable (HAT-DB)
1. Check HAT-DB status in the database console.
2. Escalate to the Database team using the escalation matrix.

# Runbook: Brackenridge Payments Reconciliation (SVC-008)

Version 1.0, dated 2027-06-07. Author: Ibrahim Yusuf. Reviewed by: Camille Dubois.

## Service overview

Brackenridge Payments Reconciliation matches card-processor and bank statement lines to ledger entries each night and reports exceptions to finance staff. Components: BPR-WEB (finance user web interface), BPR-API (reconciliation API and feed intake), BPR-DB (reconciliation database), BPR-MATCH (matching engine).

## Routine operations

- Nightly backup of BPR-DB at 01:00 Eastern Time; check the job status each morning.
- Each Monday, confirm that the bank and card-processor feeds delivered a file for every business day of the previous week.

## Common procedures

### Restart the web interface (BPR-WEB)
1. Log in to the web host.
2. Restart the `bpr-web` service.
3. Open the interface and confirm the sign-in page loads.

### Restart the statement renderer (SRX-RENDER)
1. Log in to the rendering host.
2. Restart the `srx-render` service.
3. Request a sample customer statement and confirm it renders.

### Clear the payment gateway queue (LPG-QUEUE)
1. Open the gateway console.
2. Drain queue `lpg-queue` and confirm the depth returns to zero.
3. Replay any held payment messages from the dead-letter list.

### Reconciliation database full or unreachable (BPR-DB)
1. Check BPR-DB status in the database console.
2. Escalate to the Database team using the escalation matrix.

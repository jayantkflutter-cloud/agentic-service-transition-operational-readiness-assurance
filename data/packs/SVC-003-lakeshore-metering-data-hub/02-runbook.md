# Runbook: Lakeshore Billing Gateway

Version 2.3, dated 2027-03-06. Author: Nadia Petrov. Reviewed by: Grace Lindqvist.

## Service overview

The Lakeshore Billing Gateway receives invoice batches from the billing engine and forwards them to the customer payment processor. Components: LBG-FRONT (invoice intake), LBG-QUEUE (batch queue), LBG-PAY (payment processor connector).

## Routine operations

- Confirm the 23:00 invoice batch has been picked up by LBG-QUEUE each night.
- Weekly reconciliation of rejected invoices with the payment processor.

## Common procedures

### Invoice batch stuck in LBG-QUEUE
1. Open the queue console and identify the stuck batch.
2. Re-queue the batch once. If it sticks again, escalate to Data Platform Engineering.

### Payment processor connector failing (LBG-PAY)
1. Check the processor status page.
2. Restart the `lbg-pay` service.
3. If the processor is down, notify Billing Operations and pause the batch.

## Contacts

See the escalation matrix.

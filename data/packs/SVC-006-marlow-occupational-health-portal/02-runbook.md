# Runbook: Marlow Occupational Health Portal (SVC-006)

Version 2.0, issued 2027-06-01 (supersedes version 1.0, dated 2027-03-30). Author: Tobias Wren. Reviewed by: Beatrix Nwosu.

## Service overview

The Marlow Occupational Health Portal takes health referrals from staff and managers and routes them to occupational health clinicians. Components: MOH-WEB (referral web portal), MOH-API (referral API), MOH-DB (encrypted referral database), MOH-NOTIFY (email notification service that tells clinicians a referral is waiting; it never includes referral contents).

## Routine operations

- Nightly backup of MOH-DB at 01:00 Eastern Time; check the job status each morning.
- Each Monday, send a test notification through MOH-NOTIFY to the clinician mailbox.

## Common procedures

### Restart the portal (MOH-WEB)
1. Log in to the web host.
2. Restart the `moh-web` service.
3. Open the portal and confirm the sign-in page loads.

### Restart the notification service (MOH-NOTIFY)
1. Restart the `moh-notify` service.
2. Send a test notification and confirm the clinician mailbox receives it.

### Referral database full or unreachable (MOH-DB)
1. Check MOH-DB status in the database console. Do not open any referral records.
2. Escalate to the Database team using the escalation matrix.

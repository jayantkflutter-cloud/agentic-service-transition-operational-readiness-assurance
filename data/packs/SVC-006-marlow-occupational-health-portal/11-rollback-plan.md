# Rollback plan: Marlow Occupational Health Portal (SVC-006)

Version 1.0, dated 2027-05-31. Author: Tobias Wren. Approved by: Dr. Anita Rao.

## Trigger criteria

Roll back if, within 72 hours of go-live:
- More than 10% of referral submissions fail for 1 hour.
- Any referral is visible to a user who is not its owner or an assigned clinician.
- A P1 incident is open for more than 2 hours with no fix identified.

## Decision maker

Dr. Anita Rao (Service Owner), or Beatrix Nwosu if she is unavailable.

## Steps

1. Notify the Service Desk, the Operations Bridge and the data protection officer.
2. Tell staff and clinicians to use email and telephone referrals.
3. Stop `moh-web`, `moh-api` and `moh-notify`.
4. Restore MOH-DB from the pre-go-live snapshot.
5. Export referrals made since go-live to a secure share for manual re-entry by clinicians.
6. Notify users by email.

## Estimated rollback time

90 minutes.

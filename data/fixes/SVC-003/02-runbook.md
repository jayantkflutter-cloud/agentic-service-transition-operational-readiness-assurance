# Runbook: Lakeshore Metering Data Hub (SVC-003)

Version 1.0, dated 2027-03-12. Author: Nadia Petrov. Reviewed by: Grace Lindqvist.

## Service overview

The Lakeshore Metering Data Hub collects meter readings, validates them, stores them and produces the regulatory export. Components: LMH-INGEST (meter feed intake), LMH-VALIDATE (validation queue), LMH-STORE (datastore with secondary-site replica), LMH-EXPORT (regulatory export job).

## Routine operations

- Confirm each morning that the 05:00 regulatory export finished successfully.
- Check the ingest lag dashboard; lag should stay under 15 minutes.
- Weekly check that replication to the secondary site is within 60 seconds.

## Common procedures

### Ingest lag above 15 minutes (LMH-INGEST)
1. Check the ingest error rate and the validation queue depth.
2. Restart the `lmh-ingest` service if the error rate is above 2%.
3. If lag persists for 45 minutes, escalate to Data Platform Engineering.

### Validation queue above 10,000 messages (LMH-VALIDATE)
1. Check for a stuck consumer and restart `lmh-validate`.
2. Confirm the queue depth falls within 10 minutes.

### Regulatory export failed (LMH-EXPORT)
1. Raise a P1 immediately.
2. Re-run the export job once from the scheduler console; if it fails again, escalate to the Head of Metering Operations.

### Datastore replication lag (LMH-STORE)
1. Check replica status in the database console.
2. Escalate to the Database team.

## Contacts

See 04-escalation-matrix.md.

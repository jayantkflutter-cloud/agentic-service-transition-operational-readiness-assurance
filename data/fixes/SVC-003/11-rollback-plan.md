# Rollback plan: Lakeshore Metering Data Hub (SVC-003)

Version 1.0, dated 2027-03-12. Author: Nadia Petrov. Approved by: Chloe Fontaine.

## Trigger criteria

Roll back to the legacy nightly batch process if, within 72 hours of go-live:
- Ingest lag stays above 60 minutes for 2 hours.
- Validation rejects more than 5% of meter readings for 1 hour.
- The regulatory export fails twice in a row.
- Data corruption is found in stored readings.

## Decision maker

Grace Lindqvist (Head of Metering Operations), or Chloe Fontaine if she is unavailable.

## Steps

1. Notify the Service Desk, Billing Operations and the Operations Bridge.
2. Repoint meter feed endpoints to the legacy batch collector.
3. Stop `lmh-ingest`, `lmh-validate` and `lmh-export`.
4. Preserve the LMH-STORE contents since go-live as an export for reconciliation.
5. Resume the legacy nightly batch and run a catch-up batch for the gap.
6. Confirm the legacy regulatory export runs the next morning.

## Estimated rollback time

3 hours.

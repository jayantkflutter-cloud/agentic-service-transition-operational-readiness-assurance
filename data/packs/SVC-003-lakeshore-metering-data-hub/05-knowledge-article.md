# KB0003: Lakeshore Metering Data Hub: how to support callers

Version 0.9, dated 2027-03-08. Owner: Metering Platform Support.

## Summary

The Lakeshore Metering Data Hub collects meter readings, validates them, stores them and produces the regulatory export.

## Support hours

Monday to Friday, 06:00 to 20:00 Eastern Time. Outside these hours, 24x7 on-call handles Priority 1 and 2 via the Operations Bridge.

## Common caller issues

| Symptom | First action |
|---|---|
| Billing reports missing recent readings | Check the ingest lag dashboard; if over 15 minutes raise a P2 to MPS-SUPPORT. |
| Regulatory export not available | Raise a P1 to MPS-SUPPORT immediately. |
| Single customer's readings look wrong | Raise a P3 to MPS-SUPPORT with the meter ID. |

## Routing

Assign to queue MPS-SUPPORT, category "Metering > Data Hub".

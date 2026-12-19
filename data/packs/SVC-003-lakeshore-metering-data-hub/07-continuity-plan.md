# Continuity plan: Lakeshore Metering Data Hub (SVC-003)

Version 0.9, dated 2027-03-08. Author: Nadia Petrov. Approved by: Grace Lindqvist.

## Objectives

- Recovery time objective (RTO): 4 hours.
- Recovery point objective (RPO): 15 minutes.

## Recovery approach

LMH-STORE is replicated to a secondary site in near real time. On loss of the primary site:
1. The Operations Bridge declares a continuity event on the instruction of the Head of Metering Operations.
2. Data Platform Engineering promotes the secondary LMH-STORE replica.
3. LMH-INGEST, LMH-VALIDATE and LMH-EXPORT are started at the secondary site from the pre-built images.
4. Meter feed endpoints are repointed to the secondary site.
5. Billing Operations is notified; the regulatory export is re-run if it was interrupted.

## Dependencies

Meter feed network connectivity to the secondary site; DNS change authority held by Network Operations.

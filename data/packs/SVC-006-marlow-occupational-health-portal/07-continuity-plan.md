# Continuity plan: Marlow Occupational Health Portal (SVC-006)

Version 1.0, dated 2027-05-31. Author: Tobias Wren. Approved by: Dr. Anita Rao.

## Objectives

- Recovery time objective (RTO): 8 hours.

## Recovery approach

MOH-DB backups are copied to a secondary site. On loss of the primary site:
1. The Operations Bridge declares a continuity event on the instruction of the Service Owner.
2. Database team restores MOH-DB from the latest backup at the secondary site.
3. MOH-API, MOH-WEB and MOH-NOTIFY are started at the secondary site from the pre-built images.
4. DNS for the portal is repointed to the secondary site.
5. Occupational health clinicians are told to use telephone referrals until the portal is confirmed working.

## Dependencies

Network connectivity to the secondary site; DNS change authority held by Network Operations.

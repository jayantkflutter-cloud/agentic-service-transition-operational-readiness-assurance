# Continuity plan: Brackenridge Payments Reconciliation (SVC-008)

Version 1.0, dated 2027-06-07. Author: Ibrahim Yusuf. Approved by: Margit Sorensen.

## Objectives

- Recovery time objective (RTO): 4 hours.
- Recovery point objective (RPO): 15 minutes.

## Recovery approach

On loss of the primary site:
1. The Operations Bridge declares a continuity event on the instruction of the Finance Operations Director.
2. The Database team restores BPR-DB from the latest backup at the secondary site.
3. BPR-API, BPR-MATCH and BPR-WEB are started at the secondary site from the pre-built images.
4. DNS for the web interface and the bank and card-processor feed endpoints is repointed to the secondary site.
5. Finance Operations is told, and the reconciliation is re-run for the interrupted period.

## Dependencies

Network connectivity to the secondary site; DNS change authority held by Network Operations; the feed providers accepting the new endpoint addresses.

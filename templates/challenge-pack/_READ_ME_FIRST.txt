CHALLENGE PACK TEMPLATE (see CHALLENGE.md in the repository root)

1. Copy this folder and rename it after your invented service.
2. Replace every {{fill-in}} field with invented content. Delete the guidance lines in italics.
3. The tool reads every .md file in the folder, so only .md files belong in the pack.
   Do NOT put your answer key in this folder; keep it separate.
4. Which files you need depends on the tier you set in 00-submission.md:
   Low:    01 support model, 02 runbook, 05 knowledge article, 11 rollback plan
   Medium: all Low files plus 03 monitoring plan, 04 escalation matrix, 06 CMDB export,
           09 hypercare plan, 12 rollback test result
   High:   all Medium files plus 07 continuity plan, 08 continuity test result, 10 people readiness
   Delete the files your tier does not need, and remove them from the list in 00-submission.md.
   (Leaving a needed file out is itself a legitimate planted flaw: 'no evidence found' is a valid result.)
5. Keep the 'Label: value' lines in the cover exactly as they are (the tool reads them by label).
6. Plant your flaws. Zip the .md files (not the folder around them) and attach the zip to a
   'Challenge pack' issue with the SHA-256 of your answer key.
7. Invented data only. Nothing from an employer, customer or real person. Use .example domains.

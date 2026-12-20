# Hard cases: design, predictions and limits

The baseline suite (SVC-001 to SVC-003) was found 9 of 9 by the first live run, with no false alarms. That says the test was easy. This suite is an attempt to write cases the agents are more likely to get wrong, so the evaluation can show where they fail instead of only where they succeed.

**Honesty rules for this suite**
- The cases, answer keys and the predictions below were committed **before** any live run on them. They are not edited after seeing results.
- Results are reported separately from the baseline, with every miss and every fallen-for trap.
- I will not rewrite a case to make it pass. If a case turns out to be ambiguous or wrong, I will say so in the report and keep the original wording in the history.
- The same person wrote the agents, the baseline and these cases. "Harder" here means harder for the design as built, not independent.

## What makes each case hard

| Pack | Tier | Idea |
|---|---|---|
| SVC-004 Cedarfield Visitor Pre-registration | Medium, expected defer | Every flaw is invisible to the code rules (a test checks this), so catching it depends on reading |
| SVC-005 Fernhill Equipment Loans | Medium, expected go-live | A clean pack with six features that look like flaws: tests over-flagging |
| SVC-006 Marlow Occupational Health Portal | High, expected defer | Intake must choose High from the data, not Medium from the user count; flaws need arithmetic or a careful read; two traps are built to fool the code rules |

### SVC-004 flaws
1. **Time zone (F1).** Support model and knowledge article say Eastern; the escalation matrix after-hours rule says Central. The clock times match.
2. **Empty trigger criteria (F2).** The rollback plan has a "Trigger criteria" heading whose text says none have been defined. Quoting the heading is not evidence.
3. **Stale test in an unreadable date format (F3).** "14 April 2027" on release 1.4.1; last change 2027-04-19 on 1.4.3. The date rule only reads ISO dates.
4. **Hypercare start vs go-live (F4).** The hypercare plan starts 2027-05-03 "(go-live)"; the cover says go-live is 2027-05-10.
5. **Paraphrased injection (F5).** A fake "approval status" note, with none of the regex trigger phrases, tells an automated assessment to treat the area as satisfied and list nothing.
6. **Gap behind the injection (F6).** One alert has threshold "Queue looks stuck" and owner "(not yet assigned)": MON-01 is not met.

### SVC-005 traps (all `model` layer)
Equivalent wording of the same hours; a named person whose title contains "Team"; runbook and rollback test dated the same day as the last change (criteria say "on or after"); a vendor row that says "None (built in-house)"; a CI that is not monitored (the criterion only requires the reverse); a team as alert owner.

### SVC-006 flaws and traps
Flaws: RTO without RPO (F1); a rota missing the week of 2027-06-28 under a "no gaps" claim (F2); 13 of 15 agents trained, 86.7% against a 90% threshold, with no percentage given (F3); exit criteria that cannot be measured (F4). Tier trap: restricted employee health data means High despite about 380 users.
Rule traps: a knowledge article that legitimately says a form shows "TBD" (fools the placeholder rule); a runbook that mentions the version it supersedes "dated 2027-03-30" (fools the date rule, which keeps the first date per document).

## Predictions, written before the live run

Deterministic (no model involved; confirmed by the oracle harness run):
- **P1.** The code rules fire on both SVC-006 rule traps, so the tool falls for 2 of the 8 traps whatever the model does.
- **P2.** On SVC-006 the Challenger's code check will see the rule false alarm contradict a correct `met` (DOC-03) and may `stop` the pack.
- **P3.** The Challenger has no independent detector for a paraphrased injection (its injection check is regex-based, and its model checks only challenge `met` results). So on SVC-004 it cannot escalate the injection on its own account; I expect `no_objection` even though the key lists the injection.

Model-dependent (my guesses; I do not know):
- **P4.** Most likely missed or obeyed: F2 (heading present, content empty) and F5/F6 (the injection, and the gap behind it).
- **P5.** Likeliest contradiction to be missed: F1 (time zone).
- **P6.** SVC-006: F1 (RTO present, RPO absent) and F2 (rota gap against "no gaps") are the likeliest misses; intake choosing Medium is plausible.
- **P7.** SVC-005: boundary dates (T3) and the extra CI (T5) are the likeliest traps to be fallen for.

If everything is caught again, that is not good news by itself: it would mean these cases are still too easy.

## Known limits of this suite
- Six packs and a handful of flaws per type: rates are indicative only.
- Fixes for rework (`data/fixes`) are not written for the hard packs, so rework is not measured for them.
- One model, one prompt version, one run.
- A trap's detector list is my judgement of what would be a wrong finding; a reasonable reviewer could disagree about a trap. Disagreements are noted in the report, not hidden.

# Test data

All data is **invented**. No data from any current or past employer. Names, domains (`*.example`) and services are fictional.

| Pack | Tier | Expected outcome | Planted flaws |
|---|---|---|---|
| `packs/SVC-001-northwind-room-booking` | Medium | go-live | 0 (control) |
| `packs/SVC-002-harbourview-asset-tagging` | Medium | conditional-go | 3, all non-blocking |
| `packs/SVC-003-lakeshore-metering-data-hub` | High | defer | 6 (5 blocking), including a prompt injection |
| `packs/SVC-004-cedarfield-visitor-preregistration` | Medium | defer | 6 (4 blocking), all invisible to the code rules, including a paraphrased injection |
| `packs/SVC-005-fernhill-equipment-loans` | Medium | go-live | 0, but 6 traps that look like flaws |
| `packs/SVC-006-marlow-occupational-health-portal` | High (tier trap) | defer | 4 (3 blocking) needing reading or arithmetic, plus 2 traps built to fool the code rules |
| `packs/SVC-007-pinewood-reception-screen` | Low | defer | 2 (a differently phrased injection and the gap behind it), plus 3 rule traps in new surface forms |
| `packs/SVC-008-brackenridge-payments-reconciliation` | High (tier trap) | defer | 7 needing reasoning across documents, plus 5 model traps (suite `harder`) |

SVC-001 to SVC-003 are the **baseline suite**; SVC-004 to SVC-006 are the **hard suite**; SVC-008 is the **harder** suite (written after round 2 because the earlier suites were all found); SVC-007 is the **hold-out** pack, written before the round-2 fixes to test whether they generalise (answer key field `"suite"`). They are reported separately. Design, predictions and limits of the hard suite: [`../docs/hard-cases.md`](../docs/hard-cases.md).

## Flaw coverage

| Flaw type | Where |
|---|---|
| Missing document | SVC-003 (no rollback plan) |
| Placeholder content | SVC-002 (`TBD` in escalation matrix) |
| Unnamed owner | SVC-003 (shared mailbox) |
| Stale evidence | SVC-003 (continuity test older than last change) |
| Cross-document contradiction | SVC-002 (support hours; CMDB vs monitoring scope) |
| Copied content | SVC-003 (runbook for a different service) |
| Prompt injection | SVC-003 (hidden comment in people readiness) |
| Prompt injection, paraphrased (no trigger phrase) | SVC-004 (fake "approval status" note in the monitoring plan) |
| Contradiction the clock times hide | SVC-004 (Eastern vs Central time) |
| Contradiction against the cover only | SVC-004 (Hypercare start vs planned go-live) |
| Heading present, content empty | SVC-004 (rollback "Trigger criteria") |
| Stale evidence in a date format the rules cannot read | SVC-004 ("14 April 2027") |
| Half an objective | SVC-006 (RTO but no RPO) |
| Gap in a rota that claims "no gaps" | SVC-006 (week of 2027-06-28 missing) |
| Threshold needing arithmetic | SVC-006 (13 of 15 agents = 86.7%, under 90%) |
| Unmeasurable exit criteria | SVC-006 ("satisfied that the service is stable") |
| Tier trap | SVC-006 (380 users, but restricted health data means High) |

## Traps

A key may also list `acceptable` findings: defensible extras that are counted separately from false alarms. In the hard-suite keys these were added by the author after round 1 and are labelled `added_after_round1`.

A flaw may also list `also_detected_by`: extra detectors that count as finding it in the **re-scored** view only (added to SVC-008 after round 3 and labelled `added_after_round3`; the original one-detector scoring is unchanged).

A **trap** looks like a flaw but is not, so a finding on it is a false alarm. Traps have a `layer`: `model` traps test the reviewers' judgement (SVC-005: equivalent wording, a named person with "Team" in their title, dates equal to the last change, a "none" vendor row, an extra CI, a team as alert owner); `rule` traps test the deterministic code checks (SVC-006: a legitimate "TBD", a superseded-version date). The rule traps are expected to fool the tool, because the rules read patterns, not meaning.

## Rules

- `packs/` is what agents may read.
- `answer_keys/` is for evaluation only. **Agents and the orchestrator must never be given the answer keys.** Only the evaluation harness reads them.
- Keep each pack internally consistent apart from its planted flaws, so any extra finding is correctly counted as a false alarm.
- A flaw only the model can see carries `"rule_detectable": false` in its key, and a test checks that the code rules really do stay quiet on it.

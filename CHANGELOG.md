# Pilot changes since b3e4f0f

**P0 · Safety and privacy** — Added urgent multilingual phrases, verified ownership requirements, escalation precedence, error isolation, private output separation and a paused delivery gate.

**P1 · Operational accuracy** — Added business-time comparisons, export age limits, deduplication, bot suppression, abuse limits, a replay queue and browser-side review actions.

**P2 · Maintenance** — Added a labeled corpus, precision/recall report, property tests, pinned development environment, CI and local browser checks.

## Twenty reproductions

Use test_regression.py, test_acceptance.py, test_security.py and test_quality.py to replay the following changes. The baseline is the previous source behavior. The before column includes inspection of paths that previously had no test.

| # | Input or action | Before | After |
|---:|---|---|---|
| 1 | issue or tissue | Matched sue | Review |
| 2 | cashback or crude | Matched cash or rude | Review |
| 3 | shocked | Matched shock | Review |
| 4 | fire, aag, धुआँ | Some hazards missed | P0 |
| 5 | inappropriate behaviour or पैसे माँगे | Missed misconduct | P0 |
| 6 | police, FIR or consumer court | Missed legal cues | P1 |
| 7 | 04:30 UTC against 10:00 IST | Compared against 10:00 UTC | Started visit escalates |
| 8 | Receipt with no offset | Accepted ambiguous local time | NAIVE_DATETIME |
| 9 | Missing subject or null message | Aborted batch | Isolated error with escalation |
| 10 | Invalid slot end | Could reach draft stage | Isolated error |
| 11 | Empty inbox | Report indexed missing row | Empty JSON and Markdown |
| 12 | Duplicate ID or same sender and normalized text within five minutes | Recounted as follow-up | Collapsed, conflicting IDs escalated |
| 13 | OOO, bounce or Auto-Submitted | Could produce reply | Suppressed |
| 14 | Conflicting rows for one ticket | Last row won | CONFLICTING_TICKET |
| 15 | Day-old schedule | Eligible for automatic wording | Held for review |
| 16 | Safety alert followed by ordinary chase | Generic grouped reply | P0 reason and safety wording retained |
| 17 | Invoice across lines | Missed routing | Forwarding tag |
| 18 | Ticket and order together | Lost ticket match | Exact ticket retained |
| 19 | Signature, PAN, DOB or separated Aadhaar | Signature conflated with documents, missed patterns | Separate contact and document masks |
| 20 | Unrelated sender cites valid ticket | Schedule disclosure possible | Owner check, enumeration and volume limits |

The final acceptance pass also added compact currency and Devanagari spelling variants, restricted automatic handling of markup and quarantined contradictory duplicate IDs.

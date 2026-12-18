# Release gates and residual risk

**Scope** — Suitable for a supervised exercise with synthetic data. No production delivery, real customer upload or shared staff decisions.

| Priority | Remaining risk | Control now | Required owner and release evidence |
|---|---|---|---|
| P0 | Spoofed sender, forwarded mail or shared address | Missing or unmatched owner blocks automatic wording | Identity lead must authenticate inbound sender and verify delegated access. |
| P0 | Changes between check and send, duplicate dispatch, stale pause setting | No live sender, paused by default, injectable recheck | Messaging lead must connect a transactional outbox, cross-worker kill switch, durable idempotency and race tests. |
| P0 | Unrecognized hazards, threats, dialects or staff abuse | Conservative allowlist and human review | Operations must validate independent multilingual samples, including negation, misspellings, code switching and attachments. Staff an escalation channel. |
| P0 | Personal information in attachments, unusual formats, query strings, IDs or local reports | Only sanitized fixture published. No model. Local output ignored by Git. | Privacy lead must restrict storage, retention and logging, verify redaction and prohibit live data in this demo. |
| P1 | Rate and duplicate state reset across processes, sender rotation and thread collisions | In-batch limits and exact ticket grouping | Platform lead must persist authenticated histories and separate unrelated senders. |
| P1 | Sender token and snapshot absent in original data | All seven otherwise eligible messages held back | Service team must provide trusted identities and approve a much shorter operational freshness target. |
| P1 | Browser identity cannot identify a staff member. Shared profiles share access. | Browser-scoped append-only application history, stale-write detection, fictional data | Require staff authentication, role checks, retention limits and tamper-resistant storage. Rate-limit public writes across profiles before scaling. |
| P1 | Snapshot fallback can mask database downtime | Readiness reports degraded on initial failure. No background retry. | Operations must monitor degradation, add retry, rotate secrets and test recovery. |
| P1 | Malformed file, oversized input, hostile HTML or corrupt export | Message exceptions isolated. Invalid shared data blocks dependent decisions. | Ingestion lead must add size limits, MIME parsing, schema validation and quarantine before processing. |
| P1 | Workspace metrics and SLA targets lack independent ground truth | Historical replay and explicit reviewer flags | Operations must approve calendar, staffing, response targets and sampling methodology. |
| P2 | Accessibility or usability issues outside the tested views | Keyboard and responsive smoke checks, automated axe scan | Design lead must complete WCAG 2.2 AA manual testing with screen readers, zoom, low vision and motor access users. |
| P2 | IST copy, Indian contact formats and limited Hinglish templates | Pilot limited to this locale | Localization lead must validate other timezones, DST, languages and regional number formats before expansion. |

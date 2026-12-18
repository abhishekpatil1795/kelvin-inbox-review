# Kelvin inbox review

**[Watch the screen recording (2 min 30 sec, MP4)](https://raw.githubusercontent.com/abhishekpatil1795/kelvin-inbox-review/main/examples/Kevin.mp4)**

**[Try the live demo](https://kelvin-inbox-review.onrender.com)** · [Client note](NOTE.md) · [Changes and 20 reproductions](CHANGELOG.md) · [Risk register](RISKS.md)

A review-only pilot for service emails. Delivery is disabled. The public workspace uses a sanitized fictional snapshot with synthetic sender and owner addresses. No sign-in needed.

## Results for all 24 emails

- **Original inbox** · [Read the decisions](examples/original.md) · [Full JSON](examples/original.json)
- **Demo with synthetic identities** · [Read the decisions](examples/demo.md) · [Full JSON](examples/demo.json)

The original export cannot establish who owns a ticket. Adding matching fictional identities in the demo makes seven routine enquiries eligible. Neither run sends email. Both snapshots omit email bodies, sender addresses and identity numbers.

## Run

Python 3.11+ with a UTF-8 terminal. Run `python run.py` without an API key or network. Run `python demo.py` and open http://127.0.0.1:8000 for the dashboard.

| Input beside run.py | Destination | Eligible | Review | Escalate | No reply |
|---|---|---:|---:|---:|---:|
| sample.json | outputs/ | 7 | 9 | 6 | 2 |
| Original client-inbox.json, without verified identities | outputs/private/ | 0 | 16 | 6 | 2 |

The CLI prints the selected source and creates results.json and results.md. The private input takes precedence. Keep private data on an access-controlled, unsynced machine. Git ignores both the private input and generated reports. The web app always reads sample.json. Never replace that fixture with live mail.

## Decision flow

1. Require offset-aware ISO receipts and export time. Quarantine malformed messages with an error code.
2. Normalize text, mask contact and document patterns, extract exact ticket and order references.
3. Collapse duplicate IDs and same-sender normalized repeats within five minutes.
4. Suppress automated messages and check threats before ordinary service requests.
5. Compare visit start in Asia/Kolkata with the receipt instant. Reject conflicting records.
6. Assign priority and a proposed response target. Group escalations by ticket with one draft.
7. Limit a sender to five distinct messages per ten minutes. Flag three distinct ticket references.
8. Require sender and owner equality, fresh data, eligible status and allowlisted wording.
9. Fill English or Hinglish templates with verified facts. Reject unexpected text or invalid facts.
10. Recheck live state at the optional dispatch boundary. No delivery adapter is connected.

## Scaling to 1,800 emails a week

That is about **7,800 emails per month**, or **45 per hour** if all mail arrives during a 40-hour work week. I would start with one web service and one background worker. The pilot currently runs a batch. A live rollout would need three changes.

1. Store incoming mail in a durable Postgres queue keyed by mailbox and message ID. Acknowledge receipt only after the write succeeds. Retry temporary failures and send repeated failures to a person.
2. Process messages in order per ticket, prioritize safety cases and recheck ownership, appointment details and thread history before any future send. Give each outbound reply a unique key so retries cannot send it twice.
3. Test a burst of 450 emails in one hour, ten times the assumed average. Monitor the oldest waiting case, urgent cases nearing 15 minutes and reviewer corrections. Add workers if processing falls behind. Every minute of average handling time across all 1,800 emails consumes 30 staff hours a week.

### Estimated monthly cost

A small always-on team deployment would cost **about US$59 per month** for hosting and database usage under these assumptions. This is a planning estimate, separate from the free demo.

| Item | Assumption | USD/month |
|---|---|---:|
| [Render Pro workspace](https://render.com/pricing) | One team workspace | $25.00 |
| [Render compute](https://render.com/pricing) | One web service and one worker at $7 each | $14.00 |
| [Neon Launch compute](https://neon.com/pricing) | Average 0.25 compute units × 730 hours × $0.106 per compute-unit hour | $19.35 |
| [Neon storage](https://neon.com/pricing) | 1 GB at $0.35 per GB-month | $0.35 |
| Model API | Rules and templates only | $0.00 |
| **Total** | | **$58.70** |

This assumes an existing mailbox and ticket system. Staff time, integration work, taxes, extra transfer, backups and monitoring are excluded. Measure peak volume, database use and average review time during the pilot before budgeting for a wider rollout.

## Trusted input and controls

The inbox is an array under `inbox`. Each message needs id, subject, body and received. Pass a trusted gateway identity in sender and optional headers as a mapping. The open_tickets_export object contains exported_at and tickets. Each ticket has ticket, owner, status, visit_date and slot. See sample.json. A raw From header is insufficient proof of identity.

| Setting | Default | Meaning |
|---|---|---|
| BUSINESS_TZ | Asia/Kolkata | Slot timezone. This pilot presents IST. Retest display and DST before changing markets. |
| MAX_EXPORT_MINUTES | 600 | Maximum age at receipt for this historical replay. Future exports fail eligibility. |
| DELIVERY_PAUSED | 1 | Only 0 enables the injected dispatch function. Leave paused in the pilot. |
| DATABASE_URL | unset | TLS Postgres connection for the fixture and isolated review journals on Render. |

The proposed continuous response targets are P0 safety or abuse within 15 minutes, P1 legal, closed, integrity or started visits within 60 minutes, P2 follow-up within 4 hours and P3 routine review within 8 hours. P4 suppression has no reply target. The replay clock starts at the final receipt. Cases sort by priority then oldest receipt. A first follow-up is reviewed. A second follow-up escalates the thread.

`security.dispatch` requires trusted fetch_live, now and deliver callbacks. Fetch must supply a complete current thread, rate decision and export at most 30 seconds old. Additional messages, changes affecting the reply, unavailable checks and pause block delivery. The integration must enforce transactional idempotency using the message ID. Approvals in the browser never invoke this function.

## Review workspace

Filter by status or priority, search the sample and select a case. A approves a saved draft, E edits and X escalates. Disable shortcuts in Guide & shortcuts. Approving records a decision only. Drafts save after 750 ms of inactivity or with Save draft. Wait for **All saved** before refreshing. Bulk assignment and escalation each create one event. Use the case History button or Activity log to see changes and previous draft versions. Undo appends a compensating event. Export downloads the original decisions.

## Review storage

Render connects to Neon over DATABASE_URL. Local runs without that variable use outputs/reviews.sqlite3. The server creates kelvin_review_events on first use. This table is independent of the replaceable inbox snapshot. GET ./reviews reads this browser’s history and current case state. POST ./reviews validates a named action, case IDs and the expected revision. A unique workspace and revision pair prevents stale writes. A conflicting tab must reload. Failed database writes cannot silently switch to local storage.

The browser receives a random HttpOnly, SameSite=Strict cookie with Secure on Render. The server stores its digest. Anyone using the same profile shares its demo workspace. The cookie lasts 30 days from creation. Losing the cookie loses access. This is an anonymous demo without cross-device staff accounts. Cookie expiry does not delete the database history. Only use fictional drafts and search terms. Each workspace is limited to 1,000 events and draft text to 2,000 characters. No send endpoint exists.

## Verification

Use an isolated environment. Install the pinned dependencies with `python -m pip install -r requirements.lock`. Run `python -m pytest -q` and `python corpus.py`. See [precision and recall](precision.md) for the 207 labeled synthetic messages. The report scores phrase rules separately, so an email may trigger several. The corpus is also used for development. It cannot estimate field performance.

For the browser check, install Chromium with `python -m playwright install chromium`, then run `python check_ui.py`. Optionally set AXE to a local axe.min.js file to enable automated accessibility checks and CHROME_BIN to a local Chromium executable. CI runs offline tests and verifies report consistency after installing dependencies. Regenerate the lock with `uv pip compile requirements-dev.txt --universal -o requirements.lock --no-emit-index-url`.

Render uses `pip install -r requirements.txt` and `gunicorn demo:app`. The first snapshot request verifies a round trip through kelvin_demo when configured. Failure serves memory until restart. /health checks fixture readiness and assets, returns ok or degraded, and returns 503 when the application cannot serve the fixture. It does not continuously probe Postgres.

## What is simulated

There is no AI call, live mailbox, refund action or external forwarding. For an optional future model, add a server-only MODEL_API_KEY adapter for review drafts, passing only language, reason and allowlisted fields from one record. Keep automatic wording constrained. The first production investment should be an authenticated, transactional inbox and dispatch integration. See [release gates](RISKS.md).

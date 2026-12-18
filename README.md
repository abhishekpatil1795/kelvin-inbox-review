# Kelvin inbox review

**[Try the live demo](https://kelvin-inbox-review.onrender.com)** — Explore all 24 routing decisions and draft replies. No sign-in required.

Run `python run.py` with Python 3.11+ from this directory. No key, network, or packages required.
Read [the report](outputs/results.md) or [JSON](outputs/results.json). To replay the original file, place
`client-inbox.json` beside run.py. It takes precedence over the sanitized sample and is ignored by Git.
Keep real customer data and reports out of source control.

Run `python -m pytest -v` with pytest installed. The eight tests always use the sample and synthetic sensitive data.

## Design in ten lines

1. Mask common phone, Aadhaar and email patterns before classification.
2. Read subject and body together. Normalize SR and KH identifiers without guessing digits.
3. Look up one exact ticket. An order ID alone cannot verify a refund.
4. Sort by receipt time and group known tickets. All sample times are IST.
5. Escalate hazards, threats, staff complaints, closed cases and started visits.
6. Route vendor mail internally and hold sensitive or uncertain requests for review.
7. Recognize a narrow set of English and Hinglish status questions.
8. Fill fixed sentences exclusively from scheduled or awaiting-part records.
9. Require an exact approved sentence, valid fields and no sensitive or banned content.
10. Consolidate escalations on the last message and preserve one decision per email.

## Demo and limits

Run `python demo.py` and open http://127.0.0.1:8000. The dashboard reads only sample.json.
For Render, install with `pip install -r requirements.txt` and start with `gunicorn demo:app`.
Set DATABASE_URL as a Render secret using a Neon connection with TLS. At startup the app upserts
sanitized results into kelvin_demo and reads back a snapshot. Without the variable it uses memory.
The public demo has no write endpoint. /health identifies the loaded snapshot.

Delivery, forwarding and service changes are simulated. AUTO_SEND means eligible only.
The offline rules cover this exercise, including common numeric identifiers. They do not inspect
attachments or reliably detect every name, address or language. Batch grouping sees later messages.
A first chaser stays in review unless the thread escalates.

There is no model switch in this version. To enable a real model, add an optional adapter behind
a server-side MODEL_API_KEY for review drafts only. Pass the language, reason and allowlisted
fields of one matching ticket, never the email or export. Keep automatic replies deterministic.

**One improvement with more time** — recheck the live ticket and thread immediately before dispatch
to catch schedule changes and new complaints.

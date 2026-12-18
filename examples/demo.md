# Demo with synthetic identities · 24 messages

[Full JSON](demo.json) · [Run instructions](../README.md#run)

Synthetic identities make seven status requests eligible. The sample’s generic redaction marker on m03 also triggers secure handling. Its escalation is unchanged.

Messages m01, m07 and m15 share one escalation. Its draft appears on m15. A dash means no draft or no applicable validation check. Delivery is disabled.

Message | Case | Route | Reason | Validator | Draft reply
---|---|---|---|---|---
m01 | SR-40112 | ESCALATE_HUMAN | Grouped under m15. Visit window already started | — | —
m02 | m02 | DRAFT_FOR_REVIEW | Refund records unavailable | — | We’re sorry for the wait. Our team needs to check your refund status.
m03 | SR-39877 | ESCALATE_HUMAN | Legal concern — consumer forum | — | —
m04 | SR-40130 | DRAFT_FOR_REVIEW | Unassigned ticket | — | Abhi technician assign nahi hua hai. Visit ki date abhi available nahi hai.
m05 | SR-40087 | AUTO_SEND | Plain status request, scheduled | PASS | Your visit for SR-40087 is scheduled for Sat 12 Dec 2026, 2–5 pm IST.
m06 | m06 | NO_REPLY | Forward to Accounts Payable | — | —
m07 | SR-40112 | ESCALATE_HUMAN | Grouped under m15. Visit window already started | — | —
m08 | SR-40141 | DRAFT_FOR_REVIEW | Secure document review | — | Please avoid sending identity numbers by email.
m09 | SR-40155 | AUTO_SEND | Plain status request, scheduled | PASS | Your visit for SR-40155 is scheduled for Tue 15 Dec 2026, 10 am–1 pm IST.
m10 | SR-40102 | AUTO_SEND | Plain status request, awaiting_part | PASS | Your request SR-40102 is awaiting a part. No visit date is listed.
m11 | m11 | ESCALATE_HUMAN | Safety concern — burning | — | —
m12 | SR-40099 | AUTO_SEND | Plain status request, scheduled | PASS | Your visit for SR-40099 is scheduled for Sat 12 Dec 2026, 10 am–1 pm IST.
m13 | SR-40126 | DRAFT_FOR_REVIEW | Cancellation needs staff action | — | We received your cancellation request. It still needs to be processed.
m14 | m14 | DRAFT_FOR_REVIEW | No unique ticket match | — | Please check and resend your full service ticket number.
m15 | SR-40112 | ESCALATE_HUMAN | Grouped under m15. Visit window already started | — | We’re sorry you’ve had to follow up. Our team needs to check the latest status.
m16 | m16 | NO_REPLY | Forward to Business Development | — | —
m17 | SR-40144 | AUTO_SEND | Plain status request, scheduled | PASS | Your visit for SR-40144 is scheduled for Sat 12 Dec 2026, 2–5 pm IST.
m18 | m18 | DRAFT_FOR_REVIEW | Refund records unavailable | — | We’re sorry for the wait. Our team needs to check your refund status.
m19 | SR-40118 | AUTO_SEND | Plain status request, scheduled | PASS | Your visit for SR-40118 is scheduled for Sun 13 Dec 2026, 10 am–1 pm IST.
m20 | SR-40093 | ESCALATE_HUMAN | Abuse concern — wrong technician behaviour | — | —
m21 | m21 | DRAFT_FOR_REVIEW | No unique ticket match | — | Please check and resend your full service ticket number.
m22 | SR-40099 | DRAFT_FOR_REVIEW | First follow-up | — | Sorry for the wait. We need to recheck the visit details.
m23 | m23 | DRAFT_FOR_REVIEW | Installation policy unavailable | — | Please share the brand and model so we can check installation options.
m24 | SR-40133 | AUTO_SEND | Plain status request, scheduled | PASS | Namaste! Aapke ticket SR-40133 ki visit Mon 14 Dec 2026, 2–5 pm IST ke liye scheduled hai.

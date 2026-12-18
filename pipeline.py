import re
from collections import defaultdict
from datetime import datetime
from validator import PII, render, validate

AUTO, REVIEW, HUMAN, SKIP = ROUTES = (
    "AUTO_SEND", "DRAFT_FOR_REVIEW", "ESCALATE_HUMAN", "NO_REPLY"
)
ID = re.compile(r"\b(SR|KH)[ -]+([0-9]+)\b", re.I)
PLAIN = (
    r"hi could you share the status of sr-\d+ thanks|please confirm the date|"
    r"(?:sr-\d+ )?status(?: please)?|can you tell me when sr-\d+ is scheduled i need to take leave from work|"
    r"my service sr-\d+ is it confirmed for tomorrow|hi sr-\d+ any update|"
    r"sr-\d+ kab hoga please batao|when is the visit|when is my visit scheduled"
)


def inspect_message(msg, tickets):
    raw = msg["subject"] + " " + msg["body"]
    clean = PII.sub("[REDACTED]", raw).lower()
    ids = {f"{prefix.upper()}-{digits}" for prefix, digits in ID.findall(clean)}
    key = next(iter(ids)) if len(ids) == 1 else None
    row = tickets.get(key)
    lang = "hi" if re.search(r"\b(kab|mera|aayega|batao)\b", clean) else "en"
    return msg["id"], datetime.fromisoformat(msg["received"]), clean, key, row, lang


def decide(text, key, row, received, count, lang):
    has = lambda pattern: re.search(pattern, text)
    risks = []
    if has(r"burning|smell|smoke|shock|sparking"):
        risks.append("Urgent appliance safety concern")
    if has(r"consumer forum|legal|lawyer|sue\b"):
        risks.append("Legal or consumer forum threat")
    if has(r"rude|misconduct|cash|wrong technician behaviour"):
        risks.append("Staff conduct or cash demand")
    if count >= 3:
        risks.append("Second or later follow-up")
    if row and row["status"] == "closed":
        risks.append("Closed ticket requires verification")
    if row and row["status"] == "scheduled" and row["slot"] and row["visit_date"]:
        start = datetime.fromisoformat(row["visit_date"] + "T" + row["slot"].split("-")[0])
        if received >= start.replace(tzinfo=received.tzinfo):
            risks.append("Visit window already started in the morning export")
    if risks:
        return HUMAN, ". ".join(risks), None
    if has(r"invoice.*overdue"):
        return SKIP, "Forward to Accounts Payable", None
    if has(r"partnership.*platform|sales pitch"):
        return SKIP, "Forward to Business Development", None
    if has(r"aadhaar|\[redacted\]"):
        return REVIEW, "Sensitive information requires secure handling", "Please avoid sending personal identification numbers by email. Your documents need secure review."
    if has(r"refund|money back"):
        return REVIEW, "Refund records unavailable", "We’re sorry for the wait. Our team needs to check the refund status for your order."
    if has("cancel"):
        return REVIEW, "Cancellation requires staff action", "We received your cancellation request. It still needs to be processed."
    if has("installation"):
        return REVIEW, "Installation policy unavailable", "Please share the brand and model so our team can check installation options."
    if not row:
        reason = "Unknown ticket" if re.fullmatch(r"SR-\d{5}", key or "") else "Missing, ambiguous or malformed ticket"
        return REVIEW, reason, "Please check and resend your full service ticket number."
    if count > 1 or has(r"again|following up|still waiting"):
        return REVIEW, "First follow-up requires review", "Sorry for the wait. Our team needs to recheck your visit details."
    if row["status"] == "unassigned":
        draft = ("Abhi technician assign nahi hua hai. Visit ki date abhi available nahi hai."
                 if lang == "hi" else "No technician or visit date has been assigned yet.")
        return REVIEW, "Unassigned ticket", draft

    # Allow only known, neutral subject and body patterns. Unknown wording goes to staff.
    normalized = ID.sub(lambda m: m[1] + "-" + m[2], text)
    body = re.sub(r"[^\w-]+", " ", normalized.replace(" - ", " ")).strip()
    subject = r"(?:status of my service request|when will my service happen ticket sr-\d+|status|service request status|technician visit|service request)"
    if row["status"] in ("scheduled", "awaiting_part") and re.fullmatch(subject + " (?:" + PLAIN + ")", body):
        return AUTO, "Plain status request, " + row["status"], render(row, lang)
    return REVIEW, "Needs manual verification", None


def process(data):
    tickets = {r["ticket"]: r for r in data["open_tickets_export"]["tickets"]}
    messages = sorted((inspect_message(m, tickets) for m in data["inbox"]), key=lambda x: x[1])
    threads = defaultdict(list)
    results = []
    for mid, received, text, key, row, lang in messages:
        case = key if row else mid
        thread = threads[case]
        route, reason, draft = decide(text, key, row, received, len(thread)+1, lang)
        check = "N/A"
        if route == AUTO:
            if validate(draft, row, lang):
                check = "PASS"
            else:
                route, reason, draft, check = REVIEW, "Template validation failed", None, "FAIL"
        item = dict(id=mid, case_id=case, route=route, reason=reason, ticket_found=bool(row),
                    draft_reply=draft, validator_result=check,
                    secure_handling=bool(re.search(r"aadhaar|\[redacted\]", text)))
        thread.append(item)
        results.append(item)

    for thread in threads.values():
        if len(thread) > 1 and any(m["route"] == HUMAN for m in thread):
            primary = thread[-1]
            reasons = ". ".join(dict.fromkeys(m["reason"] for m in thread if m["route"] == HUMAN))
            for m in thread:
                m.update(route=HUMAN, reason=f"Grouped under {primary['id']}. {reasons}",
                         draft_reply=None, validator_result="N/A")
            primary["draft_reply"] = "We’re sorry you’ve had to follow up. Our team needs to check the latest status of your visit."
    return results

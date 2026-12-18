"""Only complete approved sentences can pass, including in Hinglish."""
import re
from datetime import date, time

PII = re.compile(r"(?<!\d)(?:\d[ -]?){12}(?!\d)|(?:\+?91[ -]?)?[6-9](?:[ -]?\d){9}\b|[\w.+-]+@[\w.-]+")
BANNED = re.compile(r"guarantee|refund approved|cancelled|confirmed|pakka", re.I)

SCHEDULE = {
    "en": "Your visit for {ticket} is scheduled for {visit_date}, {slot} IST.",
    "hi": "Namaste! Aapke ticket {ticket} ki visit {visit_date} ko {slot} IST ke liye scheduled hai.",
}
PART = {
    "en": "Your request {ticket} is awaiting a part. No visit date is listed.",
    "hi": "Ticket {ticket} ke liye part ka intezaar hai. Abhi visit ki date nahi di gayi hai.",
}


def render(row, lang):
    template = PART if row["status"] == "awaiting_part" else SCHEDULE
    return template[lang].format(**row)


def validate(text, row, lang):
    if not row or not text or PII.search(text) or BANNED.search(text):
        return False
    if not re.fullmatch(r"SR-[0-9]{5}", row["ticket"]):
        return False
    day, slot = row.get("visit_date"), row.get("slot")
    if row["status"] == "awaiting_part":
        return day is None and slot is None and text == PART[lang].format(**row)
    if row["status"] != "scheduled" or not day or not slot:
        return False
    try:
        start, end = slot.split("-")
        if date.fromisoformat(day).isoformat() != day or not re.fullmatch(r"\d\d:\d\d-\d\d:\d\d", slot):
            return False
        if time.fromisoformat(start) >= time.fromisoformat(end):
            return False
    except ValueError:
        return False
    return text == SCHEDULE[lang].format(**row)

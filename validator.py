"""Only complete approved sentences can pass, including in Hinglish."""

import re
from datetime import date, time

from rules import PII

BANNED = re.compile(r"guarantee|refund approved|cancelled|confirmed|pakka", re.I)

SCHEDULE = {
    "en": "Your visit for {ticket} is scheduled for {when}.",
    "hi": "Namaste! Aapke ticket {ticket} ki visit {when} ke liye scheduled hai.",
}
PART = {
    "en": "Your request {ticket} is awaiting a part. No visit date is listed.",
    "hi": "Ticket {ticket} ke liye part ka intezaar hai. Abhi visit ki date nahi di gayi hai.",
}


def friendly(day, slot):
    d = date.fromisoformat(day)
    weekday = "Mon Tue Wed Thu Fri Sat Sun".split()[d.weekday()]
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[d.month - 1]
    a, b = map(time.fromisoformat, slot.split("-"))

    def clock(t):
        return str(t.hour % 12 or 12) + (f":{t.minute:02}" if t.minute else "")

    period = lambda t: "am" if t.hour < 12 else "pm"
    start = clock(a) + (" " + period(a) if period(a) != period(b) else "")
    return f"{weekday} {d.day} {month} {d.year}, {start}–{clock(b)} {period(b)} IST"


def render(row, lang):
    template = PART if row["status"] == "awaiting_part" else SCHEDULE
    return template[lang].format(
        ticket=row["ticket"],
        when=friendly(row["visit_date"], row["slot"]) if template is SCHEDULE else "",
    )


def validate(text, row, lang):
    if (
        not row
        or not text
        or PII.search(re.sub(r"\d{4}-\d\d-\d\d, \d\d:\d\d-\d\d:\d\d", "", text))
        or BANNED.search(text)
    ):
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
        if date.fromisoformat(day).isoformat() != day or not re.fullmatch(
            r"\d\d:\d\d-\d\d:\d\d", slot
        ):
            return False
        if time.fromisoformat(start) >= time.fromisoformat(end):
            return False
    except ValueError:
        return False
    return text == SCHEDULE[lang].format(ticket=row["ticket"], when=friendly(day, slot))

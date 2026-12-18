from collections import defaultdict
from datetime import datetime, timedelta, timezone, time
import os
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from security import owns, Limits
from rules import RULES, automated, clean, mask, references, plain
from validator import render, validate

AUTO, REVIEW, HUMAN, SKIP = ROUTES = (
    "AUTO_SEND",
    "DRAFT_FOR_REVIEW",
    "ESCALATE_HUMAN",
    "NO_REPLY",
)
SLA = {"P0": 15, "P1": 60, "P2": 240, "P3": 480, "P4": None}
ZONE = os.getenv("BUSINESS_TZ", "Asia/Kolkata")
try:
    BUSINESS = ZoneInfo(ZONE)
except ZoneInfoNotFoundError:
    if ZONE != "Asia/Kolkata":
        raise
    BUSINESS = timezone(timedelta(hours=5, minutes=30))
MAX_AGE = timedelta(minutes=int(os.getenv("MAX_EXPORT_MINUTES", "600")))
WINDOW = timedelta(minutes=5)


class Invalid(ValueError):
    pass


def aware(value):
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise Invalid("NAIVE_DATETIME")
    return instant.astimezone(timezone.utc)


def visit(row):
    slot = row.get("slot")
    if not isinstance(slot, str) or not re.fullmatch(r"\d\d:\d\d-\d\d:\d\d", slot):
        raise Invalid("INVALID_SLOT")
    start, end = map(time.fromisoformat, slot.split("-"))
    if start >= end:
        raise Invalid("INVALID_SLOT")
    day = datetime.strptime(row["visit_date"], "%Y-%m-%d").date()
    return datetime.combine(day, start, BUSINESS)


def index(export):
    tickets = {}
    for row in export["tickets"]:
        if not isinstance(row, dict) or not isinstance(row.get("ticket"), str):
            raise Invalid("INVALID_EXPORT")
        key = row["ticket"]
        tickets[key] = row if tickets.get(key, row) == row else None
    return tickets


def decision(route, reason, priority="P3", draft=None, phrase="", check="N/A"):
    return dict(
        route=route,
        reason=reason,
        priority=priority,
        sla_minutes=SLA[priority],
        draft_reply=draft,
        matched_phrase=phrase,
        validator_result=check,
    )


def decide(text, row, received, stamp, count, lang, secure, verified):
    for rule, priority in (("safety", "P0"), ("abuse", "P0"), ("legal", "P1")):
        hit = RULES[rule].search(text)
        if hit:
            return decision(
                HUMAN, f"{rule.title()} concern — {hit[0]}", priority, phrase=hit[0]
            )
    if row:
        status = row["status"]
        if not isinstance(status, str) or not status.strip():
            raise Invalid("INVALID_STATUS")
        if status == "closed":
            return decision(HUMAN, "Closed case needs verification", "P1")
        if status == "scheduled" and received >= visit(row):
            return decision(HUMAN, "Visit window already started", "P1")
    if count >= 3:
        return decision(HUMAN, "Second or later follow-up", "P2")
    for rule, team in (
        ("invoice", "Accounts Payable"),
        ("sales", "Business Development"),
    ):
        if hit := RULES[rule].search(text):
            return decision(SKIP, "Forward to " + team, "P4", phrase=hit[0].split()[0])
    if secure:
        return decision(
            REVIEW,
            "Secure document review",
            draft="Please avoid sending identity numbers by email.",
        )
    for rule, reason, draft in [
        (
            "refund",
            "Refund records unavailable",
            "We’re sorry for the wait. Our team needs to check your refund status.",
        ),
        (
            "cancel",
            "Cancellation needs staff action",
            "We received your cancellation request. It still needs to be processed.",
        ),
        (
            "install",
            "Installation policy unavailable",
            "Please share the brand and model so we can check installation options.",
        ),
    ]:
        if hit := RULES[rule].search(text):
            return decision(REVIEW, reason, draft=draft, phrase=hit[0])
    if not row:
        return decision(
            REVIEW,
            "No unique ticket match",
            draft="Please check and resend your full service ticket number.",
        )
    if count > 1 or RULES["chaser"].search(text):
        return decision(
            REVIEW,
            "First follow-up",
            "P2",
            "Sorry for the wait. We need to recheck the visit details.",
        )
    if status == "unassigned":
        return decision(
            REVIEW,
            "Unassigned ticket",
            draft=(
                "Abhi technician assign nahi hua hai. Visit ki date abhi available nahi hai."
                if lang == "hi"
                else "No technician or visit date has been assigned yet."
            ),
        )
    if not timedelta() <= received - stamp <= MAX_AGE:
        return decision(REVIEW, "Export outside freshness window")
    if status in ("scheduled", "awaiting_part") and plain(text):
        if not verified:
            return decision(REVIEW, "Verify sender against ticket owner")
        row = {key: row[key] for key in ("ticket", "status", "visit_date", "slot")}
        draft = render(row, lang)
        if validate(draft, row, lang):
            return decision(
                AUTO, "Plain status request, " + status, draft=draft, check="PASS"
            )
        return decision(REVIEW, "Template validation failed", check="FAIL")
    return decision(REVIEW, "Needs manual verification")


def consolidate(thread):
    if len(thread) < 2 or not any(m["route"] == HUMAN for m in thread):
        return
    first = min((m for m in thread if m["route"] == HUMAN), key=lambda m: m["priority"])
    primary = thread[-1]
    reason = f"Grouped under {primary['id']}. {first['reason']}"
    for m in thread:
        m.update(
            decision(HUMAN, reason, first["priority"], phrase=first["matched_phrase"])
        )
    primary["draft_reply"] = (
        "Your safety is our priority. This needs urgent staff attention."
        if first["priority"] == "P0"
        else "We’re sorry you’ve had to follow up. Our team needs to check the latest status."
    )


def process(data):
    limits = Limits()
    threads, seen, recent = defaultdict(list), {}, {}
    results, pending = [], []
    for i, msg in enumerate(data.get("inbox") or []):
        mid = f"invalid-{i + 1}"
        try:
            if (
                not isinstance(msg, dict)
                or not isinstance(msg.get("id"), str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", msg["id"])
            ):
                raise Invalid("INVALID_ID")
            mid = msg["id"]
            received = aware(msg["received"])
            text = mask(clean(msg["subject"] + "\n" + msg["body"]))
            pending.append((received, mid, msg, text))
        except Exception as exc:
            results.append(failure(mid, exc))
    if not pending:
        return results
    try:
        export = data["open_tickets_export"]
        tickets = index(export)
        stamp = aware(export["exported_at"])
    except Exception as exc:
        return results + [failure(mid, exc) for _, mid, _, _ in pending]

    for received, mid, msg, text in sorted(pending, key=lambda item: item[0]):
        try:
            sender = (msg.get("sender") or "").strip().casefold()
            fingerprint = sender, " ".join(text.split())
            if mid in seen:
                previous, original = seen[mid]
                if original != msg:
                    previous.update(
                        decision(HUMAN, "Conflicting message ID — safety review", "P0")
                    )
                    previous.update(error_code="ID_CONFLICT", secure_handling=True)
                continue
            if (
                sender
                and fingerprint in recent
                and received - recent[fingerprint] <= WINDOW
            ):
                continue
            recent[fingerprint] = received
            ids = references(text)
            key = (
                next(iter(ids["SR"]))
                if len(ids["SR"]) == 1 and len(ids["KH"]) <= 1
                else None
            )
            if key in tickets and tickets[key] is None:
                raise Invalid("CONFLICTING_TICKET")
            row = tickets.get(key)
            loop = automated(msg)
            case = key if row and not loop else mid
            lang = "hi" if re.search(r"\b(kab|mera|aayega|batao)\b", text) else "en"
            secure = bool(RULES["document"].search(text))
            limit = limits.check(sender, received, ids["SR"])
            outcome = (
                decision(SKIP, "Automated mail suppressed", "P4")
                if loop
                else decide(
                    text,
                    row,
                    received,
                    stamp,
                    len(threads[case]) + 1,
                    lang,
                    secure,
                    owns(sender, row) and "<" not in msg["subject"] + msg["body"],
                )
            )
            if outcome["route"] not in (SKIP, HUMAN):
                if limit and sender:
                    outcome = decision(HUMAN, limit, "P1")

            item = dict(
                id=mid,
                case_id=case,
                ticket_found=bool(row),
                secure_handling=secure,
                received=received.isoformat(),
                error_code=None,
                **outcome,
            )
            if row and not loop:
                threads[case].append(item)
            seen[mid] = item, msg
            results.append(item)
        except Exception as exc:
            results.append(failure(mid, exc))
    for thread in threads.values():
        consolidate(thread)
    return results


def failure(mid, exc):
    code = str(exc) if isinstance(exc, Invalid) else type(exc).__name__
    return dict(
        id=mid,
        case_id=mid,
        ticket_found=False,
        secure_handling=True,
        received=None,
        error_code=code,
        **decision(HUMAN, "Input error — " + code, "P1"),
    )

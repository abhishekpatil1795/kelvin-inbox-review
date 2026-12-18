"""Batch limits and the only entry point for a future delivery adapter."""

import os
import re
from collections import defaultdict
from datetime import timedelta

from rules import references, clean


def owns(sender, row):
    return bool(
        row
        and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", sender)
        and sender == (row.get("owner") or "").strip().casefold()
    )


class Limits:
    def __init__(self):
        self.history = defaultdict(list)

    def check(self, sender, received, ids):
        if not sender:
            return "Sender unavailable"
        events = self.history[sender]
        events[:] = [
            (t, refs) for t, refs in events if received - t < timedelta(minutes=10)
        ]
        events.append((received, ids))
        if len(set().union(*(refs for _, refs in events))) >= 3:
            return "Possible ticket enumeration"
        if len(events) > 5:
            return "Sender rate limit"
        return ""


def paused():
    return os.getenv("DELIVERY_PAUSED", "1") != "0"


def dispatch(message, candidate, *, fetch_live, deliver, now):
    """Trusted adapters must read current owner, ticket, history and sender limits atomically.
    Demo never calls this. Require a fresh, complete read including the current message.
    """
    from pipeline import process, AUTO, aware

    if paused() or candidate.get("route") != AUTO:
        return False
    try:
        refs = references(clean(message["subject"] + " " + message["body"]))["SR"]
        if refs != {candidate["case_id"]} or message["id"] != candidate["id"]:
            return False
        snapshot = fetch_live(candidate["case_id"], message["sender"])
        if snapshot["complete"] is not True or snapshot["rate_allowed"] is not True:
            return False
        instant = aware(now())
        stamp = aware(snapshot["open_tickets_export"]["exported_at"])
        if not timedelta() <= instant - stamp <= timedelta(seconds=30):
            return False
        if snapshot["inbox"] != [message] or aware(message["received"]) > instant:
            return False
        current = dict(message, received=instant.isoformat())
        (checked,) = process(dict(snapshot, inbox=[current]))
        if (
            checked["route"] != AUTO
            or checked["draft_reply"] != candidate["draft_reply"]
        ):
            return False
    except Exception:
        return False
    if paused():
        return False
    deliver(current["sender"], checked["draft_reply"], checked["id"])
    return True

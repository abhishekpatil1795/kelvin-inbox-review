"""Append-only review history for isolated browsers. No delivery integration."""

import hashlib
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timezone
from http.cookies import SimpleCookie
from pathlib import Path

from rules import mask

SCHEMA = """CREATE TABLE IF NOT EXISTS kelvin_review_events (
    workspace TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    recorded_at TEXT NOT NULL,
    event TEXT NOT NULL,
    PRIMARY KEY (workspace, revision)
)"""
TEAMS = ("Unassigned", "Customer care", "Safety desk", "Field operations", "Billing")
CODES = {
    "AUTO_SEND": "AUTO",
    "DRAFT_FOR_REVIEW": "REVIEW",
    "ESCALATE_HUMAN": "HUMAN",
    "NO_REPLY": "SKIP",
}


class Rejected(Exception):
    def __init__(self, message, status="400 Bad Request"):
        self.status = status
        super().__init__(message)


@contextmanager
def transaction():
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg

        with psycopg.connect(url, connect_timeout=8) as db:
            db.execute("SET LOCAL statement_timeout = 5000")
            db.execute(SCHEMA)
            yield db, "%s"
    else:
        if os.getenv("RENDER"):
            raise RuntimeError("Missing review storage")
        path = Path(
            os.getenv(
                "REVIEW_DB", Path(__file__).parent / "outputs" / "reviews.sqlite3"
            )
        )
        path.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(SCHEMA)
            yield db, "?"


def baseline(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["case_id"], []).append(row)
    states = {}
    for case, messages in grouped.items():
        top = min(messages, key=lambda r: r["priority"])
        states[case] = {
            "code": CODES[top["route"]],
            "team": TEAMS[0],
            "urgent": False,
            "edited": False,
            "draft": messages[-1]["draft_reply"] or "",
            "changed": False,
            "time": None,
        }
    return states


def command(body, states, initial):
    """Allow only named transitions, never a client-supplied case state."""
    name = body.get("action")
    if name == "undo":
        return {"action": "undo"}
    ids = body.get("cases")
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= len(states)
        or any(not isinstance(k, str) or k not in states for k in ids)
        or len(set(ids)) != len(ids)
    ):
        raise Rejected("Choose valid cases.")
    if name not in ("assign", "escalate", "urgent", "approve", "edit"):
        raise Rejected("Unknown action.")
    if len(ids) > 1 and name not in ("assign", "escalate"):
        raise Rejected("Select one case.")
    event = {"action": name, "cases": ids}
    case = ids[0]
    state = states[case]
    if name == "assign":
        if body.get("team") not in TEAMS:
            raise Rejected("Choose a listed team.")
        event["team"] = body["team"]
    if name in ("edit", "approve") and initial[case]["code"] == "SKIP":
        raise Rejected("This case is marked no reply.")
    if name == "approve" and (
        not state["draft"].strip() or state["code"] not in ("AUTO", "REVIEW")
    ):
        raise Rejected("This draft cannot be approved.")
    if name == "edit":
        draft = body.get("draft")
        if not isinstance(draft, str) or len(draft) > 2000 or "\x00" in draft:
            raise Rejected("Use up to 2,000 characters.")
        if mask(draft) != draft:
            raise Rejected(
                "Remove contact details and personal identifiers before saving."
            )
        event["draft"] = draft
    if name in ("approve", "escalate", "urgent"):
        ms = body.get("ms", 0)
        if type(ms) is not int or not 0 <= ms <= 86400000:
            raise Rejected("Invalid handling time.")
        event["ms"] = ms
    return event


def apply(event, states, stack, revision):
    name = event["action"]
    if name == "undo":
        if not stack:
            raise Rejected("Nothing left to undo.")
        target, previous = stack.pop()
        states.update(previous)
        return {"action": name, "cases": list(previous), "target": target}
    stack.append((revision, {key: states[key].copy() for key in event["cases"]}))
    for key in event["cases"]:
        state = states[key]
        if name == "assign":
            state["team"] = event["team"]
        elif name == "edit":
            state.update(draft=event["draft"], edited=True, time=None)
            if state["code"] != "HUMAN":
                state["code"] = "REVIEW"
        elif name == "approve":
            state.update(code="DONE", time=event["ms"])
        else:
            state.update(code="HUMAN", changed=True, time=event["ms"])
            state["urgent"] |= name == "urgent"
    return event


def journal(workspace, rows, body=None):
    initial = baseline(rows)
    states = {k: v.copy() for k, v in initial.items()}
    audit, stack = [], []

    def record(rev, stamp, event):
        entry = apply(event, states, stack, rev)
        audit.append(dict(entry, revision=rev, at=stamp))

    with transaction() as (db, bind):
        for rev, stamp, payload in db.execute(
            f"SELECT revision,recorded_at,event FROM kelvin_review_events WHERE workspace={bind} ORDER BY revision",
            (workspace,),
        ):
            record(rev, stamp, json.loads(payload))
        if body is not None:
            if type(body.get("version")) is not int or body["version"] != len(audit):
                raise Rejected(
                    "The queue changed. Reload before saving.", "409 Conflict"
                )
            if len(audit) >= 1000:
                raise Rejected(
                    "This demo workspace has reached its limit.",
                    "429 Too Many Requests",
                )
            event = command(body, states, initial)
            rev = len(audit) + 1
            stamp = datetime.now(UTC).isoformat()
            record(rev, stamp, event)
            # Uniqueness checks concurrent updates even when two tabs read the same version.
            result = db.execute(
                f"INSERT INTO kelvin_review_events VALUES ({','.join([bind] * 4)}) ON CONFLICT DO NOTHING",
                (workspace, rev, stamp, json.dumps(event)),
            )
            if result.rowcount != 1:
                raise Rejected(
                    "The queue changed. Reload before saving.", "409 Conflict"
                )
    return {
        "version": len(audit),
        "states": states,
        "audit": audit,
        "canUndo": bool(stack),
    }


def handle(env, headers, rows):
    cookie = SimpleCookie()
    cookie.load(env.get("HTTP_COOKIE", ""))
    secure = bool(os.getenv("RENDER")) or env.get("wsgi.url_scheme") == "https"
    name = "__Host-kelvin" if secure else "kelvin_local"
    token = cookie[name].value if name in cookie else ""
    valid = re.fullmatch(r"[a-f0-9]{64}", token)
    body = None
    if env.get("REQUEST_METHOD") == "POST":
        if (
            not valid
            or env.get("HTTP_X_KELVIN_REVIEW") != "1"
            or env.get("HTTP_SEC_FETCH_SITE", "same-origin") != "same-origin"
            or env.get("CONTENT_TYPE", "").split(";")[0] != "application/json"
        ):
            raise Rejected("Reload this review workspace.", "403 Forbidden")
        try:
            size = int(env.get("CONTENT_LENGTH") or "0")
            if not 0 < size <= 16384:
                raise Rejected("Invalid request size.")
            body = json.loads(env["wsgi.input"].read(size))
            if not isinstance(body, dict):
                raise Rejected("Expected an action.")
        except (ValueError, RecursionError):
            raise Rejected("Invalid request.") from None
    elif not valid:
        token = secrets.token_hex(32)
        headers.append(
            (
                "Set-Cookie",
                f"{name}={token}; HttpOnly; Path=/; SameSite=Strict; Max-Age=2592000"
                + ("; Secure" if secure else ""),
            )
        )
    key = hashlib.sha256(token.encode()).hexdigest()
    return journal(key, rows, body)

from copy import deepcopy
import pytest
import pipeline as p
from run import reports

MSG = dict(
    id="a",
    received="2026-12-11T08:00:00+05:30",
    sender="a@example.org",
    subject="Status",
    body="SR-12345 status please",
)
ROW = dict(
    ticket="SR-12345",
    status="scheduled",
    visit_date="2026-12-11",
    slot="10:00-13:00",
    owner=MSG["sender"],
)
STAMP = "2026-12-11T07:00:00+05:30"


def batch(*messages, rows=None, stamp=STAMP):
    return dict(
        inbox=list(messages),
        open_tickets_export=dict(
            tickets=deepcopy([ROW] if rows is None else rows), exported_at=stamp
        ),
    )


def one(**changes):
    return p.process(batch(dict(MSG, **changes)))[0]


@pytest.mark.parametrize("word", "issue tissue cashback shocked crude".split())
def test_boundaries(word):
    assert one(body=word)["route"] == p.REVIEW


@pytest.mark.parametrize(
    "phrase",
    [
        "fire",
        "aag",
        "dhuan",
        "explode",
        "overheat",
        "melting",
        "electric current",
        "अग्नि",
        "आग",
        "धुआं",
        "करंट",
        "धमाका",
        "पिघलना",
        "गर्म हो रहा",
        "extra money",
        "asked for Rs. 200",
        "demanded 200 rupees",
        "पैसे मांगे",
        "harassment",
        "inappropriate behaviour",
        "छेड़छाड़",
        "badtameezi",
    ],
)
def test_immediate(phrase):
    m = one(body=phrase)
    assert (m["route"], m["priority"], m["sla_minutes"]) == (p.HUMAN, "P0", 15)


@pytest.mark.parametrize(
    "phrase", ["police", "FIR", "consumer court", "पुलिस", "उपभोक्ता अदालत"]
)
def test_legal(phrase):
    assert one(body=phrase)["priority"] == "P1"


def test_zone():
    assert one(received="2026-12-11T04:30:00Z")["route"] == p.HUMAN
    assert one(received="2026-12-11T04:29:00Z")["route"] == p.AUTO


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        dict(MSG, received="2026-12-11T08:00"),
        dict(MSG, body=None),
        dict(MSG, subject=None),
    ],
)
def test_isolation(bad):
    result = p.process(batch(bad, dict(MSG, id="b")))
    assert len(result) == 2
    assert any(m["route"] == p.HUMAN and m["error_code"] for m in result)
    assert any(m["route"] == p.AUTO for m in result)


def test_empty(tmp_path):
    reports(p.process({}), tmp_path)


@pytest.mark.parametrize("slot", [None, "oops", "11:00-10:00", "27:00-28:00"])
def test_invalid_slot(slot):
    assert p.process(batch(MSG, rows=[dict(ROW, slot=slot)]))[0]["error_code"]


def test_duplicates():
    assert (
        len(
            p.process(
                batch(MSG, MSG, dict(MSG, id="b", body=MSG["body"].upper() + "  "))
            )
        )
        == 1
    )


@pytest.mark.parametrize(
    "changes",
    [
        dict(headers={"Auto-Submitted": "auto-replied"}),
        dict(subject="OOO"),
        dict(subject="Mail delivery failed"),
    ],
)
def test_loop(changes):
    assert one(**changes)["route"] == p.SKIP


def test_conflict():
    assert p.process(batch(MSG, rows=[ROW, dict(ROW, status="closed")]))[0][
        "error_code"
    ]


def test_age():
    assert p.process(batch(MSG, stamp="2026-12-10T07:00:00Z"))[0]["route"] == p.REVIEW


def test_group():
    result = p.process(
        batch(
            dict(MSG, body="fire SR-12345"),
            dict(MSG, id="b"),
            dict(MSG, id="c", body="SR-12345 police"),
        )
    )
    assert all(m["priority"] == "P0" and "fire" in m["reason"] for m in result)
    assert "safety" in result[-1]["draft_reply"].lower()


def test_vendor():
    assert one(body="Invoice 23\npayment overdue")["route"] == p.SKIP


def test_order():
    assert one(body="KH-12345 SR-12345 refund")["ticket_found"]


@pytest.mark.parametrize(
    "pii",
    [
        "ABCDE1234F",
        "DOB 1/1/2001",
        "2345.6789.1234",
        "2345–6789–1234",
        "2345_6789_1234",
        "2345/6789/1234",
    ],
)
def test_documents(pii):
    assert one(body=pii)["secure_handling"]
    assert p.mask("SR-12345 " + pii) == "SR-12345 [REDACTED]"


def test_signature():
    assert not one(body="SR-12345\n+91 99999 99999 user@example.org")["secure_handling"]

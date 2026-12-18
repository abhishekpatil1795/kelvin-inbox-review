from test_regression import MSG, ROW, batch, one, p
import pytest


@pytest.mark.parametrize(
    "phrase",
    [
        "demanded Rs500",
        "asked for 500 Rs",
        "extra ₹500",
        "पैसे माँगे",
        "पैसे मांग रहा है",
        "छेड़छाड़",
        "एफ.आई.आर.",
    ],
)
def test_urgent_variants(phrase):
    assert one(body=phrase)["route"] == p.HUMAN


def test_conflicting_auto_reply():
    for body in ("SR-12345 status please <fire>", "SR-12345 status please <issue>"):
        assert one(body=body)["route"] != p.AUTO


def test_bad_metadata():
    assert one(sender=123)["error_code"]
    assert one(received="2026-12-11T12:00")["error_code"] == "NAIVE_DATETIME"
    assert (
        p.process(batch(MSG, stamp="2026-12-11T07:00"))[0]["error_code"]
        == "NAIVE_DATETIME"
    )
    assert p.process(batch(MSG, rows=[dict(ROW, status=None)]))[0]["error_code"]


def test_date_only_and_disabled_delivery():
    assert one(received="2026-12-11")["error_code"]
    assert one(headers={"X-Loop": "yes"})["route"] == p.SKIP


def test_contact_without_plus():
    assert not one(body="call 91 98765 43210")["secure_handling"]


def test_duplicate_conflict_no_silent_loss():
    result = p.process(batch(MSG, dict(MSG, body="fire SR-12345")))
    assert not any(m["route"] == p.AUTO for m in result)
    assert any(m["route"] == p.HUMAN for m in result)

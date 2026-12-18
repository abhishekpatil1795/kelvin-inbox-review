import pytest
import security
from test_regression import batch, MSG, ROW, one, p


@pytest.mark.parametrize("sender", ["", None, "someone@example.org"])
def test_owner(sender):
    assert one(sender=sender)["route"] == p.REVIEW
    assert one(sender=sender)["draft_reply"] is None


def test_limits():
    messages = [dict(MSG, id=str(i), body=f"SR-{12345 + i}") for i in range(3)]
    assert "enumeration" in p.process(batch(*messages))[-1]["reason"]
    messages = [dict(MSG, id=str(i), body=f"need help {i}") for i in range(6)]
    assert "rate limit" in p.process(batch(*messages))[-1]["reason"]


def test_dispatch(monkeypatch):
    candidate = one()
    sent = []
    live = dict(batch(MSG, stamp=MSG["received"]), complete=True, rate_allowed=True)

    def send():
        return security.dispatch(
            MSG,
            candidate,
            now=lambda: MSG["received"],
            fetch_live=lambda *_: live,
            deliver=lambda *args: sent.append(args),
        )

    monkeypatch.delenv("DELIVERY_PAUSED", raising=False)
    assert not send()
    monkeypatch.setenv("DELIVERY_PAUSED", "0")
    assert send()
    live["inbox"].append(dict(MSG, id="second"))
    assert not send()
    live["inbox"].pop()
    for change in (
        dict(owner="other"),
        dict(slot="12:00-15:00"),
        dict(status="closed"),
    ):
        live["open_tickets_export"]["tickets"] = [dict(ROW, **change)]
        assert not send()
    assert len(sent) == 1

import json
from io import BytesIO

import pytest

import demo
import reviews


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setenv("REVIEW_DB", str(tmp_path / "state.db"))
    demo.snapshot.cache_clear()


def request(cookie="", body=None, **headers):
    response = []
    raw = json.dumps(body).encode()
    env = {
        "PATH_INFO": "/reviews",
        "HTTP_COOKIE": cookie,
        "REQUEST_METHOD": "GET" if body is None else "POST",
        "HTTP_X_KELVIN_REVIEW": "1",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(raw)),
        "wsgi.input": BytesIO(raw),
        **headers,
    }
    data = b"".join(
        demo.app(env, lambda status, h: response.extend([int(status[:3]), dict(h)]))
    )
    return *response, json.loads(data) if data.startswith(b"{") else data


def start():
    status, headers, payload = request()
    assert status == 200 and payload["version"] == 0
    assert "HttpOnly" in headers["Set-Cookie"]
    return headers["Set-Cookie"].split(";")[0]


def test_round_trip():
    cookie = start()
    key = "SR-40087"
    for i, change in enumerate(
        [
            {"action": "edit", "draft": "Revised"},
            {"action": "assign", "team": "Billing"},
            {"action": "approve"},
            {"action": "escalate"},
        ]
    ):
        status, _, data = request(cookie, dict(version=i, cases=[key], **change))
        assert status == 200
        demo.snapshot.cache_clear()
        assert request(cookie)[2] == data
    state = data["states"][key]
    assert (
        state["team"] == "Billing"
        and state["code"] == "HUMAN"
        and state["draft"] == "Revised"
    )
    assert [e["action"] for e in data["audit"]] == [
        "edit",
        "assign",
        "approve",
        "escalate",
    ]
    assert request(start())[2]["states"][key]["code"] == "AUTO"
    undo = request(cookie, {"version": 4, "action": "undo"})[2]
    assert undo["states"][key]["code"] == "DONE" and undo["audit"][-1]["target"] == 4
    assert len(request(cookie)[2]["audit"]) == 5


def test_bulk_and_concurrent_tabs():
    token = start()
    data = {
        "version": 0,
        "action": "assign",
        "team": "Safety desk",
        "cases": ["m11", "SR-40087"],
    }
    assert request(token, data)[0] == 200
    assert request(token, data)[0] == 409
    states = request(token)[2]["states"]
    assert all(states[k]["team"] == "Safety desk" for k in data["cases"])
    assert (
        request(token, {"version": 1, "action": "undo"})[2]["states"]["m11"]["team"]
        == "Unassigned"
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"action": "send"},
        {"action": "approve", "cases": ["m11"]},
        {"action": "assign", "team": "fake"},
        {"action": "edit", "draft": "a" * 2001},
        {"action": "approve", "cases": ["m06"]},
        {"action": "edit", "draft": "person@example.org"},
        {"action": "edit", "draft": "2345 6789 1234"},
        {"action": "escalate", "cases": ["m11", "invalid"]},
        {"action": "undo"},
    ],
)
def test_no_invalid_events(bad):
    token = start()
    assert request(token, {"version": 0, "cases": ["SR-40087"], **bad})[0] == 400
    assert request(token)[2]["version"] == 0


def test_cross_site_and_failed_storage(monkeypatch):
    token = start()
    data = {"version": 0, "action": "urgent", "cases": ["SR-40087"]}
    assert request("", data)[0] == 403
    assert request(token, data, HTTP_SEC_FETCH_SITE="cross-site")[0] == 403
    assert request(token, data, HTTP_X_KELVIN_REVIEW="")[0] == 403
    assert request(token, data, CONTENT_LENGTH="90000")[0] == 400
    assert request(token, data)[2]["states"]["SR-40087"]["urgent"]

    def fail():
        raise OSError("Do not expose this")

    monkeypatch.setattr(reviews, "transaction", fail)
    status, _, body = request(token)
    assert status == 503 and b"expose" not in body

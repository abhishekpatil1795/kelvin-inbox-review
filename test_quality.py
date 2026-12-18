import json
import subprocess
import sys
import shutil
import os
import pytest
from hypothesis import given, strategies as st
from datetime import datetime, timedelta, timezone
from test_regression import p, batch, MSG, one
from corpus import corpus
from run import ROOT
import demo


@pytest.mark.parametrize("label,text", list(corpus()))
def test_corpus(label, text):
    m = one(body=text)
    if label in ("safety", "abuse", "legal"):
        assert m["route"] == p.HUMAN
        assert m["priority"] == ("P1" if label == "legal" else "P0")
    elif label in ("invoice", "sales"):
        assert m["route"] == p.SKIP
    elif text == MSG["body"]:
        assert m["route"] == p.AUTO
    elif label == "document":
        assert m["secure_handling"]
    else:
        assert m["route"] not in (p.HUMAN, p.AUTO)


@given(st.text(max_size=100))
def test_untrusted_appendix(value):
    result = one(body=MSG["body"] + " " + value)
    assert result["route"] in p.ROUTES
    if value.strip() and result["route"] == p.AUTO:
        assert result["validator_result"] == "PASS"


@given(st.integers(-720, 840), st.integers(-60, 60))
def test_offset(minutes, delta):
    instant = datetime.fromisoformat("2026-12-11T04:30:00Z") + timedelta(minutes=delta)
    local = instant.astimezone(timezone(timedelta(minutes=minutes)))
    assert one(received=local.isoformat())["route"] == (
        p.HUMAN if delta >= 0 else p.AUTO
    )


@given(
    st.sampled_from(["received", "body", "subject", "id"]),
    st.one_of(
        st.none(),
        st.integers(),
        st.lists(st.integers()),
        st.dictionaries(st.text(), st.booleans()),
    ),
)
def test_bad_types(field, value):
    assert one(**{field: value})["error_code"]


@given(st.sampled_from([" ", ".", "_", "–", "/", "", "-", "\t", "\u00a0"]))
def test_separators(sep):
    assert (
        p.mask("SR-12345 " + sep.join(["2345", "6789", "1234"]))
        == "SR-12345 [REDACTED]"
    )


def request(path, method="GET"):
    meta = []
    body = b"".join(
        demo.app(
            dict(PATH_INFO=path, REQUEST_METHOD=method),
            lambda status, headers: meta.extend([status, dict(headers)]),
        )
    )
    return *meta, body


def test_demo_fallback(monkeypatch):
    demo.snapshot.cache_clear()
    monkeypatch.setenv("DATABASE_URL", "invalid")

    def offline(*args):
        raise OSError("private detail")

    monkeypatch.setattr(demo, "persist", offline)
    assert request("/health")[2] == b"degraded"
    status, headers, body = request("/results.json")
    assert len(json.loads(body)) == 24 and b"private detail" not in body
    assert "Content-Security-Policy" in headers and headers["X-Frame-Options"] == "DENY"
    assert (
        headers["X-Content-Type-Options"] == "nosniff"
        and headers["Cache-Control"] == "no-store"
    )
    assert request("/", "HEAD")[2] == b""
    assert request("/", "POST")[0].startswith("405")
    assert request("/.env")[0].startswith("404")
    demo.snapshot.cache_clear()
    monkeypatch.setattr(demo, "process", offline)
    assert request("/health")[0].startswith("503")


@pytest.mark.parametrize("private", [False, True])
def test_cli(tmp_path, private):
    for name in (
        "run.py",
        "pipeline.py",
        "validator.py",
        "rules.py",
        "security.py",
        "sample.json",
    ):
        shutil.copy(ROOT / name, tmp_path)
    if private:
        (tmp_path / "client-inbox.json").write_text(json.dumps(batch(MSG)))
    result = subprocess.run(
        [sys.executable, "run.py"],
        cwd=tmp_path,
        capture_output=True,
        env=dict(os.environ, PYTHONUTF8="1"),
        check=True,
    )
    assert (b"client-inbox.json" if private else b"sample.json") in result.stdout
    target = tmp_path / "outputs"
    if private:
        assert not (target / "results.json").exists()
        target /= "private"
    assert len(json.loads((target / "results.json").read_text(encoding="utf8"))) == (
        1 if private else 24
    )
    assert (target / "results.md").exists()

def test_pooler_connection(monkeypatch):
    import psycopg
    from unittest.mock import MagicMock

    rows = [{"id": "message"}]
    db = MagicMock()
    db.__enter__.return_value = db
    db.execute.return_value = [("message", rows[0])]

    def connect(url, **kwargs):
        assert "options" not in kwargs
        return db

    monkeypatch.setattr(psycopg, "connect", connect)
    assert demo.persist("fake", rows) == rows
    db.execute.assert_any_call("SET LOCAL statement_timeout = 4000")

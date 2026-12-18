"""Review-only WSGI app. No network access until a request needs the snapshot."""

import json
import os
from functools import lru_cache

import reviews
from run import ROOT, process

ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
HEADERS = [
    (
        "Content-Security-Policy",
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'",
    ),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Cache-Control", "no-store"),
    ("Referrer-Policy", "no-referrer"),
]


def persist(url, rows):
    import psycopg

    with psycopg.connect(url, connect_timeout=8) as db:
        # The pooled endpoint rejects startup options. Scope the limit to this transaction.
        db.execute("SET LOCAL statement_timeout = 4000")
        db.execute(
            "CREATE TABLE IF NOT EXISTS kelvin_demo (id text PRIMARY KEY, result jsonb NOT NULL)"
        )
        with db.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO kelvin_demo VALUES (%s, %s)
                ON CONFLICT (id) DO UPDATE SET result = excluded.result""",
                [(row["id"], json.dumps(row)) for row in rows],
            )
        saved = dict(
            db.execute(
                "SELECT id,result FROM kelvin_demo WHERE id = ANY(%s)",
                ([r["id"] for r in rows],),
            )
        )
        if any(saved.get(r["id"]) != r for r in rows):
            raise ValueError("Snapshot mismatch")
        return [saved[r["id"]] for r in rows]


@lru_cache(maxsize=1)
def snapshot():
    data = json.loads((ROOT / "sample.json").read_text(encoding="utf8"))
    rows = process(data)
    if (
        not rows
        or len(rows) != len(data["inbox"])
        or any(r["error_code"] for r in rows)
    ):
        raise ValueError("Invalid fixture")
    degraded = False
    if url := os.getenv("DATABASE_URL"):
        try:
            rows = persist(url, rows)
        except Exception:
            degraded = True
    return rows, data, degraded


def response(path):
    if path in ASSETS:
        name, mime = ASSETS[path]
        return "200 OK", mime, (ROOT / name).read_bytes()
    if path not in ("/results.json", "/health", "/snapshot.json"):
        return "404 Not Found", "text/plain", b"Not found"
    rows, data, degraded = snapshot()
    if path == "/health":
        if not rows or not all(
            (ROOT / name).stat().st_size for name, _ in ASSETS.values()
        ):
            raise ValueError("Not ready")
        return "200 OK", "text/plain", b"degraded" if degraded else b"ok"
    payload = rows if path == "/results.json" else {"results": rows, **data}
    return "200 OK", "application/json", json.dumps(payload).encode()


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET")
    headers = HEADERS.copy()
    actions = environ["PATH_INFO"] == "/reviews"
    allowed = ("GET", "HEAD", "POST") if actions else ("GET", "HEAD")
    if method not in allowed:
        status, mime, body = (
            "405 Method Not Allowed",
            "text/plain",
            b"Method not allowed",
        )
        headers.append(("Allow", ", ".join(allowed)))
    else:
        try:
            if actions:
                payload = reviews.handle(environ, headers, snapshot()[0])
                status, mime, body = (
                    "200 OK",
                    "application/json",
                    json.dumps(payload).encode(),
                )
            else:
                status, mime, body = response(environ["PATH_INFO"])
        except reviews.Rejected as error:
            status, mime, body = (
                error.status,
                "application/json",
                json.dumps({"error": str(error)}).encode(),
            )
        except Exception:
            status, mime, body = "503 Service Unavailable", "text/plain", b"Unavailable"
    start_response(
        status,
        headers
        + [
            ("Content-Type", mime + "; charset=utf-8"),
            ("Content-Length", str(len(body))),
        ],
    )
    return [b"" if method == "HEAD" else body]


if __name__ == "__main__":
    from wsgiref.simple_server import make_server

    make_server("127.0.0.1", 8000, app).serve_forever()

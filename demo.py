"""Read-only demo. Only the bundled sanitized fixture is ever published."""
import os
import json
from run import ROOT, process

url = os.getenv("DATABASE_URL")
rows = process(json.loads((ROOT / "sample.json").read_text(encoding="utf8")))
if url:
    import psycopg
    with psycopg.connect(url, connect_timeout=10) as db:
        db.execute("CREATE TABLE IF NOT EXISTS kelvin_demo (id text PRIMARY KEY, result jsonb NOT NULL)")
        for row in rows:
            db.execute("""INSERT INTO kelvin_demo VALUES (%s, %s)
                          ON CONFLICT (id) DO UPDATE SET result = excluded.result""",
                       (row["id"], json.dumps(row)))
        rows = [r[0] for r in db.execute("SELECT result FROM kelvin_demo WHERE id = ANY(%s) ORDER BY id",
                                        ([m["id"] for m in rows],))]

pages = {
    "/": ("text/html", (ROOT / "index.html").read_bytes()),
    "/results.json": ("application/json", json.dumps(rows).encode()),
    "/health": ("text/plain", b"Neon snapshot" if url else b"Local snapshot"),
}


def app(environ, start_response):
    path = environ["PATH_INFO"]
    mime, body = pages.get(path, ("text/plain", b"Not found"))
    start_response("200 OK" if path in pages else "404 Not Found",
                   [("Content-Type", mime + "; charset=utf-8"), ("Content-Length", str(len(body)))])
    return [body]


if __name__ == "__main__":
    from wsgiref.simple_server import make_server
    make_server("127.0.0.1", 8000, app).serve_forever()

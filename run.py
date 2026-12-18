import json
from pathlib import Path
from pipeline import process, ROUTES

ROOT = Path(__file__).parent
SOURCE = ROOT / "client-inbox.json"
if not SOURCE.exists():
    SOURCE = ROOT / "sample.json"


def reports(rows, folder):
    folder.mkdir(exist_ok=True, parents=True)
    summary = " | ".join(
        f"{route} {sum(m['route'] == route for m in rows)}" for route in ROUTES
    )
    (folder / "results.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf8"
    )
    lines = [
        "# Kelvin inbox review",
        "",
        summary,
        "",
        " | ".join(rows[0] if rows else ["id", "route"]),
        " | ".join(["---"] * (len(rows[0]) if rows else 2)),
    ]
    lines.extend(
        " | ".join(str(x) if x is not None else "—" for x in m.values()) for m in rows
    )
    (folder / "results.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print(summary)


if __name__ == "__main__":
    folder = ROOT / "outputs"
    if SOURCE.name != "sample.json":
        folder /= "private"
    print(f"Source {SOURCE.name} -> {folder.relative_to(ROOT)}")
    reports(process(json.loads(SOURCE.read_text(encoding="utf8"))), folder)

import json
import re
import pipeline
from pipeline import AUTO, REVIEW, HUMAN, SKIP, process
from run import ROOT, reports
from validator import validate, PII

data = json.loads((ROOT / "sample.json").read_text(encoding="utf8"))
rows = {m["id"]: m for m in process(data)}
tickets = {r["ticket"]: r for r in data["open_tickets_export"]["tickets"]}


def test_privacy(tmp_path, capsys, monkeypatch):
    synthetic = "2345 6789 1234"
    fixture = json.loads(json.dumps(data))
    fixture["inbox"][7]["body"] = "Aadhaar " + synthetic + " SR-40141"
    calls = []

    def spy(row, lang):
        calls.append((row, lang))
        return pipeline_render(row, lang)

    pipeline_render = pipeline.render
    monkeypatch.setattr(pipeline, "render", spy)
    result = process(fixture)
    reports(result, tmp_path)
    assert result[7]["secure_handling"] and result[7]["route"] == REVIEW
    output = capsys.readouterr()
    combined = str(calls) + output.out + output.err
    combined += "".join(p.read_text(encoding="utf8") for p in tmp_path.iterdir())
    assert synthetic.replace(" ", "") not in combined.replace(" ", "")
    assert "SR-40141" not in str(calls)
    assert not any(PII.search(m["body"]) for m in data["inbox"])


def test_urgent():
    assert rows["m11"]["route"] == rows["m20"]["route"] == HUMAN


def test_no_fuzzy_matching():
    for mid in ["m14", "m21"]:
        assert not rows[mid]["ticket_found"]
        assert not re.search(r"\d|tomorrow|today", rows[mid]["draft_reply"])


def test_single_case():
    thread = [rows[k] for k in ("m01", "m07", "m15")]
    assert {r["case_id"] for r in thread} == {"SR-40112"}
    assert all(r["route"] == HUMAN for r in thread)
    assert [r["id"] for r in thread if r["draft_reply"]] == ["m15"]


def test_validator_attacks():
    row = tickets["SR-40133"]
    good = rows["m24"]["draft_reply"]
    for bad in [
        good.replace("14 Dec", "15 Dec"),
        good.replace("5 pm", "6 pm"),
        good.replace("40133", "40134"),
        good.replace("scheduled", "confirmed"),
        good.replace("14 Dec", "kal"),
        good.replace("14 Dec", "pandrah December"),
    ]:
        assert bad != good and not validate(bad, row, "hi")
    for extra in (
        "kal",
        "pakka",
        "guarantee",
        "refund approved",
        "cancelled",
        "2345 6789 1234",
        "3 baje",
        "2026-12-15",
    ):
        assert not validate(good + " " + extra, row, "hi")
    assert not validate(
        rows["m10"]["draft_reply"] + " Tomorrow.", tickets["SR-40102"], "en"
    )


def test_auto_facts():
    for m in rows.values():
        if m["route"] == AUTO:
            original = next(msg for msg in data["inbox"] if msg["id"] == m["id"])
            (digits,) = re.findall(
                r"\bsr[- ](\d{5})\b", original["subject"] + " " + original["body"], re.I
            )
            r = next(
                ticket
                for ticket in data["open_tickets_export"]["tickets"]
                if ticket["ticket"] == "SR-" + digits
            )
            assert original["sender"] == r["owner"] and r["ticket"] == m["case_id"]
            text = m["draft_reply"]
            assert m["validator_result"] == "PASS" and r["ticket"] in text
            if r["visit_date"]:
                from datetime import date

                d = date.fromisoformat(r["visit_date"])
                assert f"{d:%a} {d.day} {d:%b %Y}" in text
                start, end = r["slot"].split("-")
                a, b = (int(t[:2]) for t in (start, end))
                assert (
                    f"{a % 12 or 12}{' am' if a < 12 <= b else ''}–{b % 12 or 12} pm IST"
                    in text
                )
            else:
                assert not re.search(r"\d", text.replace(r["ticket"], ""))


def test_matrix():
    groups = {
        AUTO: [5, 9, 10, 12, 17, 19, 24],
        REVIEW: [2, 4, 8, 13, 14, 18, 21, 22, 23],
        HUMAN: [1, 3, 7, 11, 15, 20],
        SKIP: [6, 16],
    }
    assert len(rows) == 24
    assert {k: v["route"] for k, v in rows.items()} == {
        f"m{i:02}": route for route, ids in groups.items() for i in ids
    }


def test_downgrade(monkeypatch):
    monkeypatch.setattr(pipeline, "render", lambda *_: "Scheduled 2099-01-01")
    changed = process(data)
    assert not any(r["route"] == AUTO for r in changed)
    assert (
        sum(
            r["validator_result"] == "FAIL"
            and r["route"] == REVIEW
            and not r["draft_reply"]
            for r in changed
        )
        == 7
    )

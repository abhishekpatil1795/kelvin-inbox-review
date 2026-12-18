"""Local browser smoke check. Run after playwright install chromium."""

import os
import tempfile
import threading
from wsgiref.simple_server import WSGIRequestHandler, make_server

from playwright.sync_api import sync_playwright

import demo


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def main():
    os.environ.pop("DATABASE_URL", None)
    tmp = tempfile.TemporaryDirectory()
    os.environ["REVIEW_DB"] = tmp.name + "/reviews.sqlite3"
    with (
        make_server("127.0.0.1", 0, demo.app, handler_class=Quiet) as server,
        sync_playwright() as pw,
    ):
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        page = browser.new_page(
            viewport={"width": 1280, "height": 860},
            permissions=["clipboard-write", "clipboard-read"],
        )
        page.set_default_timeout(6000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(
            os.getenv("DEMO_TEST_URL", f"http://127.0.0.1:{server.server_port}"),
            timeout=90000,
        )
        page.set_default_timeout(20000 if os.getenv("DEMO_TEST_URL") else 6500)
        page.wait_for_selector(".active")
        assert page.locator(".row").count() == 21
        assert "P0" in page.inner_text("#case")
        print("Queue, priority and grouping OK")
        if os.getenv("SCREEN"):
            page.screenshot(path="evidence/desktop.png")
        for mode in ["light", "dark"]:
            if os.getenv("AXE"):
                from pathlib import Path

                page.evaluate(Path(os.environ["AXE"]).read_text(encoding="utf8"))
                violations = page.evaluate(
                    """async()=> (await axe.run({runOnly:['wcag2a','wcag2aa','wcag21aa','wcag22aa']})).violations.map(v=>[v.id,v.nodes[0].target])"""
                )
                print(mode, "axe violations", violations)
                assert not violations
            page.click("#theme")
        page.fill("#search", "m05")
        assert "search=m05" in page.url
        page.locator(".active button").click()
        page.keyboard.press("e")
        page.fill("#draft", "Revised sample")
        page.click("#copy")
        assert page.evaluate("navigator.clipboard.readText()") == "Revised sample"
        page.keyboard.press("a")
        page.locator("#state").filter(has_text="Approved").wait_for()
        page.reload()
        page.locator("#state").filter(has_text="Approved").wait_for()
        assert page.input_value("#draft") == "Revised sample"
        page.click("#caseAudit")
        assert page.locator("#events li").count() == 2
        assert "Edited draft" in page.inner_text("#events")
        page.keyboard.press("Escape")
        page.click("#undo")
        page.locator("#sync").filter(has_text="All saved").wait_for()
        page.keyboard.press("x")
        page.locator("#state").filter(has_text="Escalated").wait_for()
        page.reload()
        page.locator("#state").filter(has_text="Escalated").wait_for()
        page.click("#undo")
        page.locator("#sync").filter(has_text="All saved").wait_for()
        page.fill("#search", "")
        page.check("#all")
        page.click("#bulkAssign")
        page.click("dialog .primary")
        page.locator("#state").filter(has_text="Customer care").wait_for()
        page.reload()
        page.locator("#state").filter(has_text="Customer care").wait_for()
        page.click("#showAudit")
        assert page.locator("#events li").count() == 6
        page.keyboard.press("Escape")
        print(
            "Verified persisted edits, approval, escalation, bulk assignment and undo events after reload"
        )
        page.click("#undo")
        page.locator("#sync").filter(has_text="All saved").wait_for()
        page.fill("#search", "m05")
        page.click("#edit")
        page.fill("#draft", "Draft saved after idle")
        page.locator("#validation").filter(has_text="Draft saved").wait_for()
        page.reload()
        page.wait_for_selector(".active")
        assert page.input_value("#draft") == "Draft saved after idle"
        page.click("#edit")
        page.route(
            "**/reviews",
            lambda route: route.fulfill(status=503, body="Unavailable"),
            times=1,
        )
        page.fill("#draft", "Retry this draft")
        page.locator("#notice").filter(has_text="Save failed").wait_for()
        assert page.inner_text("#sync") == "Unsaved draft"
        page.click("#save")
        page.locator("#sync").filter(has_text="All saved").wait_for()
        page.reload()
        page.wait_for_selector(".active")
        assert page.input_value("#draft") == "Retry this draft"
        separate = browser.new_page()
        separate.goto(page.url)
        separate.wait_for_selector(".active")
        assert separate.input_value("#draft") != "Retry this draft"
        separate.close()
        print(
            "Verified autosave, recovery from failed save and isolation between browser profiles"
        )
        page.fill("#search", "SR-40112")
        page.locator("#history summary").first.click()
        page.fill("#search", "absent")
        page.click(".empty button")
        page.fill("#search", "SR-40112")
        assert page.locator("#history details").first.evaluate("e=>e.open")
        print(
            "Edit, copy, approval, escalation, undo, bulk assign, filters and expansion OK"
        )
        page.fill("#search", "")
        for width in (320, 390, 768, 1024):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth"
            ), width
            if width == 390 and os.getenv("SCREEN"):
                page.screenshot(path="evidence/mobile.png")
        page.route("**/snapshot.json", lambda r: r.abort(), times=1)
        page.reload()
        page.click("#retry")
        page.wait_for_selector(".active")
        assert not errors, errors
        print("320–1024px overflow checks and retry OK")
        browser.close()
        server.shutdown()
        tmp.cleanup()


if __name__ == "__main__":
    main()

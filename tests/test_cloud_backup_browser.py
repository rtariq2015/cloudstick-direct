"""Offline actual SCRIPT with intercepted synthetic maintenance/storage replies."""
import runpy
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML = runpy.run_path(str(ROOT / "tools/dev/browser_smoke.py"))["HTML"]


@pytest.mark.parametrize("width,height", [(1440, 1000), (390, 844)])
def test_preferences_browser(width, height, tmp_path):
    unexpected, errors, requests, pending = [], [], [], []
    state = {"mode": "normal", "revision": 0, "preferences": None}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(chromium_sandbox=True)
        context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
        def route(route):
            req = route.request
            url = urlsplit(req.url)
            query = parse_qs(url.query).get("cs4", [""])[0]
            if url.netloc not in ("127.0.0.1:8092", "cloudstick.invalid"):
                unexpected.append(req.url)
                route.abort()
            elif req.method == "POST" and url.path == "/api/maintenance":
                data = req.post_data_json
                requests.append(data)
                assert req.headers["x-cloudstick-repair"] == "1"
                assert req.headers["content-type"] == "application/json"
                if data["action"] == "unlock":
                    route.fulfill(json={"session": "a" * 64})
                elif data["action"] == "lock":
                    route.fulfill(json={"message": "locked"})
                elif data["action"] in ("cloud-backup-settings", "cloud-backup-save"):
                    assert data["session"] == "a" * 64
                    if state["mode"] == "loading":
                        pending.append(route)
                    elif state["mode"] == "error":
                        route.fulfill(status=503, json={"message": "Settings state unavailable; reload before retrying"})
                    elif state["mode"] == "expired":
                        route.fulfill(status=401, json={"message": "Maintenance locked or session expired"})
                    else:
                        if data["action"] == "cloud-backup-save":
                            assert data["expected_revision"] == state["revision"]
                            state["revision"] += 1
                            state["preferences"] = data["preferences"]
                        route.fulfill(json={"revision": state["revision"], "preferences": state["preferences"],
                                           "readiness": {"uploads_enabled": True, "destination_connected": True}})
                else:
                    unexpected.append(data["action"])
                    route.abort()
            elif req.method == "GET" and query == "storage-manager":
                route.fulfill(json={"current_capacity_gib": 16, "available_sd_gib": 5, "reserve_gib": 2,
                                    "usb_host_detached": False, "backup_status": {"available": False},
                                    "capacity_options": []})
            elif req.method == "GET" and not query and url.path == "/":
                route.fulfill(content_type="text/html", body=HTML)
            else:
                unexpected.append(req.url)
                route.abort()
        context.route("**/*", route)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto("http://127.0.0.1:8092/")
            def navigate(name):
                if width < 851:
                    page.get_by_label("Toggle navigation", exact=True).click()
                page.get_by_role("button", name=name, exact=True).click()
            navigate("USB & Storage")
            page.get_by_role("button", name="Refresh storage status", exact=True).click()
            page.get_by_text("Unlock maintenance to read or save preferences.", exact=True).wait_for()
            assert page.get_by_role("button", name="Back up now", exact=True).is_disabled()
            assert not any(r["action"].startswith("cloud-backup") for r in requests)
            page.get_by_role("button", name="Unlock maintenance", exact=True).click()
            password = page.locator('input[type="password"]')
            password.fill("synthetic")
            page.locator('form').filter(has=password).get_by_role("button").click()
            navigate("USB & Storage")
            page.get_by_text("Not configured. Select destination, timezone and desired time explicitly.", exact=True).wait_for()
            assert page.get_by_label("IANA timezone (select explicitly)", exact=True).input_value() == ""
            assert page.get_by_label("Desired daily time", exact=True).input_value() == ""
            assert not page.get_by_label("Request future daily scheduling", exact=True).is_checked()
            page.get_by_label("Destination alias preference", exact=True).fill("reports")
            page.get_by_label("Destination folder preference", exact=True).fill("Reports/Archive")
            page.get_by_label("IANA timezone (select explicitly)", exact=True).fill("America/New_York")
            page.get_by_label("Desired daily time", exact=True).fill("21:35")
            page.get_by_role("button", name="Save preferences", exact=True).click()
            page.get_by_text("Preferences saved; automatic uploads not activated", exact=True).wait_for()
            assert page.get_by_role("button", name="Back up now", exact=True).is_disabled()
            page.get_by_text("Last verified upload: unknown · Verified file count: unknown", exact=True).wait_for()
            page.get_by_text("Destination not connected · Source admission unqualified · Scheduler not installed or active · Uploads disabled", exact=True).wait_for()
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            page.screenshot(path=str(tmp_path / f"settings-form-{width}.png"), full_page=True)
            state["mode"] = "loading"
            page.get_by_role("button", name="Reload preferences", exact=True).click()
            page.get_by_text("Loading preferences…", exact=True).wait_for()
            assert page.locator("#cloud-backup-form").is_hidden()
            assert len(pending) == 1
            pending.pop().fulfill(json={"revision": state["revision"], "preferences": state["preferences"]})
            page.get_by_text("Saved preferences loaded; uploads disabled.", exact=True).wait_for()
            state["mode"] = "error"
            page.get_by_role("button", name="Reload preferences", exact=True).click()
            page.get_by_text("Settings state unavailable; reload before retrying", exact=True).wait_for()
            assert page.locator("#cloud-backup-form").is_hidden()
            state["mode"] = "normal"
            page.get_by_role("button", name="Reload preferences", exact=True).click()
            page.get_by_text("Saved preferences loaded; uploads disabled.", exact=True).wait_for()
            assert page.get_by_label("Destination folder preference", exact=True).input_value() == "Reports/Archive"
            assert not page.evaluate("Object.keys(localStorage).some(k=>/token|session|password|cloud-backup/.test(k))")
            state["mode"] = "expired"
            page.get_by_role("button", name="Reload preferences", exact=True).click()
            page.get_by_text("Unlock maintenance to read or save preferences.", exact=True).wait_for()
            assert page.locator("#cloud-backup-form").is_hidden()
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            page.screenshot(path=str(tmp_path / f"settings-{width}.png"), full_page=True)
            count = len(requests)
            page.goto("https://cloudstick.invalid/")
            navigate("USB & Storage")
            page.get_by_role("button", name="Refresh storage status", exact=True).click()
            page.get_by_text("Cloud backup preferences require local maintenance access; remote controls are disabled.", exact=True).wait_for()
            assert page.get_by_role("button", name="Local maintenance required", exact=True).is_disabled()
            assert page.get_by_role("button", name="Back up now", exact=True).is_disabled()
            assert len(requests) == count
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            assert unexpected == [] and errors == []
        finally:
            context.close()
            browser.close()

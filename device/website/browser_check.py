"""Replay synthetic HTML captured from the offline guest. Block every external request."""
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

folder = Path(sys.argv[1])
origin = "https://cloudstick.invalid"


def check(browser, width, height):
    preview30 = "More tools" in (folder / "files.html").read_text()
    capacity = {320: 8, 390: 16, 768: 24, 1440: 32}[width]
    page = browser.new_page(viewport={"width": width, "height": height}, service_workers="block")
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    missing = False
    unavailable = False
    deferred = []
    audits = []

    def route(request):
        url = urlsplit(request.request.url)
        name = {"/": "files", "/Empty": "empty", "/Projects": "folder"}.get(url.path)
        if url.netloc != "cloudstick.invalid" or not name or request.request.method != "GET":
            errors.append("Unexpected request")
            request.abort()
            return
        if url.query in ("cs4=health", "cs4=storage-manager"):
            if url.query == "cs4=storage-manager":
                audits.append(url.query)
                if len(audits) == 1:
                    deferred.append(request)
                    return
            data = "health.json" if url.query == "cs4=health" else "storage.json"
            body = (folder / data).read_text()
            if preview30 and data == "health.json":
                health = json.loads(body)
                health.update(usb_free=(capacity - 2) * 1024**3, usb_total=capacity * 1024**3)
                body = json.dumps(health)
            request.fulfill(status=503 if unavailable else 200, content_type="application/json",
                            body="{}" if unavailable else body)
            return
        if url.query.startswith("cs4=search&") and not missing:
            request.fulfill(status=200, content_type="application/json", body=(folder / "search.json").read_text())
            return
        if missing:
            name = "offline"
        request.fulfill(status=503 if missing else 200, content_type="text/html; charset=utf-8",
                        body=(folder / (name + ".html")).read_text())

    page.route("**/*", route)
    page.goto(origin + "/")

    page.screenshot(path=folder / f"files-{width}.png", full_page=True)
    def button(name):
        return page.get_by_role("button", name=name, exact=True)
    def fit():
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            raise RuntimeError(f"Overflow at {width}")
    fit()
    page.locator(".cs-global summary").click()
    page.get_by_label("Search all shared folders").fill("Plan")
    button("Search").click()
    expect(page.locator(".cs-global").get_by_text("Projects/Plan & review.txt", exact=True)).to_be_visible()
    page.locator(".cs-global summary").click()
    field = page.get_by_label("Filter this folder")
    field.fill("nothing-here")
    expect(page.get_by_text("No files match your filters.")).to_be_visible()
    button("Clear filters").click()
    button("Favorite Notes.txt").click()
    button("Favorites").click()
    expect(page.locator("#files .item:visible")).to_have_count(1)
    button("Favorites").click()
    button("Grid view").click()
    fit()
    button("List view").click()
    button("Toggle color theme").click()
    if width < 851:
        button("Toggle navigation").click()
        page.keyboard.press("Escape")
        expect(button("Toggle navigation")).to_be_focused()
        button("Toggle navigation").click()
    drive = "Available for browsing"
    if preview30:
        tools = page.get_by_text("More tools", exact=True)
        tools.click()
        expect(button("Diagnostics")).to_be_visible()
        tools.click()
        expect(button("Diagnostics")).to_be_hidden()
        drive = f"{capacity - 2}.0 GiB free of {capacity}.0 GiB"
    button("Overview").click()
    expect(page.get_by_text(drive, exact=True)).to_be_visible()
    expect(page.get_by_text("Verification required", exact=True)).to_be_visible()
    expect(page.get_by_text("Available RAM", exact=True)).to_be_visible()
    fit()
    page.screenshot(path=folder / f"overview-{width}.png", full_page=True)
    if audits:
        raise RuntimeError("Overview started an unrequested storage audit")
    with page.expect_request("**/?cs4=storage-manager"):
        button("Inspect storage").click()
    if width < 851:
        button("Toggle navigation").click()
    button("Overview").click()
    expect(page.get_by_text("Waiting for storage check…", exact=True)).to_be_visible()
    deferred.pop().fulfill(status=200, content_type="application/json",
                           body=(folder / "storage.json").read_text())
    expect(page.get_by_text("Available RAM", exact=True)).to_be_visible()
    button("Inspect storage").click()
    expect(page.get_by_text("USB capacity", exact=True)).to_be_visible()
    expect(page.get_by_text("Device recovery copies", exact=True)).to_be_visible()
    page.screenshot(path=folder / f"storage-{width}.png", full_page=True)
    unavailable = True
    button("Refresh storage status").click()
    expect(page.get_by_text("Storage status unavailable.", exact=False)).to_be_visible()
    expect(page.get_by_text("Device recovery copies", exact=True)).to_have_count(0)
    if width < 851:
        button("Toggle navigation").click()
    button("Overview").click()
    expect(page.get_by_text("Access unconfirmed", exact=True)).to_be_visible()
    expect(page.get_by_text("Available RAM", exact=True)).to_have_count(0)
    unavailable = False
    button("Refresh status").click()
    expect(page.get_by_text("Available RAM", exact=True)).to_be_visible()
    button("Display preferences").click()
    button("Dark theme").click()
    button("Compact").click()
    page.screenshot(path=folder / f"settings-{width}.png", full_page=True)
    fit()
    if width < 851:
        button("Toggle navigation").click()
    button("USB & Storage").click()
    if width < 851:
        button("Toggle navigation").click()
    button("Files").click()
    page.get_by_label("Select Notes.txt", exact=True).check()
    expect(button("Download ZIP")).to_be_enabled()
    missing = True
    button("Refresh").click()
    expect(button("Try again")).to_be_visible()
    expect(page.locator("#files .item")).to_have_count(0)
    expect(page.locator("#bulk-download")).to_be_disabled()
    fit()
    missing = False
    button("Try again").click()
    expect(page.locator("#files .item:visible")).to_have_count(5)
    expect(page.locator("#bulk-download")).to_be_disabled()
    page.get_by_role("link", name="Empty", exact=True).click()
    expect(page.get_by_text("This folder is empty.")).to_be_visible()
    missing = True
    if page.goto(origin + "/Projects").status != 503:
        raise RuntimeError("Missing drive status lost")
    page.locator("summary").click()
    fit()
    missing = False
    page.get_by_role("link", name="Try again").click()
    expect(page.get_by_role("link", name="Plan & review.txt", exact=True)).to_be_visible()
    if page.url != origin + "/Projects" or errors:
        raise RuntimeError(f"Navigation failed at {width}: {errors}")
    page.close()
    print("Passed", width, flush=True)


with sync_playwright() as api:
    chromium = api.chromium.launch(chromium_sandbox=True)
    for dimensions in [(390, 844), (1440, 1000), (768, 1024), (320, 680)]:
        check(chromium, *dimensions)
    chromium.close()

"""Actual SCRIPT, synthetic file rows, no real network/upload or source access."""
import html
import runpy
from pathlib import Path
from urllib.parse import quote, urlsplit

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE_HTML = runpy.run_path(str(ROOT / "tools/dev/browser_smoke.py"))["HTML"]
NAMES = ["reports/ leading #;file.txt", "literal <b>.txt", "folder"]


def synthetic_rows():
    rows = []
    for index, name in enumerate(NAMES):
        url = "/" + quote(name)
        title = html.escape(name.rsplit("/", 1)[-1], quote=True)
        rows.append(f'<div class="item" data-name="{title}" data-size="4" data-date="1" '
                    f'data-folder="{int(index == 2)}" data-url="{url}">'
                    f'<input class="bulk-check" type="checkbox" aria-label="Select {title}">'
                    f'<span class="ico">F</span><div class="info"><a href="{url}">{title}</a></div>'
                    '<button class="star">Favorite</button></div>')
    return "".join(rows)


HTML = BASE_HTML.replace('<div id="files"></div>', '<div id="files">' + synthetic_rows() + '</div>')


@pytest.mark.parametrize("width,height", [(1440, 1000), (390, 844)])
def test_manual_selection_preview(width, height, tmp_path):
    unexpected, errors = [], []
    state = {"refresh_error": False}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(chromium_sandbox=True)
        context = browser.new_context(viewport={"width": width, "height": height}, service_workers="block")
        def route(route):
            request = route.request
            url = urlsplit(request.url)
            if (request.method != "GET" or url.netloc not in ("127.0.0.1:8092", "cloudstick.invalid")
                    or url.path != "/" or url.query):
                unexpected.append((request.method, request.url))
                route.abort()
                return
            route.fulfill(status=503 if state["refresh_error"] else 200,
                          content_type="text/html", body=HTML)
        context.route("**/*", route)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            for origin in ("http://127.0.0.1:8092", "https://cloudstick.invalid"):
                page.goto(origin + "/")
                upload = page.get_by_role("button", name="Upload selected", exact=True)
                preview = page.get_by_role("button", name="Preview selected files", exact=True)
                listing = page.locator("#manual-preview-list")
                assert upload.is_disabled() and preview.is_disabled()
                page.get_by_text("Uploads disabled. USB must remain connected and usable, without eject, while website downloads continue. Source assurance is unproven and provider setup is absent; no ZIP or full-copy fallback.", exact=True).wait_for()
                assert "USB-release window decision is pending" not in page.locator("body").inner_text()
                assert page.locator(".cs-backup-state").filter(has_text="Not checked").count() == 2
                assert page.locator(".cs-backup-state").filter(has_text="Folders excluded").count() == 1
                regular = page.locator('.item[data-folder="0"] .bulk-check')
                regular.nth(0).check()
                regular.nth(1).check()
                preview.click()
                assert listing.locator("li").count() == 2
                assert set(listing.locator("li").all_text_contents()) == {name + " — Not checked" for name in NAMES[:2]}
                assert listing.locator("b").count() == 0
                page.get_by_text("2 files in draft preview; source identities and cloud status not verified. Uploads remain disabled.", exact=True).wait_for()
                page.evaluate("window.uploads_enabled=true;window.source_safe=true;window.destination_connected=true;document.body.dataset.ready='true'")
                assert upload.is_disabled()
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
                page.screenshot(path=str(tmp_path / f"manual-{width}-{urlsplit(origin).hostname}.png"), full_page=True)
                # A changed DOM listing is stale even if its selected URL survives.
                page.locator('.item[data-folder="0"]').first.evaluate("row=>row.dataset.size='8'")
                page.locator("#sort").dispatch_event("change")
                page.get_by_text("Selection changed or became stale; preview again.", exact=True).wait_for()
                assert listing.locator("li").count() == 0 and upload.is_disabled()
                preview.click()
                page.locator('.item[data-folder="1"] .bulk-check').check()
                preview.click()
                page.get_by_text("Folders are excluded. Select regular files only.", exact=True).wait_for()
                assert listing.locator("li").count() == 0
                page.locator("#bulk-clear").click()
                assert preview.is_disabled() and upload.is_disabled()
                # Duplicate rows must not broaden a Set containing one URL.
                page.locator('.item[data-folder="0"]').first.evaluate("row=>row.after(row.cloneNode(true))")
                page.locator("#sort").dispatch_event("change")
                page.locator('.item[data-folder="0"] .bulk-check').first.check()
                preview.click()
                page.get_by_text("Selection is duplicate, stale or exceeds 32 files. Choose again.", exact=True).wait_for()
                page.locator("#refresh").click()
                page.get_by_text("Updated just now · Auto-refresh on", exact=True).wait_for()
                assert page.locator('.bulk-check:checked').count() == 0
                assert listing.locator("li").count() == 0 and preview.is_disabled()
                page.locator('.item[data-folder="0"]').first.evaluate("row=>row.dataset.url='/../escape'")
                regular.nth(0).check()
                preview.click()
                page.get_by_text("Unsafe or oversized draft filename list. Choose regular files again.", exact=True).wait_for()
                assert listing.locator("li").count() == 0 and upload.is_disabled()
                page.locator("#refresh").click()
                page.get_by_text("Updated just now · Auto-refresh on", exact=True).wait_for()
                regular.nth(0).check()
                preview.click()
                # Refresh clears the draft even if the listing is identical or fails.
                state["refresh_error"] = True
                page.locator("#refresh").click()
                page.get_by_text("Refresh unavailable · Retry", exact=True).wait_for()
                assert page.locator('.bulk-check:checked').count() == 0
                assert listing.locator("li").count() == 0 and upload.is_disabled()
                state["refresh_error"] = False
                assert not page.evaluate("JSON.stringify(localStorage).includes('leading')||JSON.stringify(localStorage).includes('literal')")
            assert unexpected == [] and errors == []
        finally:
            context.close()
            browser.close()

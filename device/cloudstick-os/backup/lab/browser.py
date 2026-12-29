"""Exercise only the synthetic guest's four captured HTML responses, with no open port."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

PAGES = {"/": "index", "/Work": "work", "/Work/December": "nested", "/Home": "home"}
ORIGIN = "https://cloudstick.invalid"


def replay(route):
    url = urlsplit(route.request.url)
    key = url.path.rstrip("/") or "/"
    if (url.netloc != "cloudstick.invalid" or url.scheme != "https" or key not in PAGES
            or route.request.method != "GET" or url.query):
        route.abort()
        return
    route.fulfill(status=200, content_type="text/html; charset=utf-8",
                  headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                           "script-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'"},
                  body=Path(PAGES[key] + ".html").read_bytes())


def exercise(page, width):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(ORIGIN)
    for name in ("Work", "December", "Report.txt"):
        label = page.get_by_text(name, exact=True).first
        label.wait_for()
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            raise ValueError("horizontal overflow")
        page.screenshot(path=f"{width}-{name}.png")
        if name != "Report.txt":
            label.click()
    search = page.locator("#search")
    search.fill("nothing-matches")
    label.wait_for(state="hidden")
    search.fill("report")
    label.wait_for()
    page.locator("#layout").click()
    page.locator("#bulk-all").check()
    if page.locator("#bulk-download").is_disabled():
        raise ValueError("file selection failed")
    page.locator("#bulk-clear").click()
    if not page.locator("#bulk-download").is_disabled() or errors:
        raise ValueError("selection reset or page script failed")
    print("BROWSER_OK", width)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="browse captured folders until closed")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True, headless=not args.preview)
        for width, height in [(1440, 900), (390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height},
                                    service_workers="block", accept_downloads=False)
            page.context.route("**/*", replay)
            if args.preview:
                page.goto(ORIGIN)
                page.wait_for_event("close", timeout=0)
                break
            exercise(page, width)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()

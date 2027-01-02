"""Check the built candidate with synthetic folder changes, entirely offline."""
import ast
import runpy
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SAMPLE = runpy.run_path(str(HERE.parents[1] / "tools/dev/browser_smoke.py"))
CANDIDATE = runpy.run_path(str(HERE / "build.py"))["build"]()
SCRIPT, = [ast.literal_eval(n.value) for n in ast.parse(CANDIDATE).body
           if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SCRIPT"]
PAGE = SAMPLE["HTML"].replace(SAMPLE["literals"]["SCRIPT"], SCRIPT).replace(
    "</select>", '<option value="size">Size</option></select>')


def folder(names):
    rows = ''.join(f'<div class="item" data-folder="0" data-name="{name}" '
                   f'data-url="/{name}" data-date="100" data-size="{size}">'
                   f'<input type="checkbox" class="bulk-check"><span class="ico"></span>'
                   f'<div class="info"><a href="#">{name}</a><small></small></div>'
                   f'<button class="star"></button><a class="btn">Download</a></div>'
                   for name, size in names)
    return PAGE.replace('<div id="files"></div>', '<div id="files">' + rows + '</div>')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(browser, width):
    current = [('Item2', 60), ('Item10', 120)]
    ctx = browser.new_context(viewport={'width': width, 'height': 844}, service_workers='block')
    errors = []

    def answer(route):
        if route.request.url != 'https://cloudstick.invalid/' or route.request.method != 'GET':
            errors.append('unexpected request')
            route.abort()
        else:
            route.fulfill(content_type='text/html', body=folder(current))

    ctx.route('**/*', answer)
    page = ctx.new_page()
    page.set_default_timeout(4000)
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.goto('https://cloudstick.invalid/')
    rows = page.locator('.item:not([hidden])')
    require(rows.first.get_attribute('data-name') == 'Item2', "Numeric order")
    page.locator('#sort').select_option('size')
    require(rows.first.get_attribute('data-name') == 'Item10', "Size order")
    rows.first.locator('.bulk-check').check()
    rows.first.locator('.star').click()
    page.locator('#favorites').click()
    require(rows.count() == 1 and rows.first.locator('.bulk-check').is_checked(), "Favorite or selection lost")
    page.locator('#favorites').click()
    page.locator('#search').fill('Item2')
    page.locator('#search').fill('')
    require(not rows.first.locator('.bulk-check').is_checked(), "Hidden row still selected")
    current[:] = [('Item3', 50), ('Item1', 10)]
    page.locator('#refresh').click()
    page.locator('.item[data-name="Item3"] .cs-size').first.wait_for(state='attached')
    require(rows.first.get_attribute('data-name') == 'Item3', "Stale order after refresh")
    require(rows.first.locator('.star').get_attribute('aria-pressed') == 'false', "Favorite leaked across refresh")
    current.clear()
    for _ in range(2):
        with page.expect_response('https://cloudstick.invalid/'):
            page.locator('#refresh').click()
        page.get_by_text('This folder is empty.', exact=True).wait_for()
        require(rows.count() == 0, "Expected an empty folder")
    require(not errors, "Browser error or unexpected request")
    ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        engine = pw.chromium.launch(chromium_sandbox=True)
        for size in (1440, 390):
            verify(engine, size)
            print('Listing verified at', size)
        engine.close()

"""Offline public UI literals with synthetic markup and intercepted API responses."""
import ast
import json
import runpy
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
website_labels = runpy.run_path(str(ROOT / 'installer/setup/website_origin.py'))['website_labels']
tree = ast.parse(website_labels((ROOT / 'installer/payload/home/pi/cloudstick-direct-v2/server.py').read_bytes()))
literals = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in ('STYLE', 'SCRIPT')}
HTML = '''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>''' + literals['STYLE'] + '''</style></head><body>
<header class="brand"><span class="subtitle">SYNTHETIC FIXTURE</span><button id="theme">Theme</button></header>
<main><section><h2>My storage</h2><p>SYNTHETIC ONLY</p></section><section class="panel"><div class="toolbar"><input id="search"><select id="sort"><option value="name">Name</option></select><button id="refresh">Refresh</button><button id="layout">Layout</button><button id="favorites">Favorites</button></div><div class="toolbar"><label><input type="checkbox" id="bulk-all"> All</label><span id="bulk-count"></span><button id="bulk-clear">Clear</button><button id="bulk-download">Download</button></div><span id="status"></span></section><div id="files"></div><footer>SYNTHETIC ONLY</footer></main>''' + literals['SCRIPT'] + '</body></html>'


def require_clean_result(result):
    """Enforce the same fail-closed verdict in normal and optimized Python."""
    for key in ('horizontal_overflow', 'unexpected_requests', 'page_errors'):
        if result[key]:
            raise RuntimeError(f"Browser smoke {key} at {result['viewport']}: {result[key]}")


def main():
    artifacts = ROOT / '.devtools/artifacts'
    artifacts.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(chromium_sandbox=True)
        try:
            for width, height in [(1440, 1000), (390, 844)]:
                context = browser.new_context(viewport=dict(width=width, height=height), service_workers='block')
                unexpected, errors = [], []
                state = {'error': False}

                def route(request):
                    url = urlsplit(request.request.url)
                    action = parse_qs(url.query).get('cs4', [''])[0]
                    if url.netloc != 'cloudstick.invalid' or request.request.method != 'GET':
                        unexpected.append(request.request.url)
                        request.abort()
                    elif action in ('search', 'recent'):
                        request.fulfill(json={'files': [{'name': 'SYNTHETIC.pdf', 'url': '/SYNTHETIC.pdf', 'date': 0}], 'limited': False})
                    elif action == 'diagnostics':
                        request.fulfill(status=503 if state['error'] else 200, json=[
                            {'name': 'SYNTHETIC', 'ok': True, 'status': 'fixture only'},
                            {'name': 'Funnel endpoint', 'ok': True,
                             'status': 'SYNTHETIC Tailscale Funnel protected probe: HTTP 401'}])
                    elif action == 'storage-manager':
                        request.fulfill(json={'current_capacity_gib': 1, 'available_sd_gib': 4,
                                              'reserve_gib': 2, 'usb_host_detached': True,
                                              'capacity_options': [], 'backup_status': {'available': False}})
                    elif action == 'health':
                        request.fulfill(status=503, json={})
                    elif not url.query and url.path == '/':
                        request.fulfill(content_type='text/html', body=HTML)
                    else:
                        unexpected.append(request.request.url)
                        request.abort()

                context.route('**/*', route)
                page = context.new_page()
                page.on('pageerror', lambda error: errors.append(str(error)))
                try:
                    page.goto('https://cloudstick.invalid/')
                    page.get_by_label('Search all shared folders').locator('..').locator('..').evaluate('(e)=>e.open=true')
                    page.get_by_label('Search all shared folders').fill('SYNTHETIC')
                    page.get_by_role('button', name='Search', exact=True).click()
                    page.get_by_text('1 results', exact=True).wait_for()
                    for name in ['Overview', 'Diagnostics', 'USB & Storage', 'Settings', 'Files']:
                        if width < 851:
                            page.get_by_label('Toggle navigation', exact=True).click()
                        if name == 'Diagnostics':
                            page.get_by_text('More tools', exact=True).click()
                        page.get_by_role('button', name=name, exact=True).click()
                        if name == 'USB & Storage':
                            page.get_by_role('button', name='Refresh storage status', exact=True).click(timeout=4000)
                            page.get_by_text('Device recovery copies', exact=True).wait_for(timeout=4000)
                            page.get_by_text('Filen cloud backup', exact=False).wait_for(timeout=4000)
                        if name == 'Overview':
                            page.get_by_text('Device status unavailable. Refresh to retry.', exact=True).wait_for()
                        if name == 'Diagnostics':
                            page.get_by_role('button', name='Run All System Tests', exact=True).click()
                            page.get_by_text('2 / 2 checks passed', exact=True).wait_for()
                            state['error'] = True
                            page.get_by_role('button', name='Run All System Tests', exact=True).click()
                            page.get_by_text('Diagnostics unavailable. Try again.', exact=True).wait_for()
                    overflow = page.evaluate('document.documentElement.scrollWidth > innerWidth')
                    page.screenshot(path=str(artifacts / f'SYNTHETIC-{width}.png'), full_page=True)
                    result = dict(viewport=[width, height], horizontal_overflow=overflow, unexpected_requests=unexpected, page_errors=errors)
                    require_clean_result(result)
                    results.append(result)
                finally:
                    context.close()
        finally:
            browser.close()
    (artifacts / 'browser.json').write_text(json.dumps(results, indent=2))
    print(json.dumps(results))


if __name__ == '__main__':
    main()

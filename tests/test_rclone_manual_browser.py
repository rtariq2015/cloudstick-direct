"""Actual SCRIPT click-through; synthetic intercepted replies, no cloud calls."""
import html
import runpy
from pathlib import Path
from urllib.parse import quote, urlsplit
import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE_HTML = runpy.run_path(str(ROOT / 'tools/dev/browser_smoke.py'))['HTML']
NAME = 'Reports/literal <b>.bin'
ROW = (f'<div class="item" data-name="{html.escape(NAME,quote=True)}" data-size="4" '
       f'data-date="1" data-folder="0" data-url="/{quote(NAME)}">'
       '<input class="bulk-check" type="checkbox"><div class="info"><a>Fixture</a></div>'
       '<button class="star">Favorite</button></div>')
HTML = BASE_HTML.replace('<div id="files"></div>','<div id="files">'+ROW+'</div>')


@pytest.mark.parametrize('width,height',[(1440,1000),(390,844)])
def test_manual_button_fixture(width,height,tmp_path):
    calls, errors, unexpected = [], [], []
    state = {'readiness':'experimental-fixture-ready','terminal':'completed','lost':False}
    with sync_playwright() as p:
        browser=p.chromium.launch(chromium_sandbox=True)
        context=browser.new_context(viewport={'width':width,'height':height},service_workers='block')
        def route(route):
            req=route.request;url=urlsplit(req.url)
            if url.netloc=='cloudstick.invalid' and req.method=='GET' and url.path=='/' and not url.query:
                route.fulfill(content_type='text/html',body=HTML);return
            if url.netloc!='cloudstick.invalid' or req.method!='POST' or url.path!='/api/backup':
                unexpected.append(req.url);route.abort();return
            data=req.post_data_json;calls.append(data)
            assert req.headers['x-cloudstick-backup']=='1'
            action=data['action']
            if action=='session':
                route.fulfill(json={'capability':'a'*64,'readiness':state['readiness']});return
            if action=='preview':
                assert data['finished'] is True and data['paths']==[NAME]
                route.fulfill(json={'preview':'b'*32,'count':1});return
            if action=='start' and state['lost']:
                state['lost']=False;route.abort();return
            terminal='queued' if action=='start' else 'cancelled' if action=='cancel' else state['terminal']
            route.fulfill(status=202 if action=='start' else 200,json={'id':'c'*32,'state':terminal,
                'verified':int(terminal=='completed'),'count':1,'category':'' if terminal in ('queued','completed','uploading') else 'synthetic-'+terminal,'updated':1})
        context.route('**/*',route)
        page=context.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
        try:
            page.goto('https://cloudstick.invalid/')
            preview=page.get_by_role('button',name='Preview selected files',exact=True)
            start=page.get_by_role('button',name='Back up selected',exact=True)
            notice=page.locator('#manual-preview-notice')
            page.locator('.bulk-check').check();preview.click()
            assert 'Confirm these reports' in notice.inner_text()
            assert not calls and start.is_disabled()
            page.locator('#manual-finished').check();preview.click()
            page.get_by_text('1 regular files admitted.',exact=False).wait_for()
            assert page.locator('#manual-preview-list b').count()==0
            state['lost']=True;start.click()
            page.get_by_text('Acceptance uncertain:',exact=False).wait_for();start.click()
            page.get_by_text('Backed up — all 1 files verified at',exact=False).wait_for()
            starts=[x for x in calls if x['action']=='start']
            assert len(starts)==2 and starts[0]['key']==starts[1]['key']
            for terminal in ('failed','uploading'):
                state['terminal']=terminal;preview.click()
                page.get_by_text('1 regular files admitted.',exact=False).wait_for();start.click()
                if terminal=='uploading':
                    page.get_by_role('button',name='Cancel backup',exact=True).click()
                    page.get_by_text('cancelled · 0/1 files verified · synthetic-cancelled',exact=True).wait_for()
                else:
                    page.get_by_text('failed · 0/1 files verified · synthetic-failed',exact=True).wait_for()
            state['readiness']='disabled';preview.click()
            page.get_by_text('Experimental Filen provider unavailable or runtime unqualified.',exact=True).wait_for()
            assert start.is_disabled() and not errors and not unexpected
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
            page.screenshot(path=str(tmp_path/f'SYNTHETIC-manual-{width}.png'),full_page=True)
        finally:
            context.close();browser.close()

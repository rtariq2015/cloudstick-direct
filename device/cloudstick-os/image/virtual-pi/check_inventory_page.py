"""Offline public UI literals with synthetic markup and intercepted API responses."""
import ast
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

tree = ast.parse((Path(os.environ['CLOUDSTICK_TEST_CORE_TREE'])/'payload/home/pi/cloudstick-direct-v2/server.py').read_bytes())
literals = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in ('STYLE', 'SCRIPT')}
HTML = '''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>''' + literals['STYLE'] + '''</style></head><body>
<header class="brand"><span class="subtitle">SYNTHETIC FIXTURE</span><button id="theme">Theme</button></header>
<main><section><h2>My storage</h2><p>SYNTHETIC ONLY</p></section><section class="panel"><div class="toolbar"><input id="search"><select id="sort"><option value="name">Name</option></select><button id="refresh">Refresh</button><button id="layout">Layout</button><button id="favorites">Favorites</button></div><div class="toolbar"><label><input type="checkbox" id="bulk-all"> All</label><span id="bulk-count"></span><button id="bulk-clear">Clear</button><button id="bulk-download">Download</button></div><span id="status"></span></section><div id="files"></div><footer>SYNTHETIC ONLY</footer></main>''' + literals['SCRIPT'] + '</body></html>'


with sync_playwright() as api:
    browser=api.chromium.launch(chromium_sandbox=True)
    try:
        page=browser.new_page(offline=True,viewport={'width':1366,'height':768})
        page.set_default_timeout(7000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r:errors.append('network'))
        page.clock.install()
        page.evaluate(r'''() => {
            window.checks=0; window.healthChecks=0; window.testState='current';
            window.fetch=async (url,opts)=>{
                if(url==='/?cs4=health'){
                    window.healthChecks++;
                    return {ok:true,json:async()=>({ram:30,total:512,uptime:123,swap:0})};
                }
                if(url!=='/?cs4=storage-manager') throw Error('unexpected call');
                window.checks++;
                const mode=window.testState;
                const snapshot={current_capacity_gib:16,available_sd_gib:30,reserve_gib:10,
                    usb_host_detached:true,backup_status:{available:mode==='current',has_snapshot:true,
                    refresh_state:mode,compressed_backups:1,valid_inventory_entries:1,invalid_entries:0,
                    archive_bytes:80,updated_at:new Date().toISOString()}};
                const good={ok:true,json:async()=>snapshot};
                if (mode==='pending'||mode==='decoding'){
                    window.signal=opts.signal;
                    if(mode==='pending') return new Promise(resolve=>{window.release=()=>resolve(good)});
                    return {ok:true,json:()=>new Promise(resolve=>{window.release=()=>resolve(snapshot)})};
                }
                return good;
            };
        }''')
        page.set_content(HTML)

        def click(name):
            page.get_by_role('button', name=name, exact=True).click()

        def visible(text):
            page.locator(':visible').and_(page.get_by_text(text, exact=False)).first.wait_for()

        def require(value):
            if not value:
                raise AssertionError('Inventory page state did not match the test')

        click('USB & Storage')
        visible('Last successful check')
        require(page.evaluate('checks') == 1 and page.locator('.cs-warn:visible').count() == 0)
        page.evaluate("window.testState='failed'")
        page.clock.fast_forward(481000)
        page.locator('.cs-warn:visible').filter(has_text='Could not refresh the backup list').wait_for()
        require(page.evaluate('checks') == 2)
        print('AUTOMATIC_FAILURE_WARNING')
        page.evaluate("window.testState='previous'")
        click('Overview')
        visible('Waiting for the first backup check since restart')
        page.evaluate("window.testState='current'")
        page.clock.fast_forward(61000)
        visible('1 local archive')
        print('AUTOMATIC_OVERVIEW_RECOVERY')
        for mode in ('pending','decoding'):
            page.evaluate('mode => {window.testState=mode}', mode)
            click('USB & Storage')
            count = page.evaluate('checks')
            click('Refresh storage status')
            click('Overview')
            require(page.evaluate('checks') == count)
            visible('Waiting for storage check')
            n = page.evaluate('healthChecks')
            page.clock.fast_forward(21000)
            visible('Inventory unavailable')
            visible('Device checked at')
            require(page.evaluate('healthChecks') == n + 1 and page.evaluate('signal.aborted'))
            page.evaluate("window.testState='current'")
            click('Refresh status')
            visible('1 local archive')
            page.evaluate('window.release()')
            visible('1 local archive')
            print('DEADLINE_RETRY_NO_LATE_OVERWRITE', mode)
        click('Files')
        n = page.evaluate('checks')
        page.clock.fast_forward(61000)
        require(page.evaluate('checks') == n)
        require(not errors)
        print('NO_BACKGROUND_STORAGE_WHILE_AWAY')
        # Exercise the packaged form and polling logic, without a server.
        page.evaluate(r'''() => {
            const other = window.fetch, item = {service:'website', job:'synthetic-id'};
            window.ops = [];
            window.mode = 'hold';
            window.fetch = async (url, opts) => {
                if (url !== '/api/maintenance') return other(url, opts);
                const req = JSON.parse(opts.body);
                const reply = (status, value) => ({ok:status<300, status, json:async()=>value});
                if (opts.method!=='POST' || opts.headers['X-CloudStick-Repair']!=='1')
                    throw Error('Incorrect request');
                window.ops.push(req.action);
                if (req.action==='unlock')
                    return reply(200,{session:'fixture', recovery:mode==='hold'?item:null});
                if (req.session!=='fixture') throw Error('Missing session');
                if (req.action==='lock') return reply(200,{});
                if (req.action==='restart' && req.service==='website')
                    return mode==='busy' ? reply(409,{recovery:item,message:'Check first.'})
                                         : reply(202,{id:item.job});
                if (req.job!==item.job) throw Error('Different job');
                if (req.action==='review') {
                    if (mode==='hold') return reply(409,{message:'Review declined.'});
                    if (mode==='expired') return reply(401,{message:'Locked.'});
                    return reply(200,{message:'Reviewed.'});
                }
                if (req.action==='status') return reply(200,{recovery:item,state:'unknown'});
                throw Error('Unexpected repair');
            };
        }''')
        prompts = []

        def confirm(dialog):
            prompts.append(dialog.message)
            if dialog.message.startswith('Run Guardian now'):
                dialog.dismiss()
            else:
                dialog.accept()
        page.on('dialog', confirm)

        def unlock():
            field = page.get_by_label('Maintenance password')
            field.fill('offline test value')
            click('Unlock maintenance')
            require(not field.input_value())

        def blocked():
            visible('Check the last repair')
            visible('Marking it reviewed will not run it again.')
            for name in ('Restart website', 'Restart refresh', 'Verify clock now', 'Run Guardian now'):
                require(page.get_by_role('button', name=name, exact=True).is_disabled())

        page.get_by_text('More tools', exact=True).click()
        click('Maintenance')
        unlock()
        blocked()
        click('Mark as reviewed')
        visible('Review declined.')
        blocked()
        page.evaluate("window.mode='expired'")
        click('Mark as reviewed')
        visible('Locked.')
        require(page.evaluate('ops') == ['unlock', 'review', 'review'])
        print('REVIEW_BLOCKED_STALE_AND_EXPIRED')
        page.evaluate("window.mode='hold'")
        unlock()
        blocked()
        click('Lock')
        page.evaluate("window.mode='hold'")
        unlock()
        blocked()
        page.evaluate("window.mode='busy'")
        click('Mark as reviewed')
        visible('Reviewed.')
        require(page.evaluate('ops.slice(-4)') == ['unlock', 'lock', 'unlock', 'review'])
        print('REVIEW_AFTER_UNLOCK_NO_REPEAT')
        click('Restart website')
        blocked()
        visible('Check first.')
        click('Mark as reviewed')
        page.evaluate("window.mode='poll'")
        click('Restart website')
        visible('Request accepted.')
        page.clock.fast_forward(3100)
        blocked()
        require(page.evaluate('ops.slice(-4)') == ['restart', 'review', 'restart', 'status'])
        require(not errors)
        print('REVIEW_AFTER_CONFLICT_AND_POLL')
        # Recover only by reading back the service state. Never repeat the POST
        # that dispatched a repair, even if it was accepted before the loss.
        click('Mark as reviewed')
        visible('Reviewed.')
        page.evaluate(r"""() => {
          const normal = window.fetch;
          const clear = {busy:false,recovery:null};
          window.ops = [];
          window.mode = 'lost';
          window.fetch = async (url, opts) => {
            if(url!=='/api/maintenance') return normal(url,opts);
            const req = JSON.parse(opts.body);
            const reply = (status, value) => ({ok:status<300,status,json:async()=>value});
            if(req.action==='check_repair'){
              ops.push(req.action);
              if(req.session!=='fixture') throw Error('Missing session');
              if(mode==='offline') throw Error('Still disconnected');
              if(mode==='expired') return reply(401,{});
              if(mode==='invalid') return reply(200,{});
              if(mode==='running') return reply(200,{busy:true,recovery:null});
              if(mode==='done' && req.job==='synthetic-id') return reply(200,{...clear,outcome:'success'});
              if(mode==='missing') return reply(200,clear);
              return reply(200,{busy:false,recovery:{service:'website',job:'synthetic-id'}});
            }
            const response = await normal(url,opts);
            if(req.action==='restart'){
              if(mode==='lost') throw Error('Reply lost');
              if(mode==='unavailable') return reply(503,{message:'Unavailable'});
              if(mode==='hanging') return new Promise((_,reject)=>{
                opts.signal.addEventListener('abort',()=>reject(Error('Aborted')));
              });
            }
            if(req.action==='status'){
              if(mode==='pending') return reply(200,{state:'pending',id:req.job});
              if(mode==='stale') return reply(200,{state:'success',id:'different'});
              if(mode==='final') return reply(200,{state:'success',id:req.job,message:'Confirmed finish.'});
              if(mode==='lostpoll') throw Error('Status missing');
            }
            return response;
          };
        }""")

        def held():
            visible('Checking the result will not run a repair.')
            visible('Check result')
            require(not page.get_by_role('button', name='Mark as reviewed').is_visible())
            for name in ('Restart website', 'Restart refresh', 'Verify clock now', 'Run Guardian now'):
                require(page.get_by_role('button', name=name, exact=True).is_disabled())
                page.get_by_role('button', name=name, exact=True).evaluate('(button) => button.click()')

        def mode(value):
            page.evaluate('value => window.mode=value', value)

        def restarts():
            return page.evaluate("ops.filter(x=>x==='restart').length")

        visible('Guardian may switch to another saved network.')
        click('Run Guardian now')
        require('Guardian may switch to another saved network.' in prompts[-1])
        require('interrupt your connection' in prompts[-1] and page.evaluate('ops') == [])
        print('GUARDIAN_WARNING_VISIBLE_AND_CANCELLED')
        click('Restart website')
        held()
        for state in ('offline', 'invalid', 'running'):
            mode(state)
            click('Check result')
            held()
        require(page.evaluate('ops') == ['restart'] + ['check_repair'] * 3)
        mode('review')
        click('Check result')
        blocked()
        click('Mark as reviewed')
        visible('Reviewed.')
        require(restarts() == 1)
        print('LOST_REPLY_HELD_READ_ONLY_RECHECK')
        mode('pending')
        click('Restart website')
        visible('Request accepted.')
        for i in range(30):
            page.clock.fast_forward(3100)
            page.wait_for_function("n=>ops.filter(x=>x==='status').length>=n", arg=i+1)
        held()
        mode('done')
        click('Check result')
        visible('The repair finished.')
        require(restarts() == 2)
        print('POLL_LIMIT_EXACT_RESULT_NO_RETRY')
        for state in ('stale', 'lostpoll', 'unavailable', 'hanging'):
            mode(state)
            click('Restart website')
            if state in ('stale', 'lostpoll'):
                visible('Request accepted.')
                page.clock.fast_forward(3100)
            if state == 'hanging':
                visible('Submitting request')
                page.clock.fast_forward(12100)
            held()
            mode('missing')
            click('Check result')
            visible('The earlier result is unconfirmed.')
        require(restarts() == 6)
        print('STALE_LOST_POLL_503_TIMEOUT_HELD')
        mode('final')
        click('Restart website')
        visible('Request accepted.')
        page.clock.fast_forward(3100)
        visible('Confirmed finish.')
        mode('lost')
        click('Restart website')
        held()
        mode('expired')
        click('Check result')
        visible('Unlock maintenance to check the last repair.')
        require(restarts() == 8 and not page.get_by_role('button',name='Restart website').is_visible())
        require('start' not in page.evaluate('ops') and not errors)
        print('EXACT_COMPLETION_AND_SESSION_EXPIRY')
    finally:
        browser.close()

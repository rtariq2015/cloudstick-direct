"""GTK first setup. Only the existing card and account helpers perform protected actions."""
import json
import re
import subprocess
import sys
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue

import accounts
import dashboard
import desktop_wifi
import event_history
import sd_network
import setup_progress
import wizard
from dashboard_ui import CSS, Gdk, GdkPixbuf, GLib, Gtk, Pango, art, box, label
from home import HERE

STYLE = CSS + b"""
window {background:white;}
#side {background:linear-gradient(165deg,#edf9f6,#e3edf9);}
#step, #selected {margin:0 10px;padding:10px 12px;border-radius:10px;color:#38596a;font-weight:600;}
#selected {background:white;color:#006659;}
#lead {font-weight:bold;font-size:26px;letter-spacing:-0.6px;}
#section {font-size:12px;letter-spacing:1.4px;font-weight:bold;color:#00665d;}
#sub {font-size:14px;color:#416075;}
#tile {border:1px solid #dae4eb;border-radius:12px;padding:10px 14px;}
#footer {border-top:1px solid #dce6ed;padding:10px 18px;}
#brand {padding:13px;}
progressbar text {color:#164e55;font-size:14px;font-weight:bold;}
progressbar trough {min-height:8px;background:#e2eeed;border:0;border-radius:5px;}
progressbar progress {min-height:8px;background:#08766e;border:0;border-radius:5px;}
#message {font-size:13px;color:#30536b;}
#alert {font-size:13px;color:#a33915;font-weight:bold;}
button {background:#eaf1f7;border-radius:9px;}
button:disabled label {color:#737d83;}
button:checked {background:#dff6ef;box-shadow:inset 0 0 0 2px #076d69;}
entry {border:1px solid #a6bacb;border-radius:7px;padding:0 8px;}
entry:focus {border:2px solid #006b63;}
"""


def text(parent, value, style='sub'):
    item = label(parent, value, style)
    item.set_line_wrap(True)
    item.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    item.set_max_width_chars(44)
    return item


def button(parent, title, action, primary=False):
    item = Gtk.Button(label=title)
    if primary:
        item.set_name('primary')
    item.connect('clicked', lambda *_: action())
    parent.pack_start(item, False, False, 0)
    return item


def empty(container):
    for child in container.get_children():
        child.destroy()


def account_readings():
    """Use only local service and daemon state. Never return hostnames or identity."""
    readings = dashboard.measure(connection_info=False)
    if readings.get('setup') != 'ready':
        return {}
    data = {key: readings.get(key, 'Unknown') for key in ('wifi', 'website', 'drive')}
    filen = readings.get('filen_service')
    if filen in dashboard.STATES.values():
        data['backup'] = 'Backup service: ' + filen + '. Cloud sign-in not checked.'
    if readings.get('tailscale_service') != 'Running':
        if readings.get('tailscale_service') in dashboard.STATES.values():
            data['private'] = 'Service: ' + readings['tailscale_service']
        return data
    try:
        import tailscale_activate as ts
        status = json.loads(setup_progress.command([ts.BINARY, 'status', '--json', '--peers=false']))
        summary = ts.summarize_status(status)
        if summary['connected']:
            data['private'] = 'Tailscale is connected.'
        elif summary['login_required']:
            data['private'] = 'Sign-in required.'
        elif status.get('BackendState') == 'NeedsMachineAuth':
            data['private'] = 'Waiting for device approval.'
        elif status.get('BackendState') in ('Stopped', 'Running'):
            data['private'] = 'Not connected.'
        if summary['origin_available']:
            route = json.loads(setup_progress.command([ts.BINARY, 'funnel', 'status', '--json']))
            ts.verify_funnel_route(ts.verified_origin(status), route)
            data['public'] = 'Funnel configured locally. Public access not checked.'
    except (ImportError, OSError, ValueError, TypeError, RuntimeError):
        pass
    return data


STEP_TASKS = ('Install software', 'Set up storage and backup', 'Start USB monitoring')
STALE_SECONDS = 30


class Setup:
    def __init__(self, card):
        self.card = card
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.requests = SimpleQueue()
        self.busy = self.closed = False
        self.secrets = []
        self.saved_email = self.saved_password = None
        self.browser = None
        self.results = {}
        self.website_clock = self.website_started = None
        self.page = self.stage = None
        self.poll_pending = False
        self.view_number = self.ready_ticks = 0
        self.step_started = self.progress_bar = self.step_clock = None
        self.prepared = False
        self.auto_restart = False
        self.drive = (16, 'CloudStick')
        css = Gtk.CssProvider()
        monitor = Gdk.Display.get_default().get_monitor(0).get_workarea()
        compact = monitor.height < 620
        css.load_from_data(STYLE + (b'''
        #step, #selected {padding:6px 10px;}
        #brand {padding:7px;}
        #page {padding:10px 18px;}
        #tile {padding:6px 10px;}
        #footer {padding:6px 12px;}
        #lead {font-size:23px;}
        button {min-height:25px;padding:4px 10px;}
        ''' if compact else b''))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 610)
        root = self.root = Gtk.Window(title='CloudStick Setup')
        root.set_default_size(min(1160, monitor.width-16), min(740, monitor.height-72))
        root.set_position(Gtk.WindowPosition.CENTER)
        if monitor.width >= 1200 and monitor.height >= 700:
            root.maximize()
        root.connect('delete-event', self.close)
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.add(frame)
        middle = box(frame, horizontal=True, gap=0, grow=True)
        rail = box(middle, 'side', gap=3)
        brand = box(rail, 'brand', horizontal=True, gap=5)
        brand.pack_start(art('cloud.svg', 34, 30), False, False, 0)
        label(brand, 'CloudStick', 'title')
        self.steps = [label(rail, f'{n}    {name}', 'step') for n, name in enumerate(
            ('Network', 'Storage & login', 'Installation', 'Accounts', 'Remote help'), 1)]
        label(rail, '→    Home', 'step')
        size = button(rail, 'Maximize', lambda: root.unmaximize() if root.is_maximized() else root.maximize())
        root.connect('notify::is-maximized', lambda *_: size.set_label(
            'Restore' if root.is_maximized() else 'Maximize'))
        if not compact:
            rail.pack_end(art('hills.svg', 205, 74), False, False, 0)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        middle.pack_start(self.scroll, True, True, 0)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.body.set_name('page')
        self.scroll.add(self.body)
        footer = box(frame, 'footer', horizontal=True)
        self.left = box(footer, horizontal=True)
        self.note = text(footer, '', 'message')
        self.note.set_hexpand(True)
        self.note.set_max_width_chars(38)
        self.note.set_width_chars(26)
        self.right = box(footer, horizontal=True)
        self.draw()
        GLib.timeout_add_seconds(3, self.refresh)

    def close(self, *_):
        if self.busy:
            return True
        self.closed = True
        self.clear()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()
        if Gtk.main_level():
            Gtk.main_quit()
        return True

    def clear(self):
        self.view_number += 1
        if self.step_clock is not None:
            GLib.source_remove(self.step_clock)
            self.step_clock = None
        self.progress_bar = self.current_line = self.step_note = None
        if self.website_clock is not None:
            GLib.source_remove(self.website_clock)
            self.website_clock = None
        for entry in self.secrets:
            entry.set_text('')
        self.secrets.clear()
        for area in (self.left, self.body, self.right):
            empty(area)
        self.message('')

    def message(self, value, error=False):
        self.note.set_name('alert' if error else 'message')
        self.note.set_text(value)

    def begin(self, page, title, description):
        self.clear()
        self.reading = None
        self.page = page
        for index, step in enumerate(self.steps):
            step.set_name('selected' if index == page else 'step')
        text(self.body, f'STEP {page+1} OF 5', 'section')
        text(self.body, title, 'lead')
        text(self.body, description)

    def show(self, title=None, callback=None, back=None, back_title='Back'):
        if back:
            button(self.left, back_title, back)
        if title:
            button(self.right, title, callback, True)
        self.scroll.get_vadjustment().set_value(0)
        self.root.show_all()

    def tile(self, title, detail, action=None, fn=None):
        row = box(self.body, 'tile', horizontal=True)
        words = box(row, gap=3, grow=True)
        text(words, title, 'title')
        field = text(words, detail)
        return field, button(row, action, fn) if action else None

    def field(self, title, value='', secret=False):
        row = box(self.body, horizontal=True)
        caption = label(row, title)
        caption.set_size_request(165, -1)
        entry = Gtk.Entry()
        entry.set_width_chars(14)
        entry.set_visibility(not secret)
        entry.set_text(value)
        if secret:
            self.secrets.append(entry)
            entry.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            toggle = Gtk.ToggleButton(label='Show')
            toggle.connect('toggled', lambda b: (entry.set_visibility(b.get_active()),
                                                 b.set_label('Hide' if b.get_active() else 'Show')))
        row.pack_start(entry, True, True, 0)
        if secret:
            row.pack_start(toggle, False, False, 0)
        return entry

    def guest(self):
        if self.browser and self.browser.poll() is None:
            self.message('Switch to NetSurf to finish signing in.')
            return
        try:
            self.browser = desktop_wifi.browser()
            self.message('Accept the terms in NetSurf, then return here.')
        except OSError:
            self.message('NetSurf could not open.', True)

    def draw(self, *, stage=None):
        # Never reuse this presentation snapshot to authorize an action.
        current = self.card.status() if stage is None else stage
        if current != self.stage:
            self.step_started = time.monotonic()
            self.ready_ticks = 0
        self.stage = current
        if self.stage == 'new':
            try:
                prefs = wizard.read()
            except (OSError, ValueError, TypeError):
                self.stage = 'blocked'
            else:
                return self.storage(prefs) if prefs['finished'] else self.network(prefs)
        if self.stage == 'ready':
            return self.accounts()
        self.installation()

    def network(self, prefs):
        self.begin(0, 'Let’s get connected', 'Choose Wi-Fi in the desktop menu. Next checks download access.')
        self.tile('Guest Wi-Fi', 'Open the network’s sign-in page if required.', 'Sign in', self.guest)
        name = self.field('Display name', prefs['name'])
        row = box(self.body, horizontal=True)
        backup, private = Gtk.CheckButton(label='Filen backup'), Gtk.CheckButton(label='Tailscale remote access')
        for item, key in ((backup, 'backup'), (private, 'private')):
            item.set_active(prefs['plan'] in (key, 'both'))
            row.pack_start(item, False, False, 0)
        text(self.body, 'Want a public website? Select Tailscale. You decide whether to publish in Accounts.')
        self.message('Select services to install. Sign in after the restart.')

        def advance():
            if self.busy:
                return
            value = name.get_text().strip()
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _-]{0,29}', value):
                self.message('Use 1–30 letters, digits, spaces, _ or -. Start with a letter or digit.', True)
                return
            plan = ('later', 'backup', 'private', 'both')[backup.get_active() + 2 * private.get_active()]
            self.busy = True
            self.body.set_sensitive(False)
            self.right.set_sensitive(False)
            self.message('Checking Wi-Fi and download access…')
            check = self.pool.submit(desktop_wifi.connectivity, probe=sd_network.online)

            def done():
                if not check.done():
                    return True
                self.busy = False
                self.body.set_sensitive(True)
                self.right.set_sensitive(True)
                state = 'unknown' if check.exception() else check.result()
                if state != 'full':
                    self.message({'portal': 'Use Guest Wi-Fi sign-in and try again.',
                                  'disconnected': 'Choose a Wi-Fi network in the desktop menu.'}.get(
                                      state, 'Download site unavailable. Check Wi-Fi and guest sign-in.'), True)
                elif self.card.status() != 'new':
                    self.draw()
                else:
                    try:
                        wizard.desktop_choices(prefs['revision'], value, plan, state)
                    except (ValueError, OSError):
                        self.message('Choices could not be saved. Reopen setup.', True)
                    else:
                        self.draw()
                return False
            GLib.timeout_add(100, done)
        self.show('Next  →', advance)

    def storage(self, prefs):
        self.begin(1, 'Choose your drive size', 'Unplug USB data. Keep power connected. 10.25 GiB stays reserved.')
        options = self.card.available()
        size, folder = self.drive
        if size not in options:
            size = max(options, default=0)
        row = box(self.body, horizontal=True)
        row.set_homogeneous(True)
        choices = {}
        for n in (8, 16, 24, 32):
            choice = Gtk.RadioButton.new_with_label_from_widget(choices.get(8), f'{n} GiB')
            choice.set_mode(False)
            choice.set_sensitive(n in options)
            choice.set_active(n == size)
            row.pack_start(choice, True, True, 0)
            choices[n] = choice
        field = self.field('USB folder', folder)
        self.message('Next, create your website login.' if options else 'Not enough space. Use a larger card.', not options)

        def advance():
            selected = next((n for n in options if choices[n].get_active()), None)
            if not selected or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', field.get_text()):
                self.message('Enter a folder using letters, digits, _ or -.', True)
                return
            self.drive = selected, field.get_text()
            self.website(prefs)
        self.show('Next  →' if options else None, advance, lambda: self.network(prefs))

    def website(self, prefs):
        self.begin(1, 'Create your website login', 'Use two different passwords of 12–256 characters. Save both securely.')
        user = self.field('Website username', 'admin')
        password = self.field('Website password', secret=True)
        recovery = self.field('Recovery password', secret=True)
        self.message('The first opens your website. The second is for recovery.')

        def review():
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', user.get_text()):
                self.message('Use 1–64 letters, digits, dots, _ or - for the username.', True)
                return
            if (not all(12 <= len(e.get_text()) <= 256 for e in (password, recovery))
                    or password.get_text() == recovery.get_text()):
                self.message('Use two different passwords of 12–256 characters.', True)
                return
            self.run('Protecting your passwords', self.card.sd_install.credential_hashes,
                     user.get_text(), password.get_text(), recovery.get_text(),
                     success=lambda hashes: self.review(prefs, hashes))
        self.show('Review  →', review, lambda: self.storage(prefs))

    def review(self, prefs, hashes):
        self.begin(2, 'Ready to prepare this Pi?', 'Enables USB, Guardian Wi-Fi recovery and SSH network login. '
                   'Restart once when prompted. Keep USB data unplugged.')
        size, folder = self.drive
        self.tile(prefs['name'], f'{size} GiB USB drive   ·   /{folder}')
        text(self.body, {'both': 'Website, Filen and Tailscale', 'private': 'Website and Tailscale',
                         'backup': 'Website and Filen', 'later': 'Local website only'}[prefs['plan']])
        restart = Gtk.CheckButton(label='Restart automatically after preparation (30 seconds to cancel)')
        restart.connect('toggled', lambda item: setattr(self, 'auto_restart', item.get_active()))
        self.auto_restart = False
        self.body.pack_start(restart, False, False, 0)
        self.message('If asked, enter your Pi login password.')
        self.show('Prepare this Pi', lambda: self.run('Preparing this Pi', self.card.prepare,
                  prefs, size, folder, hashes), lambda: self.website(prefs))

    def installation(self):
        stage = self.stage
        title = setup_progress.guide(stage)[0]
        msg = setup_progress.MESSAGES.get(stage, 'Keep this card intact. Installation could not be confirmed.')
        self.prepared = stage == 'pending' and setup_progress.restart_available(self.card.UNIT)
        if not self.prepared:
            self.auto_restart = False
        if stage == 'pending':
            msg = ('Card prepared. Restart once from the desktop menu.' if self.prepared else
                   'Waiting for startup. If you already restarted, leave the Pi on.')
        if stage == 'pending' and self.prepared:
            self.begin(2, 'Ready to restart', 'Save your work. Setup will reopen and install CloudStick.')
            self.tile('Keep the power on', 'Leave the memory card in and the USB data cable unplugged.')
            self.message('Your choices are saved.')
            if self.auto_restart:
                self.auto_restart = False
                self.countdown(30)
            else:
                self.show('Restart and continue', self.restart, self.close, 'Later')
            return
        self.begin(2, title, msg)
        if stage in setup_progress.INSTALL_STEPS:
            bar = self.progress_bar = Gtk.ProgressBar()
            steps = setup_progress.INSTALL_STEPS
            done = steps.index(stage)
            bar.set_fraction(done / len(steps))
            bar.set_show_text(True)
            self.body.pack_start(bar, False, False, 0)
            for index, task in enumerate(STEP_TASKS):
                if index == done:
                    self.current_line = text(self.body, '')
                else:
                    text(self.body, ('✓  Done' if index < done else '○  Next') + '    ' + task)
            self.step_note = text(self.body, '')
            self.step_reading = stage
            self.step_seen = time.monotonic()
            self.step_status()
            # Only the elapsed display ticks each second. The worker still polls every three.
            self.step_clock = GLib.timeout_add_seconds(1, self.step_status)
        self.tile('Guest Wi-Fi', 'Only needed for a network sign-in page.', 'Sign in', self.guest)
        self.message('Leave power connected and USB data unplugged.')
        if self.progress_bar is not None or stage == 'waiting-packages':
            self.show(back=self.close, back_title='Home')
        else:
            self.show('Check again', self.draw, self.close, 'Home')

    def countdown(self, remaining):
        def cancel():
            GLib.source_remove(source)
            self.draw()

        def tick():
            nonlocal remaining
            if self.closed or self.busy or self.card.status() != 'pending':
                return False
            remaining -= 1
            if remaining <= 0:
                self.restart()
                return False
            self.message(f'Restarting in {remaining} seconds…')
            return True

        source = GLib.timeout_add_seconds(1, tick)
        self.message(f'Restarting in {remaining} seconds…')
        self.show('Cancel restart', cancel)

    def restart(self):
        if self.busy or self.closed or not self.prepared:
            return
        if self.card.status() != 'pending' or not setup_progress.restart_available(self.card.UNIT):
            self.draw()
            return
        self.busy = True
        self.message('Restarting… Leave power connected.')
        future = self.pool.submit(subprocess.run, ['/usr/bin/systemctl', 'reboot'],
                                  stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=False)

        def check():
            if not future.done():
                return True
            self.busy = False
            if future.exception() or future.result().returncode:
                self.message('Use the desktop menu to restart your Pi.', True)
            else:
                self.prepared = False
                try:
                    setup_progress.PREPARED.unlink(missing_ok=True)
                except OSError:
                    pass
            return False
        GLib.timeout_add(200, check)

    def step_status(self):
        if self.progress_bar is None:
            return False
        now = time.monotonic()
        elapsed = int(now - self.step_started)
        steps = setup_progress.INSTALL_STEPS
        index = steps.index(self.stage)
        self.progress_bar.set_text(
            f'Step {index + 1} of {len(steps)}  ·  Elapsed  {elapsed // 60}:{elapsed % 60:02d}')
        stale = now - self.step_seen >= STALE_SECONDS
        if stale:
            note = 'No recent update. Setup may have stopped. Keep the power on while we check automatically.'
        elif self.step_reading == 'check':
            note = 'Waiting for a progress update. We’ll check again automatically.'
        elif self.step_reading == 'waiting-packages':
            note = setup_progress.MESSAGES['waiting-packages']
        else:
            note = 'This can take several minutes. The bar advances automatically when each step finishes.'
        if self.step_note.get_text() != note:
            working = not stale and self.step_reading == self.stage
            self.current_line.set_text(('●  Working' if working else '○  Last seen') + '    ' + STEP_TASKS[index])
            self.step_note.set_name('alert' if stale else 'sub')
            self.step_note.set_text(note)
        return True

    def display_status(self, observed):
        # Keep only the visible step during gaps. Never infer completion or delay a reported error.
        if self.progress_bar is not None:
            if observed != self.step_reading:
                self.pool.submit(event_history.record, {'setup': observed})
            if observed in (self.stage, 'check', 'waiting-packages'):
                self.step_reading = observed
                if observed != 'check':
                    self.step_seen = time.monotonic()
                self.step_status()
                return
        if observed != self.stage:
            self.draw(stage=observed)

    def refresh(self):
        if self.closed:
            return False
        if self.busy or self.stage == 'new' or self.poll_pending:
            return True
        if self.stage == 'ready':
            # Match the account screen's 15-second cadence after installation.
            self.ready_ticks = (self.ready_ticks + 1) % 5
            if self.ready_ticks:
                return True
        view = self.view_number
        job = self.pool.submit(self.card.status)
        self.poll_pending = True

        def display():
            if self.closed:
                return False
            self.poll_pending = False
            if not self.busy and self.view_number == view:
                observed = 'check' if job.exception() else job.result()
                self.display_status(observed)
            return False

        job.add_done_callback(lambda _: GLib.idle_add(display))
        return True

    def accounts(self):
        self.begin(3, 'Connect your accounts', 'Installation 100% complete. Keep USB data unplugged while you connect accounts.')
        self.account_fields = {}
        if Path('/opt/cloudstick-filen/filen').is_file():
            self.account_fields['backup'] = self.tile(
                'Filen backup', 'Checking…', 'Manage Filen', lambda: self.connect('guide-filen'))
        else:
            text(self.body, 'Filen is not installed.')
        self.account_fields['private'] = self.tile(
            'Tailscale', 'Checking…', 'Check or connect', lambda: self.connect('guide-private'))
        self.tile('Website name', 'Choose the first part of your link or change it later.',
                  'Edit name', lambda: self.connect('guide-name'))
        self.account_fields['public'] = self.tile(
            'Public website', 'Checking…', 'Check website' if self.results.get('guide-website') else 'Set up website',
            lambda: self.connect('guide-website'))
        reading = text(self.body, 'Checking local services…')
        self.show('Next  →', self.remote, self.finish, 'Finish later')
        self.reading = reading
        self.check_services(reading)

    def check_services(self, field):
        if self.closed or self.busy or self.page != 3 or field != self.reading:
            return False
        job = self.pool.submit(account_readings)

        def display():
            if self.closed or self.busy or self.page != 3 or field != self.reading:
                return False
            if not job.done():
                return True
            data = {} if job.exception() else job.result()
            for key, (item, action) in self.account_fields.items():
                if key == 'public':
                    action.set_label('Check website' if key in data else 'Set up website')
                item.set_text(data.get(key, 'Status unconfirmed.'))
            field.set_text('   ·   '.join(title + ' ' + data.get(key, 'Unknown') for title, key in
                           [('Wi-Fi', 'wifi'), ('Website', 'website'), ('USB', 'drive')]))
            GLib.timeout_add_seconds(15, self.check_services, field)
            return False
        GLib.timeout_add(150, display)
        return False

    def connect(self, action):
        if self.busy or self.card.status() != 'ready':
            return
        self.results.pop(action, None)
        self.website_started = None
        self.run({'guide-filen': 'Connecting to Filen', 'guide-private': 'Connecting to Tailscale',
                  'guide-name': 'Checking this Pi’s name', 'guide-website': 'Checking this Pi’s website'}[action],
                 accounts.connect, action, self.ask, account=action)

    def website_ready(self, url):
        if not re.fullmatch(accounts.events.ORIGIN, url):
            raise ValueError
        self.website_started = None
        self.begin(3, 'Your website is ready', 'We checked that the website asks visitors to sign in.')
        text(self.body, 'THIS PI’S PUBLIC ADDRESS', 'section')
        text(self.body, url, 'title').set_selectable(True)
        text(self.body, 'Use the website username and password you chose in Storage & login. Keep them private.')
        row = box(self.body, horizontal=True)

        def copy():
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(url, -1)
            self.message('Link copied.')

        button(row, 'Copy link', copy)
        row.pack_start(Gtk.LinkButton.new_with_label(url, 'Open website'), False, False, 0)
        self.tile('Monitoring', 'Publishing is complete. To check again later, open Accounts and choose Check website. Guardian runs separately when enabled.')
        self.show('Back to Accounts', self.accounts)

    def website_step(self, step):
        title = {
            'preparing': 'Preparing the website on this Pi',
            'opening': 'Opening the public link',
            'dns': 'Waiting for the address to reach the internet',
            'https': 'Checking the secure connection',
            'verifying': 'The sign-in page answered',
        }[step]
        # The helper sends verifying only after the public HTTPS challenge.
        # Keep the final address and protection checks inside its rollback window.
        if step == 'verifying':
            self.website_started = None
            self.begin(3, title, 'Final check in progress. We’ll confirm the address and password protection before you share it.')
            self.show()
            return
        if self.website_started is None:
            self.website_started = time.monotonic()
        self.begin(3, title, 'We’ll check the public sign-in page automatically. A new address can take about 10 minutes.')
        spinner = Gtk.Spinner()
        spinner.set_size_request(32, 32)
        self.body.pack_start(spinner, False, False, 0)
        spinner.start()
        clock = text(self.body, '')

        def tick():
            if self.closed or clock.get_parent() is None:
                self.website_clock = None
                return False
            elapsed = int(time.monotonic() - self.website_started)
            clock.set_text(f'Publishing  {elapsed // 60}:{elapsed % 60:02d}')
            return True

        tick()
        self.website_clock = GLib.timeout_add_seconds(1, tick)
        self.show()

    def remote(self):
        self.begin(4, 'Remote help', 'Backups work without a laptop. Choose Finish to skip this step.')
        self.tile('Connect a laptop', 'Open CloudStick Link on your laptop first. Enter the code there.',
                  'AI access', self.manage)
        text(self.body, 'Use a network you trust. You approve each change on the Pi. SSH stays separate.')
        self.message('You can set this up later in Settings → Pair a laptop or review access.')
        self.show('Finish  →', self.finish, self.accounts)

    def manage(self):
        if self.busy:
            return
        try:
            child = subprocess.Popen([sys.executable, '-IB', str(HERE / 'direct_ui.py'), '--setup'])
        except OSError:
            self.message('Remote help could not open.', True)
            return
        self.busy = True
        self.root.set_sensitive(False)

        def check():
            if child.poll() is None:
                return True
            self.busy = False
            self.root.set_sensitive(True)
            self.root.present()
            if child.returncode == 10:
                self.message('Approved here. Check the result in CloudStick Link on your laptop, then choose Finish.')
            elif child.returncode:
                self.message('Check pairing status in Settings.', True)
            return False
        GLib.timeout_add(500, check)

    def finish(self):
        if self.busy or self.card.status() != 'ready':
            return
        try:
            (Path.home() / '.cloudstick-resume').rmdir()
        except FileNotFoundError:
            pass
        except OSError:
            self.message('Could not dismiss the reminder. You can close this window.', True)
            return
        self.close()

    def ask(self, kind, detail):
        reply = Future()
        self.requests.put((kind, detail, reply))
        try:
            return reply.result(timeout=110)
        except TimeoutError:
            reply.cancel()
            raise

    def waiting(self, title):
        self.begin(self.page, title, 'If an Authenticate window opens, enter your Raspberry Pi login password there.')
        spinner = Gtk.Spinner()
        spinner.set_size_request(34, 34)
        self.body.pack_start(spinner, True, True, 0)
        spinner.start()
        self.show()

    def run(self, title, fn, *args, success=None, account=None):
        if self.busy:
            return
        self.busy = True
        self.waiting(title)
        future = self.pool.submit(fn, *args)

        def poll():
            if not self.requests.empty():
                kind, detail, reply = self.requests.get()
                if not reply.done() and not future.done():
                    try:
                        self.prompt(kind, detail, reply)
                    except (ValueError, RuntimeError, TypeError, OSError, GLib.Error) as exc:
                        if not reply.done():
                            reply.set_exception(exc)
            if not future.done():
                return True
            self.busy = False
            self.saved_email = self.saved_password = None
            error = future.exception()
            if error:
                self.website_started = None
                self.draw()
                if isinstance(error, InterruptedError):
                    msg = 'Cancelled. Check account status before retrying.'
                elif account == 'guide-name':
                    msg = {
                        'name-restored': 'That name didn’t work. The previous address was restored.',
                        'name-review': 'The address needs review. Don’t share a link until you check it.',
                        'name-offline': 'Connect Tailscale first, then choose Edit name.',
                    }.get(str(error), 'Name change unconfirmed. Check Tailscale and the website before trying again.')
                elif account == 'guide-website':
                    msg = {
                        'website-review': 'A previous attempt needs review. Check Funnel in Tailscale.',
                        'website-unknown': 'The site may still be public. Check Funnel in Tailscale now.',
                        'website-protected': 'Could not confirm password protection. Check Funnel before sharing.',
                        'website-approval': 'Check that your Tailscale account allows Funnel.',
                        'website-local': 'This Pi’s website did not start. Check the website service.',
                        'website-dns': 'The address took too long. No new link was left open.',
                        'website-https': 'The secure connection timed out. No new link was left open.',
                        'website-route': 'The new link failed its checks. Check Tailscale before retrying.',
                        'pending': 'Approve this Pi in your Tailscale account first.',
                    }.get(str(error), 'Could not verify the website. Check Tailscale and Wi-Fi before sharing.')
                elif str(error) == 'folder':
                    msg = 'Check the exact folder name. The folder must be empty.'
                elif success:
                    msg = 'Could not protect passwords. Check your login details.'
                elif account:
                    msg = 'Sign-in or service status unconfirmed. Check Wi-Fi and the account before retrying.'
                else:
                    msg = 'Setup could not be confirmed. Preserve this card for review.'
                self.message(msg, True)
                return False
            result = future.result()
            if success:
                success(result)
            else:
                if fn is self.card.prepare and result.startswith('Card prepared.'):
                    setup_progress.remember_preparation(self.card.UNIT)
                    self.draw()
                    if not self.prepared:
                        self.message('Preparation finished. Restart safety could not be confirmed.', True)
                    return False
                if account == 'guide-name':
                    mode, url = result
                    if mode == 'public':
                        self.results['guide-website'] = url
                        self.website_ready(url)
                    else:
                        self.begin(3, 'Website name saved', 'Your website is still private.')
                        text(self.body, url, 'title').set_selectable(True)
                        text(self.body, 'Choose Set up website when you’re ready to publish.')
                        self.show('Back to Accounts', self.accounts)
                    return
                if account == 'guide-website':
                    self.results[account] = result
                    self.website_ready(result)
                    return False
                self.draw()
                if not (self.prepared and self.stage == 'pending'):
                    self.message(result)
            return False
        GLib.timeout_add(80, poll)

    def name_prompt(self, kind, detail, send):
        live = kind.endswith('-public')
        match = accounts.events.SITE.fullmatch(detail)
        if not match:
            raise ValueError
        if kind.startswith('confirm-'):
            self.begin(3, 'Change the public address?' if live else 'Save this website name?',
                       'The old link will stop working. The website will briefly go offline.' if live
                       else 'This changes the Pi’s private Tailscale name. The website stays private.')
            text(self.body, detail, 'title').set_selectable(True)
            text(self.body, 'Update any bookmarks or shortcuts that use the old name.')
            if live:
                text(self.body, 'Anyone can reach the new sign-in page. Your website password stays the same. Keep power and Wi-Fi on while we check the new link.')
            self.show('Change address' if live else 'Save name', lambda: send('approve'), lambda: send(None), 'Cancel')
            return
        self.begin(3, 'Website name', 'Choose the first part of your address. The ending belongs to your Tailscale network.')
        entry = self.field('Website name', match[1])
        text(self.body, 'ADDRESS PREVIEW', 'section')
        preview = text(self.body, detail, 'title')
        preview.set_selectable(True)
        text(self.body, 'This changes the Pi’s name in Tailscale too. Your CloudStick display name stays the same.')
        self.show('Review name', lambda: send(entry.get_text().lower()), lambda: send(None), 'Cancel')
        review = self.right.get_children()[0]

        def update(widget):
            value = widget.get_text()
            try:
                if not value.isascii():
                    raise ValueError
                address = accounts.events.named_origin(detail, value.lower())
            except ValueError:
                preview.set_text('Use 1–63 letters, numbers or hyphens. Include a letter. Keep hyphens inside the name.')
                review.set_sensitive(False)
                return
            preview.set_text(address)
            review.set_sensitive(address != detail)

        entry.connect('changed', update)
        update(entry)
        entry.grab_focus()
        entry.select_region(0, -1)

    def prompt(self, kind, detail, reply):
        def send(answer):
            if reply.done():
                return
            self.waiting('Checking account')
            if not reply.done():
                reply.set_result(answer)

        def ask(title, callback):
            self.show(title, callback, lambda: send(None), 'Cancel')

        if kind in ('name-public', 'name-private', 'confirm-name-public', 'confirm-name-private'):
            self.name_prompt(kind, detail, send)
            return
        if kind == 'name-step':
            self.waiting({'changing': 'Changing the website name',
                          'checking': 'Checking your new sign-in page',
                          'restoring': 'Restoring the previous name'}[detail])
            text(self.body, 'Keep power and Wi-Fi on. A website address can take about 10 minutes to update.')
            self.root.show_all()
            reply.set_result(None)
            return
        if kind == 'publish':
            if not re.fullmatch(accounts.events.ORIGIN, detail):
                raise ValueError
            self.begin(3, 'Publish this website?', 'Anyone on the internet will be able to reach this sign-in page.')
            text(self.body, detail, 'title').set_selectable(True)
            text(self.body, 'Use only test files. Visitors need your website login. Maintenance stays private.')
            text(self.body, 'This may restart the website. The link stays on after the Pi restarts.')
            def approve():
                self.website_started = time.monotonic()
                send('approve')

            self.show('Publish website', approve, lambda: send(None), 'Keep private')
            return
        if kind == 'website-step':
            self.website_step(detail)
            reply.set_result(None)
            return
        if kind in ('browser', 'website-permission'):
            permission = kind == 'website-permission'
            pattern = accounts.events.FUNNEL_PERMISSION if permission else accounts.events.BROWSER
            if not pattern.fullmatch(detail):
                raise ValueError
            title = 'Scan to allow Funnel' if permission else 'Scan to connect Tailscale'
            self.begin(3, title, 'Approve in Tailscale on your phone. This screen updates automatically.')
            try:
                size, bits = self.card.qr_pixels(detail)
                n = size + 8
                pixels = bytearray(b'\xff' * (n*n*3))
                for i, bit in enumerate(bits):
                    if bit:
                        pos = ((i//size+4)*n+i%size+4)*3
                        pixels[pos:pos+3] = bytes(3)
                image = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(pixels)),
                    GdkPixbuf.Colorspace.RGB, False, 8, n, n, n*3)
                width = max(1, (184 if self.root.get_size()[1] < 500 else 260)//n)*n
                qr = Gtk.Image.new_from_pixbuf(image.scale_simple(width, width, GdkPixbuf.InterpType.NEAREST))
                self.body.pack_start(qr, False, False, 0)
                self.message('Keep this sign-in code private.')
            except (ValueError, OSError, GLib.Error):
                text(self.body, 'Open this private link on your phone.')
                text(self.body, detail)
            self.show()
            if not reply.done():
                reply.set_result(None)
            return
        if kind == 'confirm' and detail != 'Sign in to Filen on this Pi?':
            self.begin(3, 'Confirm account action', detail)
            ask('Approve', lambda: send('approve'))
            return
        if kind == 'confirm' and detail == 'Sign in to Filen on this Pi?':
            self.begin(3, 'Sign in to Filen',
                       'This Pi saves your Filen login in an unencrypted file for automatic backup. '
                       'Anyone who can read that file can access your account.')
            email = self.field('Email address')
            password = self.field('Filen password', secret=True)

            def submit():
                user = email.get_text().strip()
                key = password.get_text()
                if not all(s and s.isprintable() and len(s.encode()) <= 470 for s in (user, key)):
                    self.message('Check your email and password. Both fields are required.', True)
                    return
                self.saved_email, self.saved_password = user, key
                send('approve')
            ask('Sign in', submit)
            email.grab_focus()
            return
        if kind == 'text' and detail == 'Filen email address' and self.saved_email is not None:
            value, self.saved_email = self.saved_email, None
            send(value)
            return
        if kind == 'secret' and detail == 'Filen password' and self.saved_password is not None:
            value, self.saved_password = self.saved_password, None
            send(value)
            return
        if kind == 'secret' and detail == 'Filen verification code':
            self.begin(3, 'Verify your Filen sign-in', 'Enter the current code from your authenticator app.')
            code = self.field('Verification code', secret=True)
            ask('Verify', lambda: send(code.get_text().strip()) if code.get_text().strip() else
                self.message('Enter the current code.', True))
            code.grab_focus()
            return
        if kind in ('folder', 'existing'):
            identity, default, choices = detail
            self.begin(3, 'Choose your backup folder', identity)
            text(self.body, 'Enter the exact name of an existing empty folder. No new folder will be created.'
                 if kind == 'existing' else 'Choose an empty folder in Filen or type a new name to create one. Folders with files are protected.')
            name = self.field('Filen folder', default)

            if choices:
                text(self.body, 'Folders from Filen · up to 60 shown. You can also type a name above.')
                folders = Gtk.ComboBoxText()
                for folder in choices:
                    folders.append_text(folder)
                folders.connect('changed', lambda item: name.set_text(item.get_active_text() or ''))
                self.body.pack_start(folders, False, False, 0)
                folders.set_active(-1)
                if default.removeprefix('/') in choices:
                    folders.set_active(choices.index(default.removeprefix('/')))
            if kind == 'folder':
                def create():
                    if choices:
                        folders.set_active(-1)
                    name.set_text('')
                    name.set_placeholder_text('Type a new folder name')
                    name.grab_focus()
                button(self.body, 'New folder', create)

            def choose():
                try:
                    answer = self.card.folder_reply(kind, detail, name.get_text())
                except ValueError:
                    self.message('Use 1–64 letters, digits, _ or -.', True)
                    return
                send(answer)
            ask('Check folder', choose)
            return
        raise ValueError


def main(card):
    Setup(card)
    Gtk.main()

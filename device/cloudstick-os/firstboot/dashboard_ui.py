"""CloudStick Home for the graphical SD image."""
import os
import pwd
import threading
from functools import lru_cache

import dashboard
import gi
import recovery_tools
from home import HERE

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

CSS = b"""
window {background:#edf5f3;}
label, button, entry {font:15px Inter, 'DejaVu Sans', sans-serif;color:#0b3342;}
#page {padding:16px 24px;}
#title {font-size:21px;font-weight:bold;}
#small {font-size:13px;color:#48646d;}
#hero {background:linear-gradient(120deg,#093441,#126761);border-radius:18px;}
#copy {padding:16px 20px;}
#eyebrow {color:#89ebd4;font-size:13px;font-weight:bold;letter-spacing:1px;}
#heading {color:white;font-size:29px;font-weight:bold;}
#hint {color:white;font-size:14px;}
#rail {background:#d7ebe8;border-radius:8px;padding:5px 9px;color:#34545a;font-size:13px;}
#current {background:#075e59;color:white;font-weight:bold;border-radius:8px;padding:5px 9px;font-size:13px;}
#card {background:white;border-radius:15px;padding:13px 15px;}
#fingerprint {font: bold 16px monospace;color:#066b63;}
#value {font-size:18px;font-weight:bold;}
#value.good {color:#05665c;}
#value.attention {color:#964212;}
#group {font-size:13px;font-weight:bold;color:#335960;letter-spacing:1px;}
#system {background:transparent;border:1px solid #b3cfca;}
#system:hover {background:#d7ebe8;}
button {background:#d7ebe8;padding:6px 15px;border:0;min-height:30px;
border-radius:12px;box-shadow:none;text-shadow:none;}
button:hover {background:#c0e0da;}
button#primary {background:#066b63;color:white;}
button#primary label {color:white;}
button#primary:hover {background:#00534f;}
button:focus {outline:2px solid #ea9e32;outline-offset:-3px;}
entry {min-height:32px;}
"""


def box(parent, style='', horizontal=False, gap=10, grow=False):
    widget = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL,
                     spacing=gap)
    if style:
        widget.set_name(style)
    if isinstance(parent, Gtk.Stack):
        parent.add(widget)
    else:
        parent.pack_start(widget, grow, True, 0)
    return widget


def label(parent, text='', style='', grow=False):
    item = Gtk.Label(label=text, xalign=0)
    if style:
        item.set_name(style)
    if grow:
        item.set_ellipsize(Pango.EllipsizeMode.END)
    parent.pack_start(item, grow, True, 0)
    return item


@lru_cache(maxsize=4)
def artwork(filename, width, height):
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(str(HERE / filename), width, height, True)


def art(filename, width, height):
    return Gtk.Image.new_from_pixbuf(artwork(filename, width, height))


class Home:
    def __init__(self, device, finished):
        provider = Gtk.CssProvider()
        screen = Gdk.Display.get_default().get_monitor(0).get_workarea()
        large = screen.height >= 900 and screen.width >= 1400
        provider.load_from_data(CSS + (b'''
        #heading {font-size:40px;}
        #eyebrow, #hint {font-size:18px;}
        #small {font-size:17px;}
        #copy {padding:20px 30px;}
        button {font-size:18px;min-height:38px;}
        ''' if large else b''))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, 600)
        self.window = Gtk.Window(title='CloudStick Home')
        self.window.set_default_size(800, 480)
        self.window.connect('destroy', lambda *_: Gtk.main_quit())
        self.pages = Gtk.Stack()
        self.window.add(self.pages)
        self.fields = {}
        self.buttons = {}
        splash = box(self.pages, 'hero')
        splash.set_valign(Gtk.Align.FILL)
        splash.pack_start(art('cloud.svg', 110, 90), True, False, 0)
        self.splash = splash
        self.main = self.page('CloudStick Home', 'Settings', lambda: self.show(self.settings))
        rail = box(self.main, horizontal=True, gap=6)
        rail.set_homogeneous(True)
        self.steps = [label(rail, text, 'rail', True) for text in
                      ('1   Network', '2   Storage', '3   Installation', '4   Accounts')]
        for item in self.steps:
            item.set_xalign(0.5)
        self.rail = rail
        rail.set_no_show_all(True)
        for item in self.steps:
            item.show()
        hero = Gtk.Overlay()
        self.main.pack_start(hero, True, True, 0)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        body.set_name('hero')
        hero.add(body)
        hills = art('hills.svg', 294, 106)
        hills.set_halign(Gtk.Align.END)
        hills.set_valign(Gtk.Align.END)
        body.pack_end(hills, False, False, 0)
        copy = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        copy.set_name('copy')
        copy.set_valign(Gtk.Align.CENTER)
        hero.add_overlay(copy)
        self.name = label(copy, '', 'eyebrow')
        self.heading = label(copy, '', 'heading')
        self.heading.set_max_width_chars(30)
        self.heading.set_line_wrap(True)
        self.hint = label(copy, '', 'hint')
        self.hint.set_line_wrap(True)
        self.hint.set_max_width_chars(48)
        self.hint.set_xalign(0)
        copy.set_halign(Gtk.Align.START)
        self.tally = label(copy, '', 'eyebrow')
        row = box(self.main, horizontal=True)
        row.set_homogeneous(True)
        for title, key, sub in [('Wi-Fi', 'wifi', 'internet'), ('USB drive', 'drive', 'Backup source'),
                                ('Filen backup', 'filen_service', 'activity')]:
            tile = box(row, 'card', gap=6, grow=True)
            label(tile, title, 'small')
            self.fields[key] = label(tile, '', 'value')
            if key in ('wifi', 'filen_service'):
                self.fields[sub] = label(tile, '', 'small')
            else:
                label(tile, sub, 'small')
        actions = box(self.main, horizontal=True)
        self.button(actions, 'Wi-Fi', lambda: self.show(self.network), grow=True)
        self.button(actions, 'Storage', lambda: self.show(self.storage), grow=True)
        self.details_button = self.button(actions, 'Backup details', lambda: self.show(self.details), True, True)
        self.setup = self.button(actions, 'Accounts', lambda: self.open('setup'), grow=True)
        self.website_bar = box(self.main, horizontal=True)
        self.website_bar.set_no_show_all(True)
        label(self.website_bar, 'Last verified website', 'small')
        self.website_url = label(self.website_bar, '', 'small', True)
        self.website_url.set_selectable(True)
        self.website_url.set_width_chars(8)
        self.copy_site = self.button(self.website_bar, 'Copy link', self.copy_website)
        self.open_site = Gtk.LinkButton.new_with_label('about:blank', 'Open')
        self.website_bar.pack_start(self.open_site, False, False, 0)
        for child in self.website_bar.get_children():
            child.show()
        self.main.add(Gtk.Separator())
        foot = box(self.main, horizontal=True)
        self.space = label(foot, '', 'small', True)
        self.guardian = label(foot, '', 'small', True)
        self.tail = label(foot, '', 'small')
        self.details = self.page('Backup details')
        panel = box(self.details, 'card', grow=True)
        for title, key in [('Activity', 'activity'), ('Verified versions to date', 'versions'),
                           ('Filen service', 'filen_service'), ('USB backup source', 'drive'),
                           ('USB recovery monitor', 'watcher'), ('Guardian checks', 'guardian'),
                           ('Local website', 'website')]:
            self.fields['detail_' + key] = self.line(panel, title)
        label(self.details, 'Allow 5 quiet minutes after edits. Verified versions include history.', 'small')
        self.button(self.details, 'Refresh', lambda: self.open('refresh'), True)
        self.network = self.page('Wi-Fi and guest access')
        panel = box(self.network, 'card', grow=True)
        self.fields['detail_wifi'] = self.line(panel, 'Wi-Fi')
        self.fields['detail_internet'] = self.line(panel, 'Internet')
        self.wifi_guardian = self.line(panel, 'Guardian timer')
        self.advice = label(panel, '')
        self.scan_message = label(self.network, '', 'small')
        row = box(self.network, horizontal=True)
        self.retry = self.button(row, 'Retry scan', lambda: self.open('retry'), True, True)
        self.button(row, 'Change Wi-Fi or sign in', lambda: self.open('wifi'), grow=True)
        self.button(row, 'Open desktop', self.window.destroy, grow=True)
        self.storage = self.page('Storage calculator')
        row = box(self.storage, horizontal=True)
        label(row, 'USB drive size', 'value', True)
        self.sizes = []
        for size in recovery_tools.SIZES:
            radio = Gtk.RadioButton.new_with_label_from_widget(
                self.sizes[0] if self.sizes else None, f'{size} GiB')
            self.sizes.append(radio)
            row.add(radio)
        self.sizes[1].set_active(True)
        panel = box(self.storage, 'card', grow=True)
        self.free = self.line(panel, 'SD space available')
        self.required = self.line(panel, 'Free space required')
        self.explain = label(panel, '', 'small')
        self.result = label(panel, '', 'value')
        label(self.storage, 'Choose a size at first setup. Estimates only. No live resizing.', 'small')
        self.button(self.storage, 'Update estimate', lambda: self.open('refresh'), True)
        for radio in self.sizes:
            radio.connect('toggled', self.calculate)
        self.settings = self.page('Settings')
        panel = box(self.settings, 'card', gap=7)
        line = box(panel, horizontal=True)
        label(line, 'Device name')
        self.entry = Gtk.Entry(max_length=30)
        line.pack_start(self.entry, True, True, 0)
        self.save = self.button(line, 'Save', self.rename, True)
        self.notice = label(panel, '', 'small')
        line = box(panel, horizontal=True)
        label(line, 'Find the Pi address and SSH settings', 'small', True)
        self.button(line, 'Connection details', lambda: self.show(self.connection), True)
        self.connection = self.page('Connection details', 'Back to Settings', lambda: self.show(self.settings))
        info = box(self.connection, 'card', gap=8)
        self.fields['address'] = self.line(info, 'Wi-Fi address')
        self.fields['remote'] = self.line(info, 'Tailscale address · away from home')
        for key in ('remote', 'address'):
            self.fields[key].set_selectable(True)
        self.line(info, 'Pi username').set_text(pwd.getpwuid(os.getuid()).pw_name)
        self.fields['ssh'] = self.line(info, 'SSH service')
        self.fields['ssh_startup'] = self.line(info, 'Start SSH after restart')
        info = box(self.connection, 'card', gap=8)
        label(info, 'Local public key file  ·  ED25519', 'small')
        self.fields['fingerprint'] = label(info, '', 'fingerprint')
        self.fields['fingerprint'].set_selectable(True)
        label(info, 'Away from home, connect both devices to Tailscale. Stop if the fingerprint differs.', 'small')
        self.ssh_notice = label(self.connection, 'SSH allows network login. Changes persist after restart.', 'small')
        row = box(self.connection, horizontal=True)
        self.ssh_busy = False
        self.ssh_button = self.button(row, 'Checking SSH…', self.toggle_ssh, True, grow=True)
        self.button(row, 'Refresh now', lambda: self.open('refresh'))
        groups = box(self.settings, horizontal=True, gap=12)
        groups.set_homogeneous(True)
        network = box(groups, 'card', gap=6, grow=True)
        label(network, 'CONNECTIONS', 'group')
        row = box(groups, 'card', gap=6, grow=True)
        label(row, 'STORAGE & SOFTWARE', 'group')
        self.button(network, 'Wi-Fi and guest access', lambda: self.show(self.network), grow=True)
        self.button(row, 'Storage calculator', lambda: self.show(self.storage), grow=True)
        help_button = self.button(network, 'Remote help', lambda: self.open('direct'), grow=True)
        help_button.set_label('Pair a laptop or review access')
        import updates_ui
        system = box(self.settings, horizontal=True)
        system.set_homogeneous(True)
        self.button(system, 'Language, region and keyboard', lambda: self.open('system'),
                    grow=True).set_name('system')
        self.button(system, 'Return to Raspberry Pi desktop', self.window.destroy,
                    grow=True).set_name('system')
        self.update_name(device, finished)
        self.updates = updates_ui.Controls(self, row)
        self.values({})

    def page(self, title, action='Back to Home', handler=None):
        page = box(self.pages, 'page', gap=12)
        header = box(page, horizontal=True)
        header.add(art('cloud.svg', 46, 38))
        label(header, title, 'title', True)
        self.button(header, action, handler or (lambda: self.show(self.main)))
        return page

    def show(self, page):
        self.pages.set_visible_child(page)

    def button(self, parent, title, callback, primary=False, grow=False):
        button = Gtk.Button(label=title)
        if primary:
            button.set_name('primary')
        button.connect('clicked', lambda *_: callback())
        parent.pack_start(button, grow, True, 0)
        self.buttons[title] = button
        return button

    def line(self, panel, title):
        row = box(panel, horizontal=True, grow=True)
        label(row, title, grow=True)
        return label(row, '', 'value')

    def ssh_action(self):
        state = self.reading.get('ssh')
        startup = self.reading.get('ssh_startup')
        if state == 'Running' or startup == 'On':
            return False
        if state in ('Stopped', 'Failed') and startup == 'Off':
            return True
        return None

    def toggle_ssh(self):
        target = self.ssh_action()
        if self.ssh_busy or target is None:
            return
        self.ssh_busy = True
        self.ssh_button.set_sensitive(False)
        self.ssh_notice.set_text('Approve the change in the system window.')

        def done(verified):
            self.ssh_busy = False
            self.open('refresh')
            self.ssh_notice.set_text(('SSH is on.' if target else 'SSH service is off.')
                                     if verified else 'Change unconfirmed. Check both SSH settings above.')
            return False

        def run():
            GLib.idle_add(done, dashboard.change_ssh(target))

        threading.Thread(target=run, daemon=True).start()

    def rename(self):
        try:
            self.update_name(dashboard.rename(self.entry.get_text()), True)
            self.notice.set_text('Saved on this display. The network hostname is unchanged.')
        except ValueError:
            self.notice.set_text('Start with a letter or digit. Use letters, numbers, spaces, - or _.')
        except OSError:
            self.notice.set_text('Could not save. Close setup and try again.')

    def update_name(self, device, finished):
        self.finished = finished
        self.name.set_text(device.upper())
        self.entry.set_text(device)
        self.entry.set_sensitive(bool(finished))
        self.save.set_sensitive(bool(finished))
        self.notice.set_text('This changes the name on Home only.' if finished else 'Finish setup to edit this name.')

    def message(self, value):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                                   buttons=Gtk.ButtonsType.CLOSE, text=value)
        dialog.run()
        dialog.destroy()

    def scanning(self, message, enabled):
        self.retry.set_sensitive(enabled)
        self.scan_message.set_text(message)

    def calculate(self, *_):
        for target, radio in zip(recovery_tools.SIZES, self.sizes):
            if radio.get_active():
                free, required, result = recovery_tools.estimate(self.snapshot, target)
                self.free.set_text(free)
                self.required.set_text(required)
                self.result.set_text(result)
                note = ''
                if self.snapshot and self.snapshot[1] != target * recovery_tools.GIB:
                    note = 'Includes 10.25 GiB system reserve'
                    if self.snapshot[1]:
                        note += f' and a separate {self.snapshot[1] // recovery_tools.GIB} GiB safety copy'
                self.explain.set_text(note)
                break

    def copy_website(self):
        url = self.website_url.get_text()
        if url and url == self.open_site.get_uri():
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(url, -1)
            self.copy_site.set_label('Copied')

    def values(self, data):
        unavailable = data == ('Unavailable',) * 3
        if not isinstance(data, dict):
            data = {}
        self.reading = data
        action = self.ssh_action()
        self.ssh_button.set_sensitive(action is not None and not self.ssh_busy)
        self.ssh_button.set_label({True: 'Turn SSH on', False: 'Turn SSH off', None: 'SSH unavailable'}[action])
        self.snapshot = data.get('capacity')
        self.calculate()
        schedule = data.get('guardian', 'Checking…')
        if schedule == 'Running':
            schedule = 'Scheduled'
        self.wifi_guardian.set_text(schedule)
        outcome = data.get('guardian_result') if schedule == 'Scheduled' else None
        self.guardian.set_text('Guardian  ·  ' + (outcome or schedule))
        self.advice.set_text(recovery_tools.guidance(data.get('wifi'), data.get('internet')))
        title, hint = dashboard.headline(data, self.finished)
        self.heading.set_text('Status unavailable' if unavailable else title)
        self.hint.set_text('Home will check again automatically.' if unavailable else hint)
        for key, field in self.fields.items():
            value = data.get(key.removeprefix('detail_'), 'Checking…')
            field.set_text((outcome or schedule) if key == 'detail_guardian' else value)
            if key in ('wifi', 'drive', 'filen_service'):
                style = field.get_style_context()
                for name, states in (('good', ('Connected', 'Read-only', 'Running')),
                                     ('attention', ('Disconnected', 'Check drive', 'Failed', 'Stopped'))):
                    if value in states:
                        style.add_class(name)
                    else:
                        style.remove_class(name)
        stage = data.get('setup')
        ready = self.finished and stage == 'ready'
        self.rail.set_visible(bool(data) and not ready)
        current = 0 if not self.finished else 1 if stage == 'new' else 2
        for index, item in enumerate(self.steps):
            item.set_name('current' if index == current else 'rail')
        url = data.get('public_address', '') if ready else ''
        if not isinstance(url, str) or not dashboard.setup_progress.SITE_URL.fullmatch(url):
            url = ''
        if url != self.website_url.get_text():
            self.copy_site.set_label('Copy link')
            self.website_url.set_text(url)
            self.website_url.set_tooltip_text(url)
            self.open_site.set_uri(url or 'about:blank')
        self.website_bar.set_visible(bool(url))
        self.setup.set_label('Accounts' if ready else 'Open setup')
        self.setup.set_name('secondary' if ready else 'primary')
        self.details_button.set_name('primary' if ready else 'secondary')
        self.tally.set_text(self.summary(data))
        self.space.set_text('USB storage  ·  ' + data.get('space', 'Checking…'))
        self.tail.set_text('Tailscale  ·  ' + data.get('tailscale_service', 'Checking…'))

    def summary(self, data):
        count = data.get('versions', 'Unknown')
        if data.get('setup') != 'ready' or data.get('filen_service') != 'Running':
            return ''
        if count in ('Unknown', '0'):
            return 'No verified versions reported'
        return f'Verified versions to date   {count}'

    def refresh_activity(self):
        # Only the private, bounded status record needs frequent updates.
        # Keep the existing slower schedule for service and network probes.
        data = self.reading
        if self.window.get_visible() and data.get('filen_service') == 'Running':
            status = dashboard.activity('Running', dashboard.cloudstick_status.boot_id())
            if any(data.get(key) != value for key, value in status.items()):
                data.update(status)
                title, hint = dashboard.headline(data, self.finished)
                self.heading.set_text(title)
                self.hint.set_text(hint)
                self.tally.set_text(self.summary(data))
                for key in ('activity', 'detail_activity', 'detail_versions'):
                    self.fields[key].set_text(status[key.removeprefix('detail_')])
        return True

    def visible(self, show):
        if show:
            self.window.show_all()
            self.window.present()
        else:
            self.window.hide()

    def reveal(self):
        self.show(self.main)

    def start(self, open_app, tick, autostart):
        self.open = open_app
        self.window.fullscreen()
        self.visible(True)
        self.show(self.splash)

        def begin():
            tick()
            self.updates.begin()
            GLib.timeout_add(1000, self.refresh_activity)
            GLib.timeout_add(500, lambda: (tick(), True)[1])
            return False

        GLib.timeout_add(1500 if autostart else 1, begin)
        try:
            Gtk.main()
        finally:
            self.updates.close()

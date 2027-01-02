"""Home update controls. Only the supervisor activates a queued version."""
from concurrent.futures import ThreadPoolExecutor

from gi.repository import GLib, Gtk

EVENTS = {'base': 'Original version', 'queued': 'Update queued for next launch',
          'installed': 'Startup check passed', 'restore': 'Rollback queued for next launch',
          'restored': 'Previous version restored', 'failed': 'Update failed. Previous version kept.',
          'interrupted': 'Interrupted update. Previous version kept.',
          'late': 'Home closed unexpectedly. Original version restored.',
          'fallback': 'Startup failed. Original version restored.'}


class Controls:
    def __init__(self, app, row):
        from dashboard_ui import box, label
        self.app = app
        self.page = app.page('Software updates')
        app.button(row, 'Updates', lambda: app.show(self.page), grow=True)
        panel = box(self.page, 'card', grow=True)
        self.version = app.line(panel, 'CloudStick Home')
        self.status = label(panel, '', 'value')
        self.info = label(panel, '', 'small')
        self.auto = Gtk.CheckButton(label='Automatically install signed Home updates on next launch')
        panel.add(self.auto)
        self.auto.connect('clicked', self.toggle)
        self.device = label(self.page, 'Checking automatic device updates…', 'small')
        self.device.set_line_wrap(True)
        actions = box(self.page, horizontal=True)
        self.check = app.button(actions, 'Check now', self.search, grow=True)
        self.install = app.button(actions, 'Queue update', self.queue, True, True)
        self.restore = app.button(actions, 'Roll back', self.rollback, grow=True)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.offer = None
        self.busy = self.syncing = self.closed = False
        self.timer = None
        self.disable()
        self.version.set_text('CloudStick Home')
        self.status.set_text('Checking update settings…')

    def disable(self):
        for button in (self.check, self.install, self.restore, self.auto):
            button.set_sensitive(False)

    def close(self):
        self.closed = True
        if self.timer is not None:
            GLib.source_remove(self.timer)
        # Drain accepted writes after the GTK loop ends, before releasing the
        # supervisor's instance lock. Never wait for the worker inside GTK.
        self.pool.shutdown(wait=True, cancel_futures=False)

    def begin(self):
        self.submit('start')
        self.timer = GLib.timeout_add_seconds(21600, self.periodic)

    def periodic(self):
        self.search()
        return True

    def refresh(self):
        self.submit('refresh')

    def toggle(self, button):
        if not self.syncing:
            self.submit('toggle', button.get_active())

    def search(self):
        if self.check.get_sensitive():
            self.submit('check')

    def queue(self):
        if self.offer and self.install.get_sensitive():
            self.submit('queue', self.offer)

    def rollback(self):
        if self.restore.get_sensitive():
            self.submit('rollback')

    def submit(self, action, value=None):
        if self.busy or self.closed:
            return
        self.busy = True
        self.disable()
        self.info.set_text('Checking update settings…' if action in ('refresh', 'start')
                           else 'Checking for a signed release…' if action == 'check'
                           else 'Saving your choice…')
        future = self.pool.submit(work, action, value, bool(self.app.finished))
        future.add_done_callback(lambda result: GLib.idle_add(self.complete, result))

    def complete(self, future):
        import home_updates as updates
        if self.closed:
            return False
        self.busy = False
        if hasattr(self, 'device'):
            import event_history
            rows = event_history.update_events()
            self.device.set_text('Device updates · ' + (event_history.MESSAGES[rows[-1][1]] if rows
                                 else 'No report yet.') + '  Buttons below apply to Home only.')
        self.offer = None
        try:
            state, version, enabled, self.offer, message = future.result()
        except updates.ERRORS:
            self.version.set_text('Version unconfirmed')
            self.status.set_text('Update information unavailable')
            self.info.set_text('Check update settings and free space before trying again.')
            return False
        if version is None:
            self.version.set_text('Version unconfirmed')
            self.status.set_text('We could not verify which Home is open.')
            self.info.set_text(message)
            return False
        self.version.set_text(f'Home revision {version}' if version else 'Original Home')
        self.status.set_text(EVENTS.get(state['event'], 'Check update state'))
        self.info.set_text(message)
        self.syncing = True
        self.auto.set_active(state['automatic'])
        self.syncing = False
        self.auto.set_sensitive(enabled)
        self.check.set_sensitive(enabled)
        self.install.set_sensitive(enabled and bool(self.offer))
        self.restore.set_sensitive(enabled and state['previous'] is not None)
        return False


def work(action, value, finished):
    """Serialized worker. Only plain data crosses the GTK thread boundary."""
    # Load the release client off the first-paint path, on the existing worker.
    import home_updates as updates
    if action == 'start':
        updates.ready()
    state = updates.load()
    active = updates.verify(state['active']) if state['active'] else None
    unknown = (state, None, False, None, 'Check free space and reopen Home before trying again.')
    if not updates.observed(active):
        return unknown
    version = active['revision'] if active else 0
    trusted = updates.TRUST.is_file()
    offer = None
    message = ''
    if state['pending'] is None and trusted and finished:
        try:
            if action == 'toggle':
                updates.save(dict(state, automatic=value))
                message = 'Preference saved. Checks run every six hours while Home is open.'
            elif action == 'queue':
                updates.stage(value)
            elif action == 'rollback':
                updates.rollback()
            elif action in ('start', 'check'):
                raw = updates.fetch()
                signed = updates.verify(raw)
                revision = signed['revision']
                if state != updates.load() or not updates.observed(active):
                    return unknown
                status = updates.offer_status(state, active, signed)
                if status == 'home_current':
                    message = 'Home matches the signed release.'
                elif status == 'home_held':
                    message = 'This offer will not be installed automatically. Check the last update result.'
                elif state['automatic']:
                    updates.stage(raw, automatic=True)
                else:
                    offer = raw
                    message = f'Signed revision {revision} available. Queue it to apply on next launch.'
        except updates.ERRORS:
            message = ('Check failed. No trusted release received.' if action in ('start', 'check')
                       else 'Could not confirm your choice. Check the status and available space.')
        latest = updates.load()
        if latest['active'] != state['active'] or not updates.observed(active):
            return unknown
        state = latest
    if state['pending'] is not None:
        message = 'Return to the desktop and reopen CloudStick Home to apply.'
    elif not trusted:
        message = 'Waiting for a trusted publisher key. Online checks are off.'
    elif not finished:
        message = 'Complete setup before checking for updates.'
    return state, version, trusted and finished and state['pending'] is None, offer, message

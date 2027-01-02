"""Unprivileged CloudStick Home. No credentials, management ports or service changes."""
import fcntl
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import desktop_wifi
import wizard

HERE = Path(__file__).resolve().parent
if not (HERE / 'readings.py').exists():
    sys.path.extend([str(HERE.parent), str(HERE.parents[2] / 'installer/manager')])
import cloudstick_status
import readings

PANEL = Path('/usr/share/cloudstick-card/panel.py')


def preferences():
    try:
        state = wizard.read()
        return state['name'], state['finished']
    except (ValueError, OSError, TypeError):
        return 'CloudStick', None


def measure():
    before = cloudstick_status.boot_id()
    services = readings.service_status()
    mount = readings.readonly_mount()
    try:
        result = desktop_wifi.read_nm('-t', '-f', 'TYPE,STATE', 'device', 'status')
        wifi = 'Connected' if 'wifi:connected' in result.splitlines() else (
            'Disconnected' if 'wifi:disconnected' in result.splitlines() else 'Unavailable')
    except (OSError, subprocess.SubprocessError, UnicodeError):
        wifi = 'Unknown'
    current = before is not None and before == cloudstick_status.boot_id()
    fields = cloudstick_status.project(
        services, datetime.now(UTC), same_boot=current, monitor_active=None,
        port=None, mount=mount)['fields']
    website = fields['website']['value']
    drive = fields['read_only_mount']['value']
    return (wifi if current else 'Unknown',
            {True: 'Read-only', False: 'Check drive'}.get(drive, 'Unconfirmed'),
            {'active': 'Running', 'inactive': 'Stopped', 'failed': 'Failed',
             'not-installed': 'Not installed'}.get(website, 'Unknown'))


def run(autostart):
    if (HERE / 'image-edition').is_file():
        import dashboard
        import dashboard_ui as shell_ui
        import event_history
        import recovery_tools

        def collect():
            data = dashboard.measure()
            event_history.observe(data)
            return data
    else:
        import shell_ui
        collect = measure
    os.umask(0o077)
    lock = (Path.home() / '.cloudstick-home.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    if (HERE / 'image-edition').is_file():
        event_history.record({'desktop': 'opened'})
    native = (HERE / 'image-edition').is_file() and PANEL.is_file()
    name, finished = preferences()
    ui = shell_ui.Home(name, finished)
    worker = ThreadPoolExecutor(max_workers=1)
    pending = None
    started = displayed = None
    child = None
    launched = False
    scan = None
    next_scan = 0

    def open_app(action):
        nonlocal child, started, displayed, scan
        if action == 'retry':
            if scan is None and time.monotonic() >= next_scan and child is None:
                ui.scanning('Checking whether Wi-Fi can scan…', False)
                scan = worker.submit(recovery_tools.retry_scan)
            return
        if action == 'refresh':
            started = displayed = None
            ui.values(('Checking…',) * 3)
            return
        if child is not None:
            return
        try:
            if action == 'setup':
                app = PANEL if native else HERE / 'graphical.py'
                child = subprocess.Popen([sys.executable, '-IB', str(app)])
            elif action == 'direct':
                child = subprocess.Popen([sys.executable, '-IB', str(HERE / 'direct_ui.py')])
            elif action == 'wifi':
                child = subprocess.Popen([sys.executable, '-IB', str(HERE / 'desktop_wifi.py')])
            elif action == 'system':
                child = subprocess.Popen(['/usr/bin/rpcc'])
            else:
                child = desktop_wifi.browser()
        except OSError:
            ui.message('Could not open that window. Check the desktop installation.')
            return
        ui.visible(False)

    def tick():
        nonlocal child, launched, pending, started, displayed
        nonlocal scan, next_scan
        now = time.monotonic()
        if scan is not None and scan.done():
            ui.scanning(scan.result(), False)
            scan = None
            next_scan = now + 30
            open_app('refresh')
        if next_scan and now >= next_scan:
            next_scan = 0
            ui.scanning('', True)
        if not launched:
            launched = True
            ui.values(('Checking…',) * 3)
            ui.reveal()
            if autostart and (finished is False or
                              (native and (Path.home() / '.cloudstick-resume').is_dir())):
                open_app('setup')
        if child is not None:
            if child.poll() is None:
                return
            if native and child.args[-1] in (str(HERE / 'desktop_wifi.py'), str(PANEL)):
                ui.reveal()
            ui.update_name(*preferences())
            if child.returncode:
                ui.message('The window closed unexpectedly. You can try again.')
            child = None
            started = displayed = None
            ui.values(('Checking…',) * 3)
            ui.visible(True)
        # A new poll never renews a previous observation. Count collection
        # latency too, and discard in-flight results invalidated by a refresh.
        if pending is not None and pending.done():
            completed, pending = pending, None
            if started is not None and now - started < 20:
                # A failed observation must clear the old snapshot without
                # cancelling GTK's recurring poll or spawning an extra worker.
                if completed.exception() is not None:
                    ui.values(('Unavailable',) * 3)
                    displayed = None
                else:
                    ui.values(completed.result())
                    displayed = started
        if displayed is not None and now - displayed >= 20:
            ui.values(('Checking…',) * 3)
            displayed = None
        if pending is None and (started is None or now - started >= 15):
            started = now
            pending = worker.submit(collect)

    try:
        ui.start(open_app, tick, autostart)
    finally:
        worker.shutdown(wait=False, cancel_futures=True)
        lock.close()

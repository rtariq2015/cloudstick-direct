"""Guardian's local Wi-Fi watchdog. Only the two installed systemd units call this."""
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

if __name__ == '__main__':
    if os.geteuid() != 0 or not sys.flags.isolated:
        raise SystemExit(2)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import radio_recovery as radio
import wifi_events as events

STATE = events.PUBLIC.with_name('state.json')
SAMPLE = Path('/run/cloudstick-wifi-sample.json')
LOCK = Path('/run/cloudstick-wifi.lock')
WAIT, STABLE, GAP = 600, 900, 180


def connection():
    """No internet probe. A disabled radio, unmanaged WLAN or login is not an outage."""
    try:
        if radio.command(radio.NM, 'radio', 'wifi') != 'enabled':
            return 'disabled'
        state, auto = radio.command(radio.NM, '-g', 'GENERAL.STATE,GENERAL.AUTOCONNECT',
                                    'device', 'show', 'wlan0').splitlines()
        if auto != 'yes':
            return 'disabled'
        carrier = (radio.WLAN / 'carrier').read_text().strip()
        if not int((radio.WLAN / 'flags').read_text(), 16) & 1:
            return 'disabled'
        if state.split()[0] == '100' and carrier == '1':
            return 'up'
        if state.split()[0] == '30' and carrier == '0':
            return 'down'
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        pass
    return 'unknown'


def scans(since):
    """Observe existing Guardian rescans. Journal messages never authorize a restart."""
    try:
        data = radio.command('/usr/bin/journalctl', '--boot', '--unit=cloudstick-guardian.service',
                             '--quiet', '--no-pager', '--lines=8', '--output=json',
                             '--output-fields=MESSAGE', '--grep=^Wi-Fi controller: WIFI_SCAN_')
        known = {'Wi-Fi controller: WIFI_SCAN_REQUESTED': 'scan',
                 'Wi-Fi controller: WIFI_SCAN_UNAVAILABLE': 'scan_failed'}
        for line in data.splitlines():
            row = json.loads(line)
            stamp = int(row['__MONOTONIC_TIMESTAMP'])
            if stamp > since and row.get('MESSAGE') in known:
                yield stamp, known[row['MESSAGE']]
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return


def load():
    if not os.path.lexists(STATE):
        if os.path.lexists(events.PUBLIC) or os.path.lexists(SAMPLE):
            raise ValueError('Missing restart record')
        return {'events': [], 'locked': False, 'request': ''}
    info = STATE.lstat()
    if (info.st_size > 16384 or info.st_uid or info.st_nlink != 1
            or not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077):
        raise ValueError('Unsafe restart record')
    data = json.loads(STATE.read_bytes())
    if (not isinstance(data, dict) or set(data) != {'events', 'locked', 'request'}
            or not events.valid(data['events']) or type(data['locked']) is not bool
            or type(data['request']) is not str
            or data['request'] and (not data['locked'] or not re.fullmatch('[0-9a-f-]{36}', data['request']))):
        raise ValueError('Invalid restart record')
    return data


class Watch:
    def __init__(self, data, sample, boot, now):
        self.data, self.boot, self.now = data, boot, now
        self.sample = sample if sample.get('boot') == boot else {'boot': boot}
        if data['request'] and data['request'] != boot:
            data['request'] = ''
            self.note('boot')
        # A full /run can leave the pre-attempt sample after the durable
        # request was cleared. Start a fresh healthy interval in that case.
        if data['locked'] and self.sample.get('armed'):
            self.sample = {'boot': boot}
        if not data['events']:
            self.note('watching')

    def note(self, code):
        if code not in events.EVENTS:
            code = 'blocked'
        rows = self.data['events']
        if rows and rows[-1][1] == code and code not in ('scan', 'scan_failed', 'manual'):
            return
        rows.append([int(time.time()), code])
        del rows[:-events.LIMIT]

    def save(self):
        # Never act on an in-memory reservation. Persist lockout before reboot.
        if not os.path.lexists(STATE) or radio.read(STATE) != self.data:
            radio.durable(STATE, self.data)
        if not os.path.lexists(events.PUBLIC) or radio.read(events.PUBLIC) != self.data['events']:
            radio.durable(events.PUBLIC, self.data['events'])
        if stat.S_IMODE(events.PUBLIC.stat().st_mode) != 0o644:
            events.PUBLIC.chmod(0o644)
        radio.durable(SAMPLE, self.sample)

    def observe(self, status):
        s = self.sample
        last = s.get('last', -GAP-1)
        previous = s.get('status')
        if not 0 <= self.now - last <= GAP:
            previous = None
        if previous != status:
            s['since'] = self.now
            s.pop('attempted', None)
        s.update(last=self.now, status=status)
        elapsed = self.now - s['since']
        if status == 'up':
            if previous != 'up' and (previous is not None or self.data['locked']):
                self.note('restored')
            wait = STABLE if self.data['locked'] else 60
            if elapsed >= wait and not s.get('armed') and not self.data['request']:
                s['armed'] = True
                self.data['locked'] = False
                self.note('armed')
            return False
        if status != 'down':
            if status == 'disabled':
                s.pop('armed', None)
            self.note(status)
            return False
        if previous != 'down':
            self.note('lost')
        if self.data['locked'] or not s.get('armed'):
            self.note('locked')
            return False
        return bool(s.get('armed') and elapsed >= WAIT)

    def attempt(self, manual, guard):
        if self.data['request']:
            self.note('uncertain')
            return
        if manual:
            self.note('manual')
        elif not self.sample.get('attempted'):
            self.note('waiting')
            self.sample['attempted'] = True
        self.save()

        def reserve():
            self.data.update(locked=True, request=self.boot)
            self.note('restart' if manual else 'automatic')
            self.save()

        result = guard(manual, reserve)
        if result == 'not_started':
            # No request reached systemd. Allow the queue to work, but
            # require a new healthy interval before automatic recovery.
            self.data.update(request='', locked=True)
            self.sample = {'boot': self.boot}
            self.note(result)
            self.save()
        elif result:
            self.note('uncertain' if self.data['request'] else result)
            if result == 'changed':
                self.sample = {'boot': self.boot, 'armed': self.sample.get('armed', False)}
            self.save()


def main(manual):
    import restart_guard
    os.umask(0o077)
    os.chdir('/')
    os.environ.clear()
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin', LC_ALL='C', SYSTEMD_PAGER='cat')
    with radio.exclusive([LOCK]):
        watch = Watch(load(), radio.read(SAMPLE), radio.boot_id(), int(time.monotonic()))
        status = connection()
        due = watch.observe(status)
        if status == 'down':
            for stamp, code in scans(watch.sample.get('scan', 0)):
                watch.sample['scan'] = stamp
                watch.note(code)
        watch.save()
        if manual or due:
            watch.attempt(manual, lambda requested, reserve: restart_guard.restart(
                requested, reserve, connection))


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--manual']):
        raise SystemExit(2)
    main(bool(sys.argv[1:]))

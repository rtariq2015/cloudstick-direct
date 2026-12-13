"""Explicit selected-device checks and a strictly allowlisted support report.

No cloud credentials, file listings, logs or account identity is retained/exported.
The configured website address is private UI data and excluded from support exports.
Service readings and real functional observations are deliberately separate.
"""
import json
import os
import re
import stat
from datetime import UTC, datetime

import system_monitor

PROBE = system_monitor.PROBE.rsplit('print(json.dumps(result))', 1)[0] + r'''
import http.client
import re
import os
import stat

def installation_receipt(version):
    path = Path('/var/lib/cloudstick-public-status/installation.json')
    try:
        for parent in reversed(path.parents):
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                return 'unavailable'
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1
                    or info.st_mode & 0o022 or info.st_size > 2048):
                return 'unavailable'
            value = json.load(stream)
        if (type(value) is not dict or set(value) != {'schema','state','core_sha256','account_runtime_version','functional_tests'}
                or type(value['schema']) is not int or value['schema'] != 1 or value['state'] != 'LOCAL_COMMISSIONED'
                or value['core_sha256'] not in (
                    'cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791',
                    '9f3750f76ca40b69ffe83ca35d963eda1246f34da7c9ac063d1ee29df7c3d86b')
                or value['functional_tests'] != 'pending'):
            return 'unavailable'
        return 'recorded' if value['account_runtime_version'] == version and version else 'version-mismatch'
    except (OSError, ValueError, TypeError):
        return 'unavailable'

def first_boot_status(receipt):
    unit = command(['/usr/bin/systemctl', 'show', '--no-pager',
                    '--property=LoadState,ActiveState,Result', 'cloudstick-sd-finalize.service'])
    fields = dict(line.split('=', 1) for line in unit.splitlines() if '=' in line)
    loaded = fields.get('LoadState') == 'loaded'
    active = loaded and fields.get('ActiveState') == 'activating'
    if receipt == 'version-mismatch' or (loaded and (
            fields.get('ActiveState') == 'failed' or fields.get('Result') not in (None, 'success'))):
        return 'recovery-required'
    path = Path('/var/lib/cs-direct-firstboot-status/status.json')
    try:
        for parent in reversed(path.parents):
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                return 'unavailable'
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_gid != 0
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o644 or info.st_size > 512):
                return 'unavailable'
            value = json.loads(stream.read(513))
    except FileNotFoundError:
        return 'waiting' if active else 'locally-installed' if receipt == 'recorded' else 'unavailable'
    except (OSError, ValueError):
        return 'unavailable'
    phases = ('packages', 'commissioning', 'account-runtime', 'completed', 'recovery-required')
    if (type(value) is not dict or set(value) != {'schema', 'phase', 'boot'}
            or type(value['schema']) is not int or value['schema'] != 1
            or value['phase'] not in phases or not isinstance(value['boot'], str)
            or not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value['boot'])):
        return 'unavailable'
    phase = value['phase']
    if phase == 'completed':
        return 'locally-installed'
    if phase == 'recovery-required':
        return phase
    try:
        current_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        return 'unavailable'
    if current_boot != value['boot']:
        return 'recovery-required'
    if not loaded:
        return 'unavailable'
    return phase if active else 'recovery-required'

def local_status(port, path):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=2)
    try:
        connection.request('GET', path)
        with connection.getresponse() as response:
            if port != 8092 or response.status != 200:
                return response.status
            # The local server uses a query for health. A path like /health
            # serves USB content, so an arbitrary 200 must never count as a pass.
            size = response.getheader('Content-Length', '')
            if (response.getheader('Content-Type') != 'application/json'
                    or response.getheader('Transfer-Encoding') is not None
                    or not re.fullmatch(r'[1-9][0-9]{0,3}', size) or int(size) > 1024):
                return None
            body = response.read(int(size))
            if len(body) != int(size):
                return None
            data = json.loads(body)
            if not isinstance(data, dict) or not all(
                type(data.get(field)) is int and data[field] >= 0 for field in ('uptime', 'ram', 'total', 'swap')
            ):
                return None
            return response.status
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return None
    finally:
        connection.close()

mount = command(['/usr/bin/findmnt', '-n', '-o', 'FSTYPE,OPTIONS', '--mountpoint', '/mnt/cloudstick_ro']).split()
readonly_usb = None if not mount else mount[0] == 'vfat' and len(mount) == 2 and 'ro' in mount[1].split(',')
tailscale = 'unavailable'
public_origin = private_origin = ''
try:
    value = json.loads(command(['/usr/bin/tailscale', 'status', '--json', '--peers=false']))
    state = value.get('BackendState')
    tailscale = ('connected' if state == 'Running' and value.get('Self', {}).get('Online') is True
                 else 'logged-out' if state == 'NeedsLogin' else 'not-connected')
    hostname = value.get('Self', {}).get('DNSName', '').rstrip('.')
    if tailscale == 'connected' and len(hostname) <= 253 and re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.ts\.net', hostname):
        route = json.loads(command(['/usr/bin/tailscale', 'funnel', 'status', '--json']))
        endpoint = hostname + ':443'
        if (route.get('TCP') == {'443': {'HTTPS': True}}
                and route.get('Web') == {endpoint: {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:8091'}}}}
                and set(route) <= {'TCP', 'Web', 'AllowFunnel'}):
            if route.get('AllowFunnel') == {endpoint: True}:
                public_origin = 'https://' + hostname
            elif 'AllowFunnel' not in route or route['AllowFunnel'] in ({}, {endpoint: False}):
                private_origin = 'https://' + hostname
except (ValueError, TypeError, AttributeError):
    pass
version = command(['/usr/bin/dpkg-query', '-W', '-f=${Version}', 'cloudstick-installer'])
if not re.fullmatch(r'[0-9][A-Za-z0-9.+:~\-]{0,63}', version):
    version = ''
receipt_state = installation_receipt(version)
print(json.dumps({'system': result, 'website_http': local_status(8091, '/'),
                  'health_http': local_status(8092, '/?cs4=health'), 'readonly_usb': readonly_usb,
                  'tailscale': tailscale, 'installer_version': version, 'public_origin': public_origin,
                  'private_origin': private_origin, 'installation': receipt_state, 'first_boot': first_boot_status(receipt_state)}))
'''

FIELDS = {'system', 'website_http', 'health_http', 'readonly_usb', 'tailscale', 'installer_version', 'public_origin', 'installation'}
TAILSCALE = {'connected', 'logged-out', 'not-connected', 'unavailable'}
FIRST_BOOT = {
    'waiting': ('Pi starting setup', 'The setup service is starting. Run diagnostics again in a moment.'),
    'packages': ('Installing CloudStick software', 'Keep the Pi powered on. Run diagnostics again to check progress.'),
    'commissioning': ('Configuring storage and services', 'Keep the Pi powered on. Run diagnostics again to check progress.'),
    'account-runtime': ('Finishing local setup', 'The Pi is preparing account setup. Run diagnostics again in a moment.'),
    'locally-installed': ('Local installation completed', 'Review the current checks and continue to account setup. Website access, USB and backup still need functional verification.'),
    'recovery-required': ('Setup needs review', 'Keep the card as it is. Save a support report before attempting recovery.'),
    'unavailable': ('Setup status unavailable', 'Earlier setups may have no status record. Use the current device checks to see what is reachable.'),
}


def validate_report(data):
    if not isinstance(data, dict) or set(data) - {'first_boot', 'private_origin'} != FIELDS:
        raise ValueError('Invalid diagnostic response')
    system = system_monitor.validate_report(data['system'])
    for name in ('website_http', 'health_http'):
        code = data[name]
        if code is not None and (type(code) is not int or not 100 <= code <= 599):
            raise ValueError('Invalid HTTP measurement')
    if data['readonly_usb'] is not None and type(data['readonly_usb']) is not bool:
        raise ValueError('Invalid mount measurement')
    if not isinstance(data['tailscale'], str) or data['tailscale'] not in TAILSCALE:
        raise ValueError('Invalid Tailscale state')
    if not isinstance(data['installation'], str) or data['installation'] not in {'recorded','unavailable','version-mismatch'}:
        raise ValueError('Invalid installation receipt state')
    version = data['installer_version']
    if not isinstance(version, str) or (version and not re.fullmatch(r'[0-9][A-Za-z0-9.+:~\-]{0,63}', version)):
        raise ValueError('Invalid package version')
    private = data.get('private_origin', '')
    if not isinstance(private, str) or (private and (data['public_origin'] != '' or data['tailscale'] != 'connected')):
        raise ValueError('Invalid private website route')
    origin = private or data['public_origin']
    if (not isinstance(origin, str) or len(origin) > 261 or (origin and not re.fullmatch(
            r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.ts\.net', origin))):
        raise ValueError('Invalid configured website address')
    first_boot = data.get('first_boot', 'unavailable')
    if not isinstance(first_boot, str) or first_boot not in FIRST_BOOT:
        raise ValueError('Invalid first-boot status')
    if data['installation'] == 'version-mismatch' and first_boot == 'locally-installed':
        raise ValueError('Conflicting installation reports')
    return dict(data, system=system, first_boot=first_boot, status='DIAGNOSTICS_COMPLETE',
                changes_performed=False)


def inspect_remote(device, known_hosts, *, password_session=None):
    return system_monitor.inspect_fixed_probe(device, known_hosts, PROBE, validate_report,
                                             password_session=password_session)


def installation_stage(report):
    if not report:
        return {'title': 'Check your Pi after it starts', 'detail': 'Select the prepared Pi and run diagnostics.', 'canContinue': False}
    phase = report['first_boot']
    title, detail = FIRST_BOOT[phase]
    return {'title': title, 'detail': detail, 'canContinue': phase == 'locally-installed'}


def rows(report):
    if not report or report.get('status') != 'DIAGNOSTICS_COMPLETE':
        return []
    def check(title, value, good, guidance):
        return dict(title=title, state='unavailable' if value is None else 'healthy' if value == good else 'failed',
                    detail=guidance)
    result = [dict(title='One-time setup receipt', state='healthy' if report['installation']=='recorded' else 'failed' if report['installation']=='version-mismatch' else 'unavailable',
                   detail='Recorded root-protected setup completion, not a live integrity or functional test. Earlier installations may have no receipt.'),
              check('Website password protection', report['website_http'], 401,
                    'Checks the password challenge. A successful sign-in still needs your browser.'),
              check('Pi health report', report['health_http'], 200,
                    'Checks whether the Pi can report its memory use and how long it has been on.'),
              check('Protected USB source', report['readonly_usb'], True,
                    'Checks the read-only FAT mount. Writing and reading a USB file is a separate test.'),
              dict(title='Tailscale account connection',
                   state='healthy' if report['tailscale'] == 'connected' else 'unavailable' if report['tailscale'] == 'unavailable' else 'failed',
                   detail=('Tailscale sign-in is needed to use private remote access.' if report['tailscale'] == 'logged-out'
                           else 'Remote reachability and public access require separate checks.'),
                   action='tailscale-signin' if report['tailscale'] == 'logged-out' else '')]
    backup = report['system']['services']['cloudstick-filen-usb.service']
    result.append(dict(title='Automatic backup service', state='healthy' if backup == 'active' else 'unavailable' if backup == 'unknown' else 'failed',
                       detail='Service only. This does not prove account identity, destination or uploaded bytes.'))
    for title in ('Website sign-in and downloads', 'USB file round trip', 'Remote / public website access',
                  'Filen destination and downloaded backup integrity'):
        result.append(dict(title=title, state='not-tested', detail='Requires an explicit functional test; service status is not proof.'))
    return result


def support_document(report, received_at):
    # Revalidate the narrow wire schema; never serialize arbitrary backend fields.
    data = {key: report[key] for key in FIELDS}
    data['first_boot'] = report.get('first_boot', 'unavailable')
    data['system'] = {key: report['system'][key] for key in system_monitor.FIELDS}
    checked = validate_report(data)
    # The receipt is created by this Manager, not by remote text or the terminal.
    if not isinstance(received_at, str) or len(received_at) != 23:
        raise ValueError('Invalid report receipt')
    datetime.strptime(received_at, '%Y-%m-%d %H:%M:%S UTC')
    return {'schema_version': 1, 'application': 'CloudStick Direct',
            'received_at_utc': received_at, 'evidence': 'explicit read-only diagnostic snapshot',
            'limitations': 'No cloud transfer, USB round trip, browser login or remote-access acceptance.',
            'measurements': {key: checked[key] for key in (FIELDS - {'public_origin'}) | {'first_boot'}},
            'units': {'cpu_percent': 'percent', 'temperature_c': 'Celsius',
                      'memory_total': 'bytes', 'memory_available': 'bytes',
                      'storage_total': 'bytes', 'storage_available': 'bytes', 'uptime_seconds': 'seconds'},
            'checks': rows(checked)}


def report_preview(report, received_at):
    document = support_document(report, received_at)
    title, _ = FIRST_BOOT[document['measurements']['first_boot']]
    summary = ['Device checks received ' + document['received_at_utc'], title, document['limitations']]
    summary.extend(f"{row['title']} · {row['state']}" for row in document['checks'])
    return '\n'.join(summary), json.dumps(document, indent=2, sort_keys=True) + '\n'


def export_report(directory, report, received_at):
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Private report directory unavailable')
    _, text = report_preview(report, received_at)
    path = directory / ('cloudstick-support-' + datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ') + '.json')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
    return path

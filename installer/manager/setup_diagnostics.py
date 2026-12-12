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
                or value['core_sha256'] != 'cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791'
                or value['functional_tests'] != 'pending'):
            return 'unavailable'
        return 'recorded' if value['account_runtime_version'] == version and version else 'version-mismatch'
    except (OSError, ValueError, TypeError):
        return 'unavailable'

def local_status(port, path):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=2)
    try:
        connection.request('GET', path)
        return connection.getresponse().status
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()

mount = command(['/usr/bin/findmnt', '-n', '-o', 'FSTYPE,OPTIONS', '--mountpoint', '/mnt/cloudstick_ro']).split()
readonly_usb = None if not mount else mount[0] == 'vfat' and len(mount) == 2 and 'ro' in mount[1].split(',')
tailscale = 'unavailable'
public_origin = ''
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
                and route.get('AllowFunnel') == {endpoint: True}):
            public_origin = 'https://' + hostname
except (ValueError, TypeError, AttributeError):
    pass
version = command(['/usr/bin/dpkg-query', '-W', '-f=${Version}', 'cloudstick-installer'])
if not re.fullmatch(r'[0-9][A-Za-z0-9.+:~\-]{0,63}', version):
    version = ''
print(json.dumps({'system': result, 'website_http': local_status(8091, '/'),
                  'health_http': local_status(8092, '/health'), 'readonly_usb': readonly_usb,
                  'tailscale': tailscale, 'installer_version': version, 'public_origin': public_origin,
                  'installation': installation_receipt(version)}))
'''

FIELDS = {'system', 'website_http', 'health_http', 'readonly_usb', 'tailscale', 'installer_version', 'public_origin', 'installation'}
TAILSCALE = {'connected', 'logged-out', 'not-connected', 'unavailable'}


def validate_report(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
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
    origin = data['public_origin']
    if (not isinstance(origin, str) or len(origin) > 261 or (origin and not re.fullmatch(
            r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.ts\.net', origin))):
        raise ValueError('Invalid configured website address')
    return dict(data, system=system, status='DIAGNOSTICS_COMPLETE', changes_performed=False)


def inspect_remote(device, known_hosts, *, password_session=None):
    return system_monitor.inspect_fixed_probe(device, known_hosts, PROBE, validate_report,
                                             password_session=password_session)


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
              check('Local health endpoint', report['health_http'], 200,
                    'Checks the local response, without forwarding the maintenance port.'),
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
    data['system'] = {key: report['system'][key] for key in system_monitor.FIELDS}
    checked = validate_report(data)
    # The receipt is created by this Manager, not by remote text or the terminal.
    if not isinstance(received_at, str) or len(received_at) != 23:
        raise ValueError('Invalid report receipt')
    datetime.strptime(received_at, '%Y-%m-%d %H:%M:%S UTC')
    return {'schema_version': 1, 'application': 'CloudStick Direct',
            'received_at_utc': received_at, 'evidence': 'explicit read-only diagnostic snapshot',
            'limitations': 'No cloud transfer, USB round trip, browser login or remote-access acceptance.',
            'measurements': {key: checked[key] for key in FIELDS - {'public_origin'}},
            'units': {'cpu_percent': 'percent', 'temperature_c': 'Celsius',
                      'memory_total': 'bytes', 'memory_available': 'bytes',
                      'storage_total': 'bytes', 'storage_available': 'bytes', 'uptime_seconds': 'seconds'},
            'checks': rows(checked)}


def export_report(directory, report, received_at):
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Private report directory unavailable')
    document = support_document(report, received_at)
    path = directory / ('cloudstick-support-' + datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ') + '.json')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(document, stream, indent=2, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    return path

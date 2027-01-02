#!/usr/bin/python3 -ISB
"""On-demand CloudStick diagnostics. One local unprivileged stdio session."""
import json
import os
import sys
import time

VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
LIMIT = 16384
APP = '/usr/share/cloudstick-first-setup'


def resources():
    values = {}
    with open('/proc/meminfo', encoding='ascii') as stream:
        for line in stream:
            key, amount, *_ = line.split()
            if key in ('MemAvailable:', 'MemTotal:'):
                values[key] = int(amount)
    disk = os.statvfs('/')
    return {'available_ram_bytes': values.get('MemAvailable:', 0) * 1024 or None,
            'total_ram_bytes': values.get('MemTotal:', 0) * 1024 or None,
            'system_free_bytes': disk.f_frsize * disk.f_bavail}


def capture(args):
    """Bound fixed local helpers independently of the overall HTTPS deadline."""
    import select
    import subprocess

    end = time.monotonic() + 3
    data = bytearray()
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            while True:
                remaining = end - time.monotonic()
                if remaining <= 0 or not select.select([proc.stdout], [], [], remaining)[0]:
                    raise OSError('Observation timeout')
                part = os.read(proc.stdout.fileno(), 4096)
                if not part:
                    break
                data.extend(part)
                if len(data) > 32768:
                    raise OSError('Observation too large')
            code = proc.wait(timeout=max(0, end - time.monotonic()))
        finally:
            if proc.poll() is None:
                proc.kill()
    return subprocess.CompletedProcess(args, code, bytes(data).decode('utf-8', 'replace'))


def health():
    import subprocess

    import readings

    states = readings.service_status(capture)
    result = {label: states.get(unit, 'unknown') for label, unit in (
        ('website', 'cloudstick-direct-ui.service'), ('guardian', 'cloudstick-guardian.timer'),
        ('usb_monitor', 'cloudstick-usb-watch.service'), ('tailscale', 'tailscaled.service'),
        ('filen', 'cloudstick-filen-usb.service'))}
    result['backup_verification'] = 'not_checked'
    result['usb_readonly'] = readings.readonly_mount()
    result['wifi'] = result['connectivity'] = 'unknown'

    def nm(fields, *args):
        result = capture(['/usr/bin/nmcli', '--colors', 'no', '-t', '-f', fields, *args])
        result.check_returncode()
        return result.stdout.strip()

    try:
        lines = nm('TYPE,STATE', 'device', 'status').splitlines()
        if 'wifi:connected' in lines:
            result['wifi'] = 'connected'
        elif 'wifi:disconnected' in lines:
            result['wifi'] = 'disconnected'
        connectivity = nm('CONNECTIVITY', 'general')
        if connectivity in ('full', 'limited', 'portal', 'none'):
            result['connectivity'] = connectivity
    except (OSError, UnicodeError, subprocess.SubprocessError):
        pass
    return result


TOOLS = {
    'cloudstick_resources': (resources, 'Available and total RAM and free system space in bytes.'),
    'cloudstick_health': (health, ('Wi-Fi, cached connectivity, read-only USB mount and service states. '
                           'A running service does not verify a backup or login. Null means unknown.')),
}


def describe(extra=None):
    tools = [{'name': name, 'description': description,
             'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
             'annotations': {'readOnlyHint': True, 'destructiveHint': False,
                             'idempotentHint': True, 'openWorldHint': False}}
            for name, (_, description) in TOOLS.items()]
    if extra:
        import maintenance
        for name, description in maintenance.DESCRIPTIONS.items():
            change = name in maintenance.ACTIONS
            tools.append({'name': name, 'description': description,
                          'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
                          'annotations': {'readOnlyHint': not change, 'destructiveHint': change,
                                          'idempotentHint': not change, 'openWorldHint': change}})
    return tools


def direct_call(grant, name):
    import maintenance
    if name not in maintenance.DESCRIPTIONS:
        return INVALID
    try:
        if name in (maintenance.HISTORY, maintenance.SUMMARY):
            import event_history
            maintenance.require(grant)
            if name == maintenance.HISTORY:
                data = event_history.recent()
            else:
                import readings
                data = readings.for_link(event_history.summary(), capture)
            maintenance.require(grant)
        elif name == maintenance.BACKUP:
            values = health()
            data = {key: values[key] for key in ('filen', 'usb_monitor', 'usb_readonly',
                                                   'connectivity', 'backup_verification')}
            data['needs_attention'] = [k for k in ('filen', 'usb_monitor') if values[k] != 'active']
            if values['usb_readonly'] is not True:
                data['needs_attention'].append('check_safe_eject')
        else:
            data = maintenance.request(grant, name)
    except (ValueError, KeyError, OSError, TypeError):
        return {'result': {'isError': True, 'content': [{'type': 'text', 'text': 'Status unconfirmed. Check the Pi.'}]}}
    return {'result': {'content': [{'type': 'text', 'text': json.dumps(data)}],
                       'structuredContent': data, 'isError': False}}


def error(code, text):
    return {'error': {'code': code, 'message': text}}


INVALID = error(-32602, 'Invalid parameters')


class Session:
    def __init__(self, grant=None):
        self.grant = grant
        self.phase = 'new'
        self.cache = {}

    def call(self, params):
        name = params.get('name')
        if (not isinstance(name, str) or params.get('arguments', {}) != {}
                or params.keys() - {'name', 'arguments', '_meta'}):
            return INVALID
        if name not in TOOLS:
            return direct_call(self.grant, name) if self.grant else INVALID
        now = time.monotonic()
        cached = self.cache.get(name)
        if not cached or now - cached[0] >= 10:
            try:
                data = TOOLS[name][0]()
            except (OSError, ValueError, ImportError):
                return {'result': {'isError': True, 'content': [
                    {'type': 'text', 'text': 'Observation unavailable'}]}}
            cached = self.cache[name] = (time.monotonic(), data)
        payload = dict(cached[1], age_seconds=round(time.monotonic() - cached[0], 2))
        return {'result': {'content': [{'type': 'text', 'text': json.dumps(payload)}],
                           'structuredContent': payload, 'isError': False}}

    def request(self, method, params):
        if method == 'ping':
            return {'result': {}}
        if method == 'initialize' and self.phase == 'new':
            version = params.get('protocolVersion')
            client = params.get('clientInfo')
            if (not isinstance(version, str) or not isinstance(params.get('capabilities'), dict)
                    or not isinstance(client, dict)
                    or not all(isinstance(client.get(k), str) for k in ('name', 'version'))):
                return INVALID
            self.phase = 'starting'
            return {'result': {'protocolVersion': version if version in VERSIONS else VERSIONS[0],
                               'capabilities': {'tools': {'listChanged': False}},
                               'serverInfo': {'name': 'cloudstick', 'version': '0.7.0-preview.33'}}}
        if self.phase != 'ready':
            return error(-32002, 'Session not ready')
        if method == 'tools/list':
            return INVALID if params.get('cursor') is not None else {'result': {'tools': describe(self.grant)}}
        if method == 'tools/call':
            return self.call(params)
        return error(-32601, 'Method not supported')

    def handle(self, msg):
        invalid = {'jsonrpc': '2.0', 'id': None, **error(-32600, 'Invalid request')}
        if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0' or not isinstance(msg.get('method'), str):
            return invalid
        method, params = msg['method'], msg.get('params', {})
        if 'id' not in msg:
            if method == 'notifications/initialized' and self.phase == 'starting' and isinstance(params, dict):
                self.phase = 'ready'
            return None
        if type(msg['id']) not in (str, int):
            return invalid
        result = self.request(method, params) if isinstance(params, dict) else INVALID
        return {'jsonrpc': '2.0', 'id': msg['id'], **result}


def reject_constant(_):
    raise ValueError


def unique(items):
    result = dict(items)
    if len(items) != len(result):
        raise ValueError
    return result


def serve(stream, output):
    session = Session()
    while line := stream.readline(LIMIT + 1):
        if len(line) > LIMIT:
            return
        try:
            msg = json.loads(line.decode('utf-8'), object_pairs_hook=unique,
                             parse_constant=reject_constant)
        except (ValueError, RecursionError):
            response = {'jsonrpc': '2.0', 'id': None, **error(-32700, 'Parse error')}
        else:
            response = session.handle(msg)
        if response is not None:
            print(json.dumps(response, separators=(',', ':')), file=output, flush=True)


if __name__ == '__main__':
    if os.geteuid() == 0 or len(sys.argv) != 1 or not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit(2)
    os.environ.clear()
    os.environ.update(LC_ALL='C', PATH='/usr/bin:/bin')
    sys.path.insert(0, APP)
    try:
        serve(sys.stdin.buffer, sys.stdout)
    except BrokenPipeError:
        pass

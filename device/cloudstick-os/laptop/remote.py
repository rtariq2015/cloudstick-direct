"""Fixed laptop controls. Only the Pi can authorize and run a request."""
import json
import re
from contextlib import contextmanager
from dataclasses import dataclass

import cloudstick_link as link
import wifi_events

HEALTH = 'cloudstick_health'
STATUS = 'cloudstick_maintenance_status'
SUMMARY = 'cloudstick_diagnostic_summary'
TOOLS = {
    HEALTH: 'Services and network',
    'cloudstick_resources': 'Memory and free space',
    SUMMARY: 'Diagnostic summary',
    'cloudstick_recent_events': 'Recent events',
    'cloudstick_backup_diagnostics': 'Backup checks',
    STATUS: 'Request status',
}
ACTIONS = {
    'cloudstick_request_website_restart': (
        'Restart website', 'Interrupts open website sessions. Finish any work there first.'),
    'cloudstick_request_wifi_scan': (
        'Find saved Wi-Fi', 'If offline, the Pi may reconnect to a saved network.'),
    'cloudstick_request_update_check': (
        'Check for updates', 'Checks CloudStick Home only. Installs nothing.'),
}
COMMON = {
    'pending': 'Waiting for you. On the Pi, open AI access and choose Review within two minutes.',
    'running': 'Approved on the Pi. Waiting for the result.',
    'declined': 'Declined on the Pi.',
    'expired': 'The time to approve this request ran out.',
    'interrupted': 'Result unknown. Open AI access on the Pi and choose Review to continue.',
    'unconfirmed': 'Result unknown. Check your Pi before requesting anything else.',
}
RESULTS = {
    'cloudstick_request_website_restart': {
        'website_active': 'The website restarted and its service is running.',
        'restart_skipped': 'The website was already stopped. The Pi skipped the restart.'},
    'cloudstick_request_wifi_scan': {
        'scan_requested': 'Scan started. Check the connection on your Pi.',
        'scan_skipped': 'The Pi skipped the scan.',
        'scan_unavailable': 'The Pi could not start the scan.'},
    'cloudstick_request_update_check': {
        'publisher_unconfigured': 'The Pi needs a trusted update source first.',
        'update_available': 'An update is available.',
        'no_newer_update': 'No new Home offer. Check the installed version on the Pi.',
        'home_current': 'Home version unconfirmed.',
        'home_held': 'Check the last Home update on the Pi.',
        'update_already_queued': 'An update is already queued.',
        'check_unconfirmed': 'The Pi could not confirm the update status. Check again later.',
        # Earlier devices can report these shorter names.
        'available': 'An update is available.',
        'current': 'No new Home offer. Check the installed version on the Pi.'},
}
SERVICES = {'filen': 'Filen backup', 'usb_monitor': 'USB monitor', 'guardian': 'Guardian schedule',
            'website': 'Local website', 'tailscale': 'Tailscale service'}
STATES = {'active': 'Running', 'inactive': 'Stopped', 'failed': 'Failed', 'activating': 'Starting'}
LABELS = (*SERVICES.values(), 'Guardian last result', 'Wi-Fi', 'USB access')
VERSION = '2025-11-25'


def profile(path):
    data = link.read(path)
    if not isinstance(data, dict) or not isinstance(data.get('cert'), str):
        raise TypeError
    link.address(data['ip'])
    link.fingerprint(data['cert'])
    if not re.fullmatch('[0-9a-f]{64}', data['token']):
        raise ValueError
    return data


@contextmanager
def session(target, expected, *, overview=None):
    """Use the same pinned HTTPS transport as the stdio connector. Never replay a request."""
    sid = None
    number = 0

    def verify():
        if link.read(target) != expected:
            raise ValueError

    def send(method, params):
        nonlocal number, sid
        verify()
        msg = {'jsonrpc': '2.0', 'method': method, 'params': params}
        notification = method == 'notifications/initialized'
        if not notification:
            number += 1
            msg['id'] = number
        answer, new_sid = link.exchange(expected, json.dumps(msg).encode(), sid)
        if not new_sid or (sid and sid != new_sid):
            raise ValueError
        sid = new_sid
        verify()
        if notification:
            if answer is not None:
                raise ValueError
            return
        if (not isinstance(answer, dict) or answer.get('jsonrpc') != '2.0'
                or type(answer.get('id')) is not int or answer['id'] != number
                or 'error' in answer or not isinstance(answer.get('result'), dict)):
            raise ValueError
        result = answer['result']
        if method == 'tools/call':
            if result.get('isError') is not False or not isinstance(result.get('structuredContent'), dict):
                raise ValueError
            return result['structuredContent']
        return result

    try:
        params = {'protocolVersion': VERSION, 'capabilities': {},
                  'clientInfo': {'name': 'CloudStick Link', 'version': '42.15'}}
        if overview is not None:
            params['_meta'] = {'cloudstick/website': True}
        reply = send('initialize', params)
        if overview is not None and isinstance(reply.get('_meta'), dict):
            url = reply['_meta'].get('cloudstick/website')
            if website_url(url):
                overview['public_address'] = url
        if reply.get('protocolVersion') != VERSION:
            raise ValueError
        send('notifications/initialized', {})
        yield send
    finally:
        if sid:
            verify()
            link.exchange(expected, None, sid)
            verify()


def call(send, name):
    return send('tools/call', {'name': name, 'arguments': {}})


def capabilities(send):
    available = set()
    for tool in send('tools/list', {})['tools']:
        name = tool['name']
        if (name in TOOLS or name in ACTIONS) and tool['annotations']['readOnlyHint'] is (name in TOOLS):
            available.add(name)
    if HEALTH not in available:
        raise ValueError
    return frozenset(available)


# Display only known states from the paired Pi. A sample never proves that a
# particular file is in Filen. Older Pis may not send an activity field.
ACTIVITIES = ('Uploading', 'Checking cloud copy', 'Saving history', 'Last transfer verified',
              'Retry scheduled', 'Check backup storage', 'Monitoring USB', 'Source unavailable',
              'Check skipped files', 'Transfer pending', 'Waiting for stable files',
              'Waiting for safe eject', 'Check Filen conflict')


def sample(summary, key):
    changes = summary.get('last_observed_changes')
    if (summary.get('history_available') is not True
            or summary.get('collector_seen_within_20_minutes') is not True
            or not isinstance(changes, dict)):
        return None
    collector = changes.get('collector')
    if not isinstance(collector, dict) or collector.get('state') != 'Checked':
        return None
    entry = changes.get(key)
    return entry.get('state', 'Unknown') if isinstance(entry, dict) else 'Unknown'


def guardian(summary):
    if 'guardian_check' in summary:
        current = summary['guardian_check']
        allowed = ('Passed', 'Failed', 'Checking', 'No completed run', 'No recent report',
                   'Reporting failed', 'Run finished', 'Check website', 'Check sign-in',
                   'Check clock', 'Check Wi-Fi', 'Check Filen', 'Check Tailscale', 'Check public site')
        return current if type(current) is str and current in allowed else 'Unknown'
    last = sample(summary, 'guardian_run')
    if last == 'Passed':
        return 'Run finished'
    if last is None:
        return 'No recent report'
    return last if last in ('Failed', 'Checking', 'No completed run') else 'Unknown'


def readings(data, summary):
    rows = {title: STATES.get(data.get(key), 'Unknown') for key, title in SERVICES.items()}
    if rows['Guardian schedule'] == 'Running':
        rows['Guardian schedule'] = 'Scheduled'
    rows['Guardian last result'] = guardian(summary)
    activity = sample(summary, 'activity')
    if rows['Filen backup'] == 'Running' and activity in ACTIVITIES:
        rows['activity'] = activity
    rows['Wi-Fi'] = {'connected': 'Connected', 'disconnected': 'Disconnected'}.get(data.get('wifi'), 'Unknown')
    ro = data.get('usb_readonly')
    rows['USB access'] = 'Read-only' if ro is True else 'Check drive' if ro is False else 'Unknown'
    capability = summary.get('restart_pi')
    if capability in ('guarded-v1', 'held'):
        rows['restart_pi'] = capability
    history = summary.get('wifi_recovery')
    if wifi_events.valid(history) and len(history) <= 24:
        rows['recovery'] = history
    return rows


@dataclass(frozen=True)
class Request:
    action: str
    identifier: str
    status: str
    home_revision: int | None = None
    home_outcome: str | None = None

    @property
    def label(self):
        if self.status == 'review_required':
            return 'An earlier task needs attention. Open AI access on the Pi and choose Review.'
        if self.home_revision is not None:
            return link.home_message(vars(self))
        return ACTIONS[self.action][0] + '  ·  ' + (COMMON.get(self.status) or RESULTS[self.action][self.status])

    @property
    def open(self):
        return self.status in ('pending', 'running')

    def same_as(self, other):
        return bool(other and self.action == other.action and self.identifier == other.identifier)


def request_state(raw, action=None):
    if not action and raw == {'status': 'review_required'}:
        return Request('', '', 'review_required')
    if not action and raw == {'status': 'idle'}:
        return None
    if action and raw == {'status': 'busy'}:
        return None
    key = action or raw['action']
    state = raw['status']
    if (key not in ACTIONS or not re.fullmatch('[0-9a-f]{24}', raw['request_id'])
            or (action and (state != 'pending' or raw.get('action', action) != action))
            or (state not in COMMON and state not in RESULTS[key])):
        raise ValueError
    if state in ('home_current', 'home_held') or 'home_revision' in raw or 'home_outcome' in raw:
        if key != 'cloudstick_request_update_check':
            raise ValueError
        return Request(key, raw['request_id'], **link.home_check(raw))
    return Request(key, raw['request_id'], state)


def website_url(value):
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    return isinstance(value, str) and bool(re.fullmatch(rf'https://{label}\.{label}\.ts\.net', value))


def inspect(target, expected):
    overview = {}
    with session(target, expected, overview=overview) as send:
        tools = capabilities(send)
        health = call(send, HEALTH)
        summary = call(send, SUMMARY) if SUMMARY in tools else {}
        last = request_state(call(send, STATUS)) if STATUS in tools else None
    return {**readings(health, summary), **overview}, tools, last


def request(target, expected, action):
    if action not in ACTIONS:
        raise ValueError
    with session(target, expected) as send:
        if not {action, STATUS} <= capabilities(send):
            raise ValueError
        current = request_state(call(send, STATUS))
        if current and (current.open or current.status in ('interrupted', 'review_required')):
            return None
        return request_state(call(send, action), action)


def check_request(target, expected):
    with session(target, expected) as send:
        return request_state(call(send, STATUS))

"""One expiring request per paired Pi. Only the local desktop can decide it."""
import secrets
import subprocess
import time
from pathlib import Path

import link_state as state
from cloudstick_link import home_check, read, save

ACTIONS = {
    'cloudstick_request_website_restart': 'Restart the running CloudStick website? This interrupts web sessions. Finish any web work first.',
    'cloudstick_request_wifi_scan': 'Scan for saved Wi-Fi networks if disconnected? NetworkManager may automatically reconnect.',
    'cloudstick_request_update_check': 'Check for signed Home updates? This may contact the release host. Nothing will be installed.',
}
STATUS = 'cloudstick_maintenance_status'
BACKUP = 'cloudstick_backup_diagnostics'
HISTORY = 'cloudstick_recent_events'
SUMMARY = 'cloudstick_diagnostic_summary'
DESCRIPTIONS = {
    SUMMARY: 'Latest recorded states, recent problems, collector freshness and software update status.',
    HISTORY: 'Last 24 observed changes and update events. Gaps are possible. Not a current health check.',
    BACKUP: 'Inspect backup prerequisites without opening files or verifying uploads.',
    STATUS: 'Last maintenance request and outcome. Match the request ID before reporting success.',
    **{key: f'Request only. {text} Requires Review on the Pi within two minutes.' for key, text in ACTIONS.items()},
}
WEBSITE = 'cloudstick-direct-ui.service'
TTL = 120


def boot():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def _stored(grant):
    try:
        item = read(state.ROOT / 'maintenance.json')
    except FileNotFoundError:
        return None
    # A claim belongs to this Pi. Only unused permissions and finished
    # results belong to a particular grant. Never send old details to a new one.
    if item['action'] not in ACTIONS:
        raise ValueError
    if item['status'] == 'running':
        return item
    if not grant or item['generation'] != grant['generation']:
        return None
    # A restart invalidates unused approvals, never a claimed action whose
    # outcome was lost. Monotonic deadlines only belong to their own boot.
    if item['boot'] != boot():
        return None
    if item['status'] == 'pending' and state.expired(item['until']):
        item['status'] = 'expired'
    return item


def _review(item, grant):
    return dict(item, status='interrupted', review_boot=boot(),
                review_generation=grant['generation'] if grant else None,
                review_enabled=bool(grant and grant['enabled']))


def current(grant):
    """Report abandoned work without changing state from a status request."""
    item = _stored(grant)
    if not item or item['status'] != 'running':
        return item
    # The approval owner holds this lock from before claiming the request
    # until the result has been saved. Age alone never proves it stopped.
    try:
        with state.lock('maintenance.lock'):
            latest = _stored(grant)
            if latest and latest['status'] == 'running':
                return _review(latest, grant)
            return latest
    except BlockingIOError:
        return item


def acknowledge(grant, expected):
    """Local review only. Close one orphan as unknown, never retry its action."""
    with state.lock('maintenance.lock'), state.lock('state.lock'):
        # Local review can finish even with access paused or removed. It
        # grants no permission and is bound to this boot and access state.
        item = _stored(grant)
        if (state.grant() != grant or not item or item['status'] != 'running'
                or expected != _review(item, grant)
                or (grant and grant['enabled'] and not state.active())):
            raise ValueError
        if item['boot'] != boot():
            # Publish the local review on this boot. Never compare a prior
            # uptime with the new clock, even if it was months longer.
            item = dict(item, boot=boot(), prior_boot=True)
        save(state.ROOT / 'maintenance.json', dict(item, status='unconfirmed'))
        audit('unconfirmed')


def require(grant):
    if not grant or not grant['enabled'] or not grant['digest'] or state.grant() != grant:
        raise ValueError


def request(grant, action):
    if action == STATUS:
        # Atomic replacement publishes whole records. Readers never contend with
        # a pending write or hold up a local approval, Pause or Revoke.
        require(grant)
        item = current(grant)
        require(grant)
        if not item:
            return {'status': 'idle'}
        if item['generation'] != grant['generation']:
            return {'status': 'review_required'}
        reply = {key: item[key] for key in ('action', 'request_id', 'status')}
        if item['action'] == 'cloudstick_request_update_check' and 'home_revision' in item:
            reply.update(home_check(item))
        return reply
    with state.lock('state.lock'):
        require(grant)
        item = current(grant)
        if action not in ACTIONS:
            raise ValueError
        now = time.monotonic()
        if item and (item['status'] in ('pending', 'running', 'interrupted')
                     or (not item.get('prior_boot') and now < item['created'] + 30)):
            return {'status': 'busy'}
        item = {'action': action, 'generation': grant['generation'], 'boot': boot(),
                    'request_id': secrets.token_hex(12), 'created': now, 'until': now + TTL, 'status': 'pending'}
        save(state.ROOT / 'maintenance.json', item)
        audit('pending')
        return {'status': 'pending', 'request_id': item['request_id']}


def audit(status, report=None):
    if Path(__file__).with_name('image-edition').is_file():
        import event_history
        if status not in event_history.ALLOWED['maintenance']:
            status = 'unconfirmed'
        values = {'maintenance': status}
        if status == 'check_unconfirmed':
            values.update(home_revision='unconfirmed', home_outcome='unconfirmed')
        if report:
            values.update(home_revision=str(report['home_revision']), home_outcome=report['home_outcome'])
        event_history.record(values)


def perform(action):
    if action == 'cloudstick_request_wifi_scan':
        import recovery_tools
        result = recovery_tools.retry_scan()
        if result == recovery_tools.SCAN_OK:
            return 'scan_requested'
        return 'scan_unavailable' if result == recovery_tools.SCAN_ERROR else 'scan_skipped'
    if action == 'cloudstick_request_update_check':
        import home_updates as updates
        if not updates.TRUST.is_file():
            return 'publisher_unconfigured'
        return updates.check_offer()
    if action == 'cloudstick_request_website_restart':
        import readings
        if readings.service_status().get(WEBSITE) != 'active':
            return 'restart_skipped'
        subprocess.run(['/usr/bin/systemctl', 'try-restart', WEBSITE], timeout=25, check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 'website_active' if readings.service_status().get(WEBSITE) == 'active' else 'unconfirmed'
    raise ValueError


def decide(grant, expected, allow):
    """Claim the exact displayed request once. Never replay uncertain work."""
    path = state.ROOT / 'maintenance.json'
    with state.lock('maintenance.lock'):
        with state.lock('state.lock'):
            require(grant)
            item = _stored(grant)
            if not item or item != expected or item['status'] != 'pending' or not state.active():
                raise ValueError
            item['status'] = 'running' if allow else 'declined'
            save(path, item)
            audit(item["status"])
        if not allow:
            return
        require(grant)
        try:
            result = perform(item['action'])
        except (OSError, ValueError, subprocess.SubprocessError):
            result = 'unconfirmed'
        with state.lock('state.lock'):
            require(grant)
            if _stored(grant) != item:
                raise ValueError
            if isinstance(result, dict):
                report = home_check(result)
                save(path, dict(item, **report))
                audit(report['status'], report)
            else:
                save(path, dict(item, status=result))
                audit(result)

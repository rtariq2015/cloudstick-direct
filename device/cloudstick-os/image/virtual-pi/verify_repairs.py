"""Offline tests of the installed website adapter. Never open a socket or start a service."""
import hashlib
import json
import secrets
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ADAPTER = Path('/opt/cloudstick-maintenance/server.py')
SERVICE = Path('/etc/systemd/system/cloudstick-maintenance.service')


def require(value):
    if not value:
        raise ValueError('Unexpected repair recovery result')


def adapter(root, clock, runner):
    code, boundary, _ = ADAPTER.read_text().partition('listener = socket.socket(fileno=3)')
    require(boundary and root.is_dir())
    unit = SERVICE.read_text().splitlines()
    require('StateDirectory=cloudstick-repair-jobs' in unit and 'StateDirectoryMode=0700' in unit)
    original = Path.read_text
    password = secrets.token_hex(16)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 250000).hex()

    def read(path, *args, **kwargs):
        if path == Path('/opt/cloudstick-maintenance/auth.json'):
            return json.dumps({'salt': salt.hex(), 'hash': digest})
        return original(path, *args, **kwargs)

    scope = {}
    with patch.object(Path, 'read_text', read):
        exec(compile(code, str(ADAPTER), 'exec'), scope)  # noqa: S102  # nosec B102 - verified offline guest fixture only
    runtime = root / ('session-' + scope['BOOT'])
    runtime.mkdir(mode=0o700, exist_ok=True)
    scope.update(JOBS=root, STATE=runtime, time=SimpleNamespace(monotonic=lambda: clock, sleep=lambda _: None),
                 subprocess=SimpleNamespace(run=runner, TimeoutExpired=subprocess.TimeoutExpired))
    app = SimpleNamespace(**scope)
    require(app.request({'action': 'restart', 'service': 'website'})[0] == 401)
    result, response, _ = app.request({'action': 'unlock', 'password': password})
    require(result == 200 and response['session'])
    return app, response


def verify(root, stage):
    runner = Mock(side_effect=SystemExit)
    if stage == 'before':
        root.mkdir(mode=0o700)
    app, access = adapter(root, 120, runner)
    request = {'action': 'restart', 'service': 'website', 'session': access['session']}
    if stage == 'before':
        require(access['recovery'] is None)
        code, _, job = app.request(request)
        require(code == 202 and job['state'] == 'pending')
        try:
            app.run_repair(job)
        except SystemExit:
            pass
        runner.assert_called_once()
        (root / 'first-id').write_text(job['id'])
        app, access = adapter(root, 151, runner)
        request['session'] = access['session']
    original = (root / 'first-id').read_text()
    require(access['recovery']['job'] == original)
    query = {'action': 'check_repair', 'session': access['session']}
    require(app.request({'action': 'check_repair'})[0] == 401)
    before = (root / 'job.json').read_bytes()
    for _ in range(2):
        code, snapshot, queued = app.request(query)
        require(code == 200 and queued is None and not snapshot['busy'])
        require(snapshot['recovery'] == access['recovery'] and 'outcome' not in snapshot)
    require(before == (root / 'job.json').read_bytes())
    print('WEB_RECHECK_HELD_' + stage.upper())
    require(app.request(request)[0] == 409)
    require(app.request({'action': 'review', 'job': 'wrong', 'session': access['session']})[0] == 409)
    require(app.load_job()['id'] == original and app.load_job()['state'] == 'pending')
    if stage == 'before':
        runner.assert_called_once()
        print('WEB_JOB_PRESERVED_PROCESS_RESTART')
    else:
        require(app.load_job()['boot'] != app.BOOT)
        require(app.request({'action': 'review', 'job': original})[0] == 401)
        review = {'action': 'review', 'job': original, 'session': access['session']}
        require(app.request(review)[0] == 200 and app.load_job()['state'] == 'reviewed')
        require(app.request(review)[0] == 409)
        require(app.request(query) == (200, {'busy': False, 'recovery': None}, None))
        require(app.request(dict(query, job=original))[1]['outcome'] == 'reviewed')
        print('WEB_RECHECK_RELEASED_ONCE')
        require(app.request(request)[0] == 202 and app.load_job()['id'] != original)
        runner.assert_not_called()
        print('WEB_JOB_PRESERVED_REBOOT_EXACT_REVIEW')

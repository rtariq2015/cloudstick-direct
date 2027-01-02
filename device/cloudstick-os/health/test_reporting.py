"""Offline tests. No service, hardware, credentials or network access."""
import json
import runpy
import sys
import tempfile
import textwrap
import time
import unittest
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
builder = runpy.run_path(str(HERE / 'build.py'))
sys.path.insert(0, str(HERE.parent))
import readings as r


def fixture(source, entry):
    """Load only the generated local Python fixture without starting its main program."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'fixture.py'
        path.write_text(source)
        return runpy.run_path(str(path))[entry].__globals__


def rows():
    row = {'LoadState': 'loaded', 'ActiveState': 'inactive', 'Result': 'success',
           'ExecMainStartTimestampMonotonic': '1000000',
           'ExecMainExitTimestampMonotonic': '2000000', 'ExecMainStatus': '0'}
    return {r.GUARDIAN: row, r.OBSERVER: row.copy(),
            r.RUNS[2]: {'LoadState': 'loaded', 'ActiveState': 'active'}}


def good():
    return {'checked_monotonic': 1.5, 'checks': dict.fromkeys(r.CHECKS, 'ok'),
            'skipped': False, 'ok': True, 'http_code': '401'}


class Findings(unittest.TestCase):
    def verdict(self, records, entry, now=3):
        with patch.object(r, 'probe_data', return_value=entry), patch.object(
                time, 'monotonic_ns', return_value=now * 10**9):
            return r.guardian_result(records)

    def test_normal_exit_is_insufficient(self):
        self.assertEqual(self.verdict(rows(), good()), 'Passed')
        self.assertEqual(self.verdict(rows(), {}), 'Run finished')
        for key in r.CHECKS:
            entry = good()
            entry['checks'][key] = 'warn'
            self.assertEqual(self.verdict(rows(), entry), r.WARNINGS[key])
            entry['checks'][key] = 'unexpected'
            self.assertEqual(self.verdict(rows(), entry), 'Unknown')
            del entry['checks'][key]
            self.assertEqual(self.verdict(rows(), entry), 'Unknown')

    def test_optional_site(self):
        entry = good()
        entry['checks']['public'] = 'off'
        self.assertEqual(self.verdict(rows(), entry), 'Unknown')
        entry.update(skipped=True, ok=False, http_code=None)
        self.assertEqual(self.verdict(rows(), entry), 'Passed')

    def test_observer_and_history(self):
        for key, status, expected in [(r.OBSERVER, 'failed', 'Reporting failed'),
                                      (r.RUNS[2], 'inactive', 'No recent report'),
                                      (r.GUARDIAN, 'activating', 'Checking'),
                                      (r.GUARDIAN, 'failed', 'Failed')]:
            snap = rows()
            snap[key]['ActiveState'] = status
            self.assertEqual(self.verdict(snap, good()), expected)
        saved = {'history_available': True, 'last_observed_changes':
                 {'collector': {'state': 'Checked'}, 'guardian_run': {'state': 'Passed'}}}
        with patch.object(r, 'unit_fields', return_value={}):
            live = r.for_link(saved, None)
        self.assertEqual(live['guardian_check'], 'No recent report')
        self.assertNotIn('guardian_run', live['last_observed_changes'])

    def test_current_run_only(self):
        for value in (.9, 2.1, True, None, 'not a time', float('nan')):
            self.assertNotEqual(self.verdict(rows(), dict(good(), checked_monotonic=value)), 'Passed')
        self.assertEqual(self.verdict(rows(), good(), 303), 'No recent report')
        for key in (r.OBSERVER, r.GUARDIAN):
            for field in ('ExecMainExitTimestampMonotonic', 'Result', 'ExecMainStatus'):
                snap = rows()
                del snap[key][field]
                self.assertNotEqual(self.verdict(snap, good()), 'Passed')

    def test_private_atomic_report_only(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'report'
            boot = Path(d) / 'boot'
            boot.write_text('new')
            path.write_text(json.dumps(dict(good(), boot_id='new')))
            path.chmod(0o600)
            with patch.object(r, 'BOOT', boot), patch.object(r, 'PROBE', path):
                self.assertEqual(r.probe_data()['checks'], good()['checks'])
                boot.write_text('another')
                self.assertIsNone(r.probe_data())
                boot.write_text('new')
                path.chmod(0o644)
                self.assertIsNone(r.probe_data())
                path.chmod(0o600)
                path.write_bytes(b'x' * 4097)
                self.assertIsNone(r.probe_data())

    def test_malformed_batch(self):
        for text in ('Id=a\n\nId=a', 'Id=a\nId=b', 'Id=b', 'Id=a\nbroken', 'Id='+'a'*32768):
            self.assertEqual(r.unit_fields(('a',), lambda args, data=text: SimpleNamespace(
                returncode=0, stdout=data)), {})
        self.assertEqual(r.unit_state({}), 'unknown')

    def test_ssh_alias_and_unrelated_unknown(self):
        response = 'Id=sshd.service\nLoadState=loaded\nActiveState=active\n\nId=other.service'
        data = r.unit_fields(('ssh.service', 'missing.service'), lambda args:
                             SimpleNamespace(returncode=0, stdout=response))
        self.assertEqual(r.unit_state(data['ssh.service']), 'active')
        self.assertNotIn('missing.service', data)

    def test_legacy_warning_and_stale_success(self):
        with patch.object(r, "unit_fields", return_value={}):
            self.assertEqual(r.for_link({}, None)["guardian_check"], "No recent report")
        summary = {'history_available': True, 'last_observed_changes': {
            'collector': {'state': 'Checked'}, 'guardian_run': {'state': 'Failed'}}}
        with patch.object(r, 'unit_fields', return_value=rows()), patch.object(
                r, 'guardian_result', return_value='Check Filen'):
            live = r.for_link(summary, None)
            self.assertEqual(live['guardian_check'], 'Check Filen')
            self.assertEqual(live['last_observed_changes']['guardian_run']['state'], 'Failed')
            summary['last_observed_changes']['guardian_run']['state'] = 'Passed'
            self.assertNotIn('guardian_run', r.for_link(summary, None)['last_observed_changes'])
            self.assertNotIn('guardian_check', summary)

    def test_funnel_configuration_must_be_confirmed(self):
        source = builder['guardian']()
        origin = 'https://fixture.invalid'
        self.assertEqual(source.count('https://cloudstick.invalid'), 1)
        for configured, rc, reply, expected in [
            (False, 0, '{}', 'off'), (False, 0, 'null', 'off'), (False, 0, '', 'unknown'),
            (False, 1, '{}', 'unknown'), (False, 0, '{"TCP": {}}', 'unknown'),
            (True, 0, 'other Funnel on', 'unknown'), (True, 0, origin + ' Funnel on', 'ok')]:
            if configured:
                source = source.replace('https://cloudstick.invalid', origin)
            ns = fixture(source, 'main')

            def fake(*args, configured=configured, rc=rc, reply=reply, **kwargs):
                if args[1] == 'funnel':
                    self.assertEqual('--json' in args, not configured)
                    return rc, reply
                return {'/usr/bin/systemctl': (0, 'LoadState=loaded\nActiveState=active\nSubState=running'),
                        '/usr/bin/python3': (0, 'KEEP_CURRENT_CONNECTION: internet working'),
                        'curl': (0, '401' if '8091' in args[-1] else '200'),
                        'timedatectl': (0, 'yes'), 'systemctl': (0, 'active'),
                        'tailscale': (0, '{"BackendState":"Running","Self":{"Online":true}}')}[args[0]]
            ns.update(run=fake, report=lambda _: None)
            ns['main']()
            self.assertEqual(ns['checks']['public'], expected)
            self.assertEqual(r.guardian_result({}), 'No recent report')

    def test_generated_guardian(self):
        ns = fixture(builder['guardian'](), 'main')
        ns['check_local'](lambda *a, **kw: (7, '000'), lambda m: None, 'test')
        ns['check_auth'](lambda *a, **kw: (0, '200'), lambda m: None)
        self.assertEqual(ns['checks']['website'], 'warn')
        self.assertEqual(ns['checks']['protection'], 'warn')
        self.assertEqual(set(ns['checks']), set(r.CHECKS))


class Site:
    server = SimpleNamespace(server_port=8091)
    services = ('cloudstick-gadget.service', 'cloudstick-direct-ui.service',
                'cloudstick-direct-refresh.timer', 'tailscaled.service', 'NetworkManager.service',
                'ssh.service', 'cloudstick-guardian.timer', 'cloudstick-clock.timer')

    def __init__(self, states):
        self.calls = []
        self.states = dict(zip(self.services, states, strict=True))

    def _check(self):
        pass

    def _text(self, path):
        return json.dumps({'checked_at': time.time(), 'status': 'ntp-synchronized'})

    def _command(self, args, *limits):
        self.calls.append(args)
        code = 0
        if args[0] == '/usr/bin/systemctl':
            blocks = []
            for unit in reversed(args[3:]):
                state = self.states.get(unit, 'inactive')
                blocks.append(f'Id={unit}\nLoadState=loaded\nActiveState={state}')
            out = '\n\n'.join(blocks)
        elif args[1] == 'is-active':
            out = self.states[args[-1]]
            code = 3 if out == 'failed' else 0
        else:
            out = {'systemctl': 'GUARDIAN_RECOVERY=1', 'nmcli': 'fixture', 'journalctl': str(time.time()),
                   'curl': '204' if 'generate_204' in args[-1] else '200',
                   'tailscale': '', 'timedatectl': 'yes'}[args[0]]
        return SimpleNamespace(returncode=code, stdout=out)


def diagnostic(source):
    first = source.index('                    import subprocess', source.index('if not parts and action == "diagnostics"'))
    end = source.index('                    data = json.dumps(results)', first)
    code = 'def test(self):\n' + textwrap.indent(textwrap.dedent(source[first:end]), '    ')
    header = source[:source.index('class DeadlineExpired(')]
    code += '    return {item["name"]: item for item in results}\n'
    return fixture(header + code, 'test')['test']


class Diagnostics(unittest.TestCase):
    def test_existing_rows_and_command_budget(self):
        before = diagnostic(runpy.run_path(str(builder['ROOT'] / 'device/website/build.py'))['build']())
        after = diagnostic(builder['website']())
        for states in product(('active', 'failed'), repeat=8):
            left, right = Site(states), Site(states)
            with patch('time.time', return_value=100000):
                old, new = before(left), after(right)
            self.assertEqual((len(old), len(new)), (17, 17))
            self.assertEqual((len(left.calls), len(right.calls)), (16, 8))
            self.assertEqual(sum(a[0] == '/usr/bin/systemctl' for a in right.calls), 1)
            self.assertFalse(new.pop('Guardian result')['ok'])
            old.pop('Tailscale')
            self.assertEqual(old, new)


if __name__ == '__main__':
    unittest.main()

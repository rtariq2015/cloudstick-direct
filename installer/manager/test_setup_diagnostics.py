import ast
import http.client
import io
import json
import os
import re
import runpy
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

import setup_diagnostics as diagnostics
import test_system_monitor


def fixture():
    return dict(system=test_system_monitor.fixture(), website_http=401, health_http=200,
                readonly_usb=True, tailscale='connected', installer_version='0.6.0+candidate6', public_origin='', installation='recorded')


class DiagnosticTests(unittest.TestCase):
    def test_shared_reading_and_legacy_privacy(self):
        self.assertEqual(diagnostics.shared_summary(diagnostics.validate_report(fixture())), '')
        obs = {'at': '2026-12-23T01:02:03Z', 'same_boot': True, 'monitor_active': True, 'port': 'suspended-ejected'}
        result = diagnostics.validate_report(dict(fixture(), observation=obs))
        self.assertNotIn('observation', result)
        self.assertIn('suspended ejected', diagnostics.shared_summary(result))
        self.assertIn('01:02:03 UTC', diagnostics.shared_summary(result))
        self.assertIsNone(result['shared_status']['fields']['filen_verified']['value'])
        self.assertNotIn('suspended-ejected', json.dumps(
            diagnostics.support_document(result, '2026-12-23 01:02:04 UTC')))

    def test_malformed_or_mixed_boot_observation_rejected(self):
        obs = {'at': '2026-12-23T01:02:03Z', 'same_boot': True, 'monitor_active': True, 'port': 'configured'}
        for change in ({'same_boot': False}, {'same_boot': 1}, {'monitor_active': False},
                       {'port': 'unexpected'}, {'port': []}, {'at': 'yesterday'}, {'extra': 'raw'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                diagnostics.validate_report(dict(fixture(), observation={**obs, **change}))

    @staticmethod
    def probe_function(function, namespace):
        # Compile a single source-controlled function from the fixed probe.
        code = compile(ast.Module(body=[function], type_ignores=[]), '<fixed-probe>', 'exec')
        exec(code, namespace)
        return namespace[function.name]

    def receipt_probe(self, path, *, owner=0, links=1):
        tree=ast.parse(diagnostics.PROBE)
        function=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='installation_receipt')
        class ReceiptPath:
            parents=[SimpleNamespace(lstat=lambda:SimpleNamespace(st_mode=stat.S_IFDIR|0o755,st_uid=owner))]
            def __fspath__(self):return str(path)
        def fstat(fd):
            value=os.fstat(fd)
            return SimpleNamespace(st_mode=value.st_mode,st_uid=owner,st_nlink=links,st_size=value.st_size)
        proxy=SimpleNamespace(O_RDONLY=os.O_RDONLY,O_NOFOLLOW=os.O_NOFOLLOW,O_NONBLOCK=os.O_NONBLOCK,
                              open=os.open,fdopen=os.fdopen,fstat=fstat)
        namespace={'Path':lambda name:ReceiptPath(),'os':proxy,'stat':stat,'json':json}
        for node in tree.body:
            if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id in ('BRIDGE_CORE', 'BRIDGE_RUNTIME', 'FRESH_CORE', 'FRESH_RUNTIME', 'LEGACY_RUNTIME', 'PREVIOUS_CORE', 'PREVIOUS_RUNTIME')):
                namespace[node.targets[0].id] = ast.literal_eval(node.value)
            if isinstance(node, ast.FunctionDef) and node.name == 'matching_card':
                self.probe_function(node, namespace)
        return self.probe_function(function, namespace)

    def test_firstboot_progress_requires_protected_status_and_distinguishes_old_boot(self):
        module = ast.parse(diagnostics.PROBE)
        function = next(node for node in module.body if isinstance(node, ast.FunctionDef)
                        and node.name == 'first_boot_status')
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'status.json'
            boot = '12345678-1234-abcd-1234-123456789abc'
            state = 'activating'
            uid = 0

            class StatusPath:
                def with_name(self, name):
                    if name in ('ssh-pending', 'guardian-pending'):
                        raise FileNotFoundError
                    assert name == 'setup-complete'
                    return SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=stat.S_IFDIR|0o700, st_uid=0))

                parents = [SimpleNamespace(lstat=lambda: SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_uid=0))]

                def __fspath__(self):
                    return str(path)

            def fstat(fd):
                info = os.fstat(fd)
                return SimpleNamespace(st_mode=info.st_mode, st_uid=uid, st_gid=0, st_size=info.st_size,
                                       st_nlink=info.st_nlink)

            def command(args):
                self.assertEqual(args[-1], 'cloudstick-sd-finalize.service')
                return f'LoadState=loaded\nActiveState={state}\nResult=success'

            namespace = {'Path': lambda name: SimpleNamespace(read_text=lambda: boot)
                         if name == '/proc/sys/kernel/random/boot_id' else StatusPath(),
                         'os': SimpleNamespace(O_RDONLY=os.O_RDONLY, O_NOFOLLOW=os.O_NOFOLLOW,
                                               O_NONBLOCK=os.O_NONBLOCK, open=os.open, fdopen=os.fdopen, fstat=fstat),
                         'stat': stat, 're': re, 'json': json, 'command': command}
            probe = self.probe_function(function, namespace)

            def read_status(receipt):
                return probe(receipt, command)

            def write(phase, identity=boot):
                path.write_text(json.dumps(dict(schema=1, phase=phase, boot=identity)))
                path.chmod(0o644)

            self.assertEqual(read_status('unavailable'), 'waiting')
            write('packages')
            self.assertEqual(read_status('unavailable'), 'packages')
            write('commissioning', '10005678-1234-abcd-1234-123456789abc')
            self.assertEqual(read_status('unavailable'), 'recovery-required')
            write('account-runtime')
            state = 'inactive'
            self.assertEqual(read_status('unavailable'), 'recovery-required')
            write('completed')
            self.assertEqual(read_status('recorded'), 'locally-installed')
            self.assertEqual(read_status('version-mismatch'), 'recovery-required')
            uid = 1000
            self.assertEqual(read_status('recorded'), 'unavailable')
            uid = 0
            write('raw-sensitive-diagnostic')
            self.assertEqual(read_status('recorded'), 'unavailable')
            path.unlink()
            self.assertEqual(read_status('recorded'), 'recovery-required')
            self.assertEqual(read_status('unavailable'), 'unavailable')
            state = 'failed'
            self.assertEqual(read_status('recorded'), 'recovery-required')

    def http_probe(self, field, reply):
        # Execute the actual fixed function and its literal wire arguments.
        tree = ast.parse(diagnostics.PROBE)
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'local_status')
        call, = [v for node in ast.walk(tree) if isinstance(node, ast.Dict)
                 for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant) and k.value == field]
        self.assertEqual(call.func.id, 'local_status')
        args = [ast.literal_eval(arg) for arg in call.args]
        namespace = {'http': http, 're': re, 'json': json}
        local_status = self.probe_function(function, namespace)
        with patch.object(http.client, 'HTTPConnection') as connect:
            client = connect.return_value
            client.getresponse.side_effect = lambda: reply(*client.request.call_args.args)
            result = local_status(*args)
            connect.assert_called_once_with('127.0.0.1', 8092 if field == 'health_http' else 8091,
                                            timeout=4 if field == 'health_http' else 2)
            client.request.assert_called_once()
            client.close.assert_called_once()
        return result

    @staticmethod
    def response(status, body=b'', mime='application/json', size=None, extra=b''):
        length = len(body) if size is None else size
        headers = (f'HTTP/1.0 {status} Test\r\nContent-Type: {mime}\r\n'
                   f'Content-Length: {length}\r\n').encode()
        stream = io.BytesIO(headers + extra + b'\r\n' + body)
        response = http.client.HTTPResponse(SimpleNamespace(makefile=lambda _: stream))
        response.begin()
        return response

    def test_health_uses_packaged_server_report_even_with_a_file_named_health(self):
        # LocalControlHandler inherits this GET implementation. Use only a
        # disposable mount and synthetic memory, radio and uptime readings.
        source = Path(__file__).resolve().parents[1] / 'payload/home/pi/cloudstick-direct-v2/server.py'
        with patch.dict(os.environ, CLOUDSTICK_SHARED_FOLDER='fixture'):
            handler = runpy.run_path(str(source))['Handler']
        with tempfile.TemporaryDirectory() as folder:
            share = Path(folder) / 'fixture'
            share.mkdir()
            fs = SimpleNamespace(**vars(os))
            fs.stat = lambda path: SimpleNamespace(st_dev=-1) if path == '/mnt' else os.stat(path)
            handler.do_GET.__globals__.update(MOUNT=folder, os=fs)
            readings = {'/proc/meminfo': 'MemAvailable: 1024\nMemTotal: 2048\nSwapFree: 0\nSwapTotal: 0',
                        '/sys/class/thermal/thermal_zone0/temp': '41000', '/proc/net/wireless': '',
                        '/proc/uptime': '123 45'}

            def serve(method, path):
                self.assertEqual(method, 'GET')
                request = handler.__new__(handler)
                request.path = path
                request.wfile = io.BytesIO()
                request._text = lambda name, *args: readings[name]
                headers = {}
                request.send_response = lambda status: headers.update(status=status)
                request.send_error = lambda status, *args: headers.update(status=status)
                request.send_header = headers.__setitem__
                request.end_headers = lambda: None
                request.do_GET()
                return self.response(headers['status'], request.wfile.getvalue(),
                                     headers.get('Content-Type', ''), headers.get('Content-Length'))

            with serve('GET', '/health') as old:
                self.assertEqual(old.status, 503)
            self.assertEqual(self.http_probe('health_http', serve), 200)
            (share / 'health').write_bytes(b'synthetic file')
            with serve('GET', '/health') as old:
                self.assertEqual(old.read(), b'synthetic file')
            self.assertEqual(self.http_probe('health_http', serve), 200)
            (share / 'health').unlink()
            share.rmdir()
            self.assertEqual(self.http_probe('health_http', serve), 503)

    def test_health_rejects_unrelated_incomplete_and_oversize_replies(self):
        for body, options in [(b'{}', {}), (b'broken', {}), (b'[]', {}), (b'{}', {'size': 20}),
                              (b'x' * 1025, {}), (b'{}', {'mime': 'text/html'}),
                              (b'{}', {'extra': b'Transfer-Encoding: chunked\r\n'}),
                              (b'{"ram":true,"swap":0,"total":2,"uptime":3}', {})]:
            with self.subTest(options=options):
                response = self.response(200, body, **options)
                self.assertIsNone(self.http_probe('health_http', lambda *_, reply=response: reply))
                self.assertTrue(response.isclosed())
        for code in (301, 401, 503):
            self.assertEqual(self.http_probe('health_http', lambda *_, status=code: self.response(status)), code)

    def test_health_timeout_and_website_challenge_remain_separate(self):
        def timeout(*args):
            raise TimeoutError

        def website(method, path):
            self.assertEqual((method, path), ('GET', '/'))
            return self.response(401)

        self.assertIsNone(self.http_probe('health_http', timeout))
        self.assertEqual(self.http_probe('website_http', website), 401)

    def test_registered_password_route_dispatches_only_the_fixed_diagnostic_probe(self):
        from connection_routes import ConnectionRoutes
        from device_registry import Registry, fingerprint
        from ssh_auth import PASSWORD
        from ssh_connection import Device
        from test_device_registry import synthetic_key

        with tempfile.TemporaryDirectory() as temporary:
            registry = Registry(Path(temporary) / 'registry')
            key = synthetic_key()
            registry.enroll("Test", Device("fixture.invalid"), key, fingerprint(key))
            session = object()
            with patch.object(diagnostics.system_monitor, 'inspect_fixed_probe',
                              return_value=diagnostics.validate_report(fixture())) as fixed:
                result = ConnectionRoutes(registry).inspect(
                    "Test", diagnostics.inspect_remote, mode="local",
                    authentication=PASSWORD, password_session=session)
            self.assertEqual(result['status'], 'DIAGNOSTICS_COMPLETE')
            self.assertEqual(result['connection_route'], 'local')
            self.assertIs(fixed.call_args.args[2], diagnostics.PROBE)
            self.assertIs(fixed.call_args.kwargs['password_session'], session)

    def test_review_action_is_only_available_for_confirmed_tailscale_signout(self):
        for state in ('connected', 'logged-out', 'not-connected', 'unavailable'):
            with self.subTest(state=state):
                report = diagnostics.validate_report(dict(fixture(), tailscale=state))
                actions = [row['action'] for row in diagnostics.rows(report) if row.get('action')]
                self.assertEqual(actions, ['tailscale-signin'] if state == 'logged-out' else [])

    def test_root_receipt_history_is_distinct_from_actual_functional_verification(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'receipt.json'
            path.write_text(json.dumps(dict(schema=1,state='LOCAL_COMMISSIONED',
                core_sha256='cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791',
                account_runtime_version='0.7.0~rc1',functional_tests='pending')))
            path.chmod(0o644)
            self.assertEqual(self.receipt_probe(path)('0.7.0~rc1'),'recorded')
            self.assertEqual(self.receipt_probe(path)('0.7.0~rc2'),'version-mismatch')
            self.assertEqual(self.receipt_probe(path,owner=1000)('0.7.0~rc1'),'unavailable')
            self.assertEqual(self.receipt_probe(path,links=2)('0.7.0~rc1'),'unavailable')
            link=Path(temporary)/'link.json';link.symlink_to(path)
            self.assertEqual(self.receipt_probe(link)('0.7.0~rc1'),'unavailable')

    def test_success_does_not_claim_functional_backup_or_full_installation(self):
        report = diagnostics.validate_report(fixture())
        rows = diagnostics.rows(report)
        self.assertEqual([r['state'] for r in rows].count('healthy'), 6)
        self.assertEqual([r['state'] for r in rows].count('not-tested'), 4)
        self.assertFalse(report['changes_performed'])

    def test_health_unavailable_does_not_imply_lost_connection(self):
        for mount in (True, False, None):
            with self.subTest(mount=mount):
                data = fixture()
                data.update(health_http=503, readonly_usb=mount)
                row = diagnostics.rows(diagnostics.validate_report(data))[2]
                self.assertEqual(row['state'], 'failed')
                self.assertIn('Pi replied', row['detail'])
                self.assertEqual('USB drive' in row['detail'], mount is None)

    def test_missing_and_failed_are_distinct(self):
        data = fixture()
        data.update(website_http=200, health_http=None, readonly_usb=None, tailscale='logged-out')
        rows = diagnostics.rows(diagnostics.validate_report(data))
        self.assertEqual([r['state'] for r in rows[1:5]], ['failed', 'unavailable', 'unavailable', 'failed'])

    def test_remote_strings_and_invalid_types_cannot_enter_support_export(self):
        for key, value in [('website_http', True), ('readonly_usb', 1), ('tailscale', 'secret@example.invalid'),
                           ('installer_version', 'password=secret'), ('extra_credentials', 'secret'), ('first_boot', 'log=secret')]:
            data = fixture()
            data[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnostics.validate_report(data)

    def test_export_uses_allowlist_and_private_exclusive_file(self):
        data = diagnostics.validate_report(fixture())
        data.update(host='private.invalid', token='DO-NOT-EXPORT', raw_logs='confidential')
        data['public_origin'] = 'https://private-device.example.ts.net'
        with tempfile.TemporaryDirectory() as directory:
            path = diagnostics.export_report(Path(directory), data, '2026-12-12 13:00:00 UTC')
            text = path.read_text()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for forbidden in ('DO-NOT-EXPORT', 'confidential', 'private.invalid', 'private-device'):
                self.assertNotIn(forbidden, text)
            document = json.loads(text)
            self.assertEqual(document['units']['storage_total'], 'bytes')
            self.assertEqual(document['received_at_utc'], '2026-12-12 13:00:00 UTC')

    def test_unsafe_export_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            os.chmod(directory, 0o755)
            with self.assertRaises(ValueError):
                diagnostics.export_report(Path(directory), diagnostics.validate_report(fixture()), '2026-12-12 13:00:00 UTC')

    def test_probe_uses_existing_strict_host_transport_without_running_here(self):
        with patch.object(diagnostics.system_monitor, 'inspect_fixed_probe', return_value={'status':'CONNECTION_TIMEOUT'}) as run:
            self.assertEqual(diagnostics.inspect_remote('device', 'pinned-hosts'), {'status':'CONNECTION_TIMEOUT'})
        self.assertIs(run.call_args.args[2], diagnostics.PROBE)
        self.assertIs(run.call_args.args[3], diagnostics.validate_report)
        compile(diagnostics.PROBE, '<diagnostic-probe>', 'exec')


if __name__ == '__main__':
    unittest.main()

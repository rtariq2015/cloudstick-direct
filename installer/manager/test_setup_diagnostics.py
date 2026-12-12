import json
import ast
import os
import re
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
        exec(compile(ast.Module(body=[function],type_ignores=[]),'<fixed-receipt-probe>','exec'),namespace)
        return namespace['installation_receipt']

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
            exec(compile(ast.Module(body=[function], type_ignores=[]), '<fixed-firstboot-probe>', 'exec'), namespace)
            read_status = namespace['first_boot_status']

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
            self.assertEqual(read_status('recorded'), 'locally-installed')
            self.assertEqual(read_status('unavailable'), 'unavailable')
            state = 'failed'
            self.assertEqual(read_status('recorded'), 'recovery-required')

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

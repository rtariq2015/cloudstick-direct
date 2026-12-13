"""Offline installed-layout contracts; candidate builds are explicit opt-in."""
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('verify_deb', ROOT / 'installer/packaging/verify_deb.py')
packaging = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packaging)
LAUNCH_SPEC = importlib.util.spec_from_file_location(
    'manager_launcher', ROOT / 'installer/packaging/manager_launcher.py')
launcher = importlib.util.module_from_spec(LAUNCH_SPEC)
LAUNCH_SPEC.loader.exec_module(launcher)


def run(*argv):
    return subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)


def fake_dashboard():
    class Bridge:
        def __init__(self):
            self.closed = self.busy = False
            self.authentication = 'key'
            self.changed = Mock()
            self.original_check = Mock()
            self.device_name = 'synthetic-device'

        def name(self):
            return self.device_name

        def check(self, kind):
            self.original_check(kind, os.environ.get('SSH_AUTH_SOCK'))

    return SimpleNamespace(ManagerBridge=Bridge, KEY='key',
                           Slot=lambda *args: lambda method: method, load_window=Mock())


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='cloudstick-unified-test-')
        cls.directory = Path(cls.temporary.name)
        cls.extracted = cls.directory / 'extracted'
        packaging.stage(cls.extracted)
        cls.app = cls.extracted / packaging.APP

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_exact_product_assets_and_no_fixtures(self):
        self.assertEqual({p.name for p in (self.extracted / 'DEBIAN').iterdir()}, {'control'})
        for active in ('etc/systemd/system', 'lib/systemd/system', 'usr/lib/systemd/system'):
            self.assertFalse((self.extracted / active).exists())
        self.assertFalse((self.app / 'setup/launcher.py').exists())
        inventory = set(packaging.source_inventory())
        for required in ('installer/manager/qml/Main.qml',
                         'installer/manager/terminal_assets/vendor/xterm/LICENSE',
                         'installer/manager/terminal_assets/vendor/addon-fit/LICENSE',
                         'installer/manager/terminal_assets/ASSET-MANIFEST.json',
                         'installer/manager/requirements-sftp.txt', 'tools/ssh_context.py',
                         'installer/setup/wizard.py', 'installer/setup/unified_install.py',
                         'installer/manager/qml/Installation.qml', 'installer/agent/release_auth.py'):
            self.assertIn(Path(required), inventory)
        self.assertFalse(any('fixture' in str(path) or 'test_' in path.name
                             or '__pycache__' in str(path) for path in inventory
                             if not path.is_relative_to('installer/payload')))
        for path in inventory:
            installed = packaging.installed_path(path)
            expected = packaging.original_templates().get(installed, (ROOT / path).read_bytes())
            self.assertEqual(expected, (self.extracted / installed).read_bytes())

    def test_future_source_collected_private_state_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('installer/install.py', 'installer/provision.py', 'installer/product.json',
                         'tools/ssh_context.py', 'tools/launch_manager.py', 'installer/setup/new_product.py',
                         'installer/setup/subpackage/__init__.py',
                         'installer/manager/qml/Installation.qml',
                         'installer/manager/secret.key', 'installer/manager/history.json',
                         'installer/manager/private_fixture.py',
                         'installer/manager/__pycache__/stale.py',
                         'installer/agent/test_example.py'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('')
            (root / 'installer/manifest.json').write_text('{}')
            inventory = set(packaging.source_inventory(root))
            self.assertIn(Path('installer/setup/new_product.py'), inventory)
            self.assertIn(Path('installer/setup/subpackage/__init__.py'), inventory)
            self.assertIn(Path('installer/manager/qml/Installation.qml'), inventory)
            self.assertFalse(any('secret' in str(path) or 'history' in str(path)
                                 or 'fixture' in str(path) or 'test_' in str(path)
                                 or '__pycache__' in str(path) for path in inventory))
            (root / 'installer/setup/new_product.py').unlink()
            (root / 'installer/setup/new_product.py').symlink_to('/etc/passwd')
            with self.assertRaisesRegex(RuntimeError, 'Symlink'):
                packaging.source_inventory(root)

    def test_payload_original_bytes_and_modes(self):
        manifest = packaging.package_manifest()
        for name, record in manifest.items():
            path = self.app / 'payload' / name
            self.assertEqual(packaging.digest(path), record['sha256'])
            self.assertEqual(path.stat().st_mode & 0o7777, record['mode'])

    def test_headless_manager_missing_qt_clear_error(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(
                launcher.importlib, 'import_module', side_effect=ImportError):
            self.assertEqual(launcher.main(['--check-runtime']), 2)

    def test_offline_import_only_never_runs_dashboard(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(
                launcher.importlib, 'import_module') as imported:
            self.assertEqual(launcher.main(['--check-runtime']), 0)
            imported.return_value.main.assert_not_called()

    def test_installed_qt_runtime_imports_without_gui(self):
        runtime = os.environ.get('CLOUDSTICK_TEST_QT_PYTHON')
        if not runtime:
            self.skipTest('Set CLOUDSTICK_TEST_QT_PYTHON to an existing approved Qt Python')
        result = run(runtime, '-I', '-B', str(self.app / 'manager_launcher.py'), '--check-runtime')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('PASS:', result.stdout)
        selected = subprocess.run(
            ['/usr/bin/python3', '-I', '-B', str(self.app / 'manager_launcher.py'), '--check-runtime'],
            env={**os.environ, 'CLOUDSTICK_MANAGER_PYTHON': runtime},
            capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(selected.returncode, 0, selected.stdout + selected.stderr)

    def test_installed_qt_slot_dispatch_uses_saved_agent_wrapper(self):
        runtime = os.environ.get('CLOUDSTICK_TEST_QT_PYTHON')
        if not runtime:
            self.skipTest('Existing Qt runtime not selected')
        code = r"""
import os, sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from PySide6.QtCore import QObject, Signal, Slot, QMetaObject, Qt, Q_ARG
sys.path.insert(0, sys.argv[1])
import manager_launcher as launcher
class Bridge(QObject):
    changed = Signal()
    def __init__(self):
        super().__init__()
        self.closed = self.busy = False
        self.authentication = 'key'
        self.calls = []
    def name(self):
        return 'synthetic'
    @Slot(str)
    def check(self, kind):
        self.calls.append((kind, os.environ.get('SSH_AUTH_SOCK')))
dashboard = SimpleNamespace(ManagerBridge=Bridge, Slot=Slot, KEY='key', load_window=Mock())
resolver = Mock(return_value=('/synthetic/saved', 'user_manager'))
launcher.registered_agent_context = resolver
def main():
    bridge = dashboard.ManagerBridge()
    resolver.assert_not_called()
    assert QMetaObject.invokeMethod(bridge, 'check', Qt.DirectConnection, Q_ARG(str, 'connection'))
    assert bridge.calls == [('connection', '/synthetic/saved')]
    resolver.assert_called_once_with([])
dashboard.main = main
launcher.run_dashboard(dashboard)
"""
        result = run(runtime, '-I', '-B', '-c', code, str(self.app))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_offline_dashboard_defers_saved_agent_until_explicit_action(self):
        original = Mock()
        dashboard = fake_dashboard()
        dashboard.load_window = original
        dashboard.main = lambda: dashboard.load_window('engine', 'bridge')
        with patch.object(launcher, 'registered_agent_context') as resolver:
            launcher.run_dashboard(dashboard)
            resolver.assert_not_called()
            self.assertIs(original.call_args.kwargs['agent_resolver'], resolver)
        self.assertIs(dashboard.load_window, original)

    def test_saved_agent_adapter_rejects_invalid_and_replaced_context(self):
        saved = ('/synthetic/saved-agent', ((1, 2),))
        helper = SimpleNamespace(
            registered_context=Mock(return_value=saved), READINESS='/synthetic/ssh_context.py',
            ssh_context=SimpleNamespace(ContextError=ValueError))
        ready = SimpleNamespace(returncode=0, stdout=json.dumps(
            {'status': 'ready', 'source': 'inherited', 'identity_count': 1}))
        with patch.dict('sys.modules', {'launch_manager': helper}), patch.object(
                launcher.subprocess, 'run', return_value=ready) as probe:
            self.assertEqual(launcher.registered_agent_context(), (saved[0], 'user_manager'))
            self.assertEqual(probe.call_args.kwargs['env']['SSH_AUTH_SOCK'], saved[0])
            helper.registered_context.side_effect = [saved, ('changed', ())]
            with self.assertRaisesRegex(RuntimeError, 'Saved SSH agent unavailable'):
                launcher.registered_agent_context()
            helper.registered_context.side_effect = ValueError
            with self.assertRaisesRegex(RuntimeError, 'Saved SSH agent unavailable'):
                launcher.registered_agent_context()

    def test_selected_runtime_requires_absolute_existing_executable(self):
        with patch.dict(os.environ, {'CLOUDSTICK_MANAGER_PYTHON': 'relative-python'}, clear=True):
            self.assertEqual(launcher.main(['--check-runtime']), 2)

    def test_setup_cli_headless_installed_help(self):
        entry = (self.extracted / 'usr/bin/cloudstick-setup').read_text()
        self.assertIn('/setup_entry.py "$@"', entry)
        self.assertNotIn('launcher.py', entry)
        self.assertNotIn('python3-tk', (self.extracted / 'DEBIAN/control').read_text())
        for subcommand in (None, 'plan', 'verify-release', 'stage-release', 'status'):
            args = [] if subcommand is None else [subcommand]
            result = run('/usr/bin/python3', '-I', '-B',
                         str(self.app / 'setup_entry.py'), *args, '--help')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('usage:', result.stdout)
        code = ("import sys;sys.path.insert(0,sys.argv[1]);import unified_install,wizard;"
                "assert not any(m.startswith(('PySide6','tkinter')) for m in sys.modules)")
        result = run('/usr/bin/python3', '-I', '-B', '-c', code, str(self.app / 'setup'))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_setup_entry_forwards_frozen_json_transport(self):
        plan = {'release_sha256': 'a' * 64, 'shared_folder': 'QA', 'enable_filen': False,
                'enable_tailscale': False, 'filen_destination': '', 'operating_mode': 'preserve'}
        cases = [(('plan',), json.dumps(plan)),
                 (('status', '--checkpoint-dir', str(self.directory / 'missing-checkpoint')), ''),
                 (('verify-release',), ''), (('stage-release',), ''), (('install',), '')]
        for argv, data in cases:
            with self.subTest(argv=argv):
                results = [subprocess.run(
                    ['/usr/bin/python3', '-I', '-B', str(self.app / entry), *argv],
                    input=data, capture_output=True, text=True, timeout=15, check=False)
                    for entry in ('setup_entry.py', 'setup/unified_install.py')]
                self.assertEqual((results[0].returncode, results[0].stdout, results[0].stderr),
                                 (results[1].returncode, results[1].stdout, results[1].stderr))
                self.assertFalse(json.loads(results[0].stdout)['installation_performed'])

    def test_readiness_failure_never_pins_or_mutates_inherited_context(self):
        saved = ('/synthetic/saved-agent', ((1, 2),))
        helper = SimpleNamespace(
            registered_context=Mock(return_value=saved), READINESS='/synthetic/ssh_context.py',
            ssh_context=SimpleNamespace(ContextError=ValueError))
        for ready in ({'status': 'ready', 'source': 'inherited', 'identity_count': 0},
                      {'status': 'ready', 'source': 'user_manager', 'identity_count': 1},
                      {'status': 'unavailable'}, []):
            with self.subTest(ready=ready), patch.dict('sys.modules', {'launch_manager': helper}), \
                    patch.dict(os.environ, {'SSH_AUTH_SOCK': '/synthetic/inherited'}), patch.object(
                        launcher.subprocess, 'run', return_value=SimpleNamespace(
                            returncode=0, stdout=json.dumps(ready))):
                selected = []
                with self.assertRaisesRegex(RuntimeError, 'Saved SSH agent unavailable'):
                    launcher.registered_agent_context(selected)
                self.assertFalse(selected)
                self.assertEqual(os.environ['SSH_AUTH_SOCK'], '/synthetic/inherited')

    def test_desktop_setup_selects_installation_and_restores_hooks(self):
        desktop = (self.extracted / 'usr/share/applications/cloudstick-setup.desktop').read_text()
        self.assertIn('Exec=/usr/bin/cloudstick-manager --installation\n', desktop)
        dashboard = fake_dashboard()
        original, bridge_type = dashboard.load_window, dashboard.ManagerBridge
        dashboard.load_window.return_value.property.return_value = False
        dashboard.main = lambda: dashboard.load_window('engine', dashboard.ManagerBridge())
        with patch.object(launcher, 'registered_agent_context') as resolver:
            window = launcher.run_dashboard(dashboard, installation=True)
            window.setProperty.assert_called_once_with('selectedPage', 'Installation')
            resolver.assert_not_called()
        self.assertIs(dashboard.load_window, original)
        self.assertIs(dashboard.ManagerBridge, bridge_type)
        with patch.object(launcher.os, 'getuid', return_value=1000), patch.object(
                launcher.os, 'geteuid', return_value=1000), patch.dict(os.environ, {}, clear=True), patch.object(
                launcher.importlib, 'import_module', return_value=dashboard), patch.object(
                launcher, 'run_dashboard', return_value=0) as run_ui:
            self.assertEqual(launcher.main(['--installation']), 0)
            run_ui.assert_called_once_with(dashboard, installation=True)

    def test_key_checks_pin_saved_identity_and_reject_changed_or_unavailable(self):
        saved = ('/synthetic/saved-agent', ((1, 2),))
        helper = SimpleNamespace(
            registered_context=Mock(return_value=saved), READINESS='/synthetic/ssh_context.py',
            ssh_context=SimpleNamespace(ContextError=ValueError))
        ready = SimpleNamespace(returncode=0, stdout=json.dumps(
            {'status': 'ready', 'source': 'inherited', 'identity_count': 1}))
        dashboard = fake_dashboard()

        def main():
            bridge = dashboard.ManagerBridge()
            probe.assert_not_called()
            helper.registered_context.assert_not_called()
            for kind in ('connection', 'monitoring', 'compatibility'):
                bridge.check(kind)
            self.assertEqual(bridge.original_check.call_count, 3)
            self.assertEqual(bridge.original_check.call_args.args,
                             ('compatibility', saved[0]))
            self.assertEqual(bridge._saved_agent_selection, [saved])
            before = probe.call_count
            helper.registered_context.return_value = (saved[0], ((1, 3),))
            bridge.check('connection')
            self.assertEqual(probe.call_count, before)  # reject replacement before readiness probe
            self.assertEqual(bridge.original_check.call_count, 3)
            self.assertIn('No connection', bridge.status)
            helper.registered_context.side_effect = ValueError
            bridge.check('monitoring')
            self.assertEqual(bridge.original_check.call_count, 3)
            self.assertEqual(bridge._saved_agent_selection, [saved])

        dashboard.main = main
        with patch.dict('sys.modules', {'launch_manager': helper}), patch.dict(
                os.environ, {'SSH_AUTH_SOCK': '/synthetic/invalid-inherited'}), patch.object(
                launcher.subprocess, 'run', return_value=ready) as probe:
            launcher.run_dashboard(dashboard)
            self.assertEqual(os.environ['SSH_AUTH_SOCK'], saved[0])
            self.assertEqual(probe.call_count, 3)

    def test_unavailable_first_key_check_blocks_inherited_fallback(self):
        dashboard = fake_dashboard()

        def main():
            bridge = dashboard.ManagerBridge()
            bridge.check('connection')
            bridge.original_check.assert_not_called()
            self.assertEqual(os.environ['SSH_AUTH_SOCK'], '/synthetic/invalid-inherited')
            self.assertFalse(bridge._saved_agent_selection)

        dashboard.main = main
        with patch.dict(os.environ, {'SSH_AUTH_SOCK': '/synthetic/invalid-inherited'}), patch.object(
                launcher, 'registered_agent_context', side_effect=RuntimeError) as resolver:
            launcher.run_dashboard(dashboard)
            resolver.assert_called_once_with([])

    def test_password_and_noop_checks_preserve_original_without_agent(self):
        dashboard = fake_dashboard()

        def main():
            bridge = dashboard.ManagerBridge()
            bridge.check('unknown')
            bridge.busy = True
            bridge.check('connection')
            bridge.busy = False
            bridge.closed = True
            bridge.check('monitoring')
            bridge.closed = False
            bridge.device_name = ''
            bridge.check('connection')
            bridge.original_check.assert_not_called()
            bridge.device_name = 'synthetic-device'
            bridge.authentication = 'password'
            bridge.check('connection')
            bridge.original_check.assert_called_once_with('connection', '/synthetic/inherited')

        dashboard.main = main
        with patch.dict(os.environ, {'SSH_AUTH_SOCK': '/synthetic/inherited'}), patch.object(
                launcher, 'registered_agent_context') as resolver:
            launcher.run_dashboard(dashboard)
            resolver.assert_not_called()

    def test_installation_flag_import_only_keeps_startup_offline(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(
                launcher.importlib, 'import_module') as imported, patch.object(
                launcher, 'registered_agent_context') as resolver, patch.object(
                launcher.subprocess, 'run') as probe:
            self.assertEqual(launcher.main(['--installation', '--check-runtime']), 0)
            imported.return_value.main.assert_not_called()
            resolver.assert_not_called()
            probe.assert_not_called()


@unittest.skipUnless(os.environ.get('CLOUDSTICK_TEST_BUILD_PACKAGE') == '1',
                     'Candidate build reserved for coordinator final source freeze')
class CandidateBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='cloudstick-build-test-')
        cls.directory = Path(cls.temporary.name)
        cls.package = cls.directory / 'candidate.deb'
        result = run('bash', str(ROOT / 'installer/packaging/build_deb.sh'),
                     '--output', str(cls.package))
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_real_package_verification(self):
        packaging.verify(self.package)

    def test_no_overwrite_and_bad_flags(self):
        before = packaging.digest(self.package)
        for args in (('--output', str(self.package)), ('--version', '../bad'),
                     ('--unknown',), ('--output',)):
            result = run('bash', str(ROOT / 'installer/packaging/build_deb.sh'), *args)
            self.assertNotEqual(result.returncode, 0)
        self.assertEqual(packaging.digest(self.package), before)

    def test_explicit_version_roundtrip(self):
        package = self.directory / 'versioned.deb'
        result = run('bash', str(ROOT / 'installer/packaging/build_deb.sh'),
                     '--output', str(package), '--version', '0.6.0~test2')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        packaging.verify(package, '0.6.0~test2')



if __name__ == '__main__':
    unittest.main()

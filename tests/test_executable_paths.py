"""AST-isolated process/cleanup boundaries; no application initializers or live tools."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / 'installer/payload/opt'
SITES = {
    'cloudstick-guardian/wifi_decision.py': [(16, '/usr/bin/curl'), (97, '/usr/bin/python3')],
    'cloudstick-storage/CloudStick_Storage_Stage04.py': [(179, '/usr/bin/mountpoint'), (347, '/usr/bin/mountpoint'), (700, '/usr/bin/mountpoint')],
    'cloudstick-storage/CloudStick_Storage_Stage07.py': [(154, '/usr/bin/systemctl')],
    'cloudstick-storage/storage_core.py': [(388, '/usr/bin/mountpoint')],
    'cloudstick-storage/coordinator.py': [(45, '/usr/bin/systemctl'), (370, '/usr/bin/findmnt'), (388, '/usr/sbin/losetup')],
}


def tree(relative):
    return ast.parse((PAYLOAD / relative).read_text())


def function(relative, name, **namespace):
    node = next(n for n in tree(relative).body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), relative, 'exec'), namespace)
    return namespace[name]


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


class ExecutablePaths(unittest.TestCase):
    def test_dependency_pins_match_candidate_bytes(self):
        storage = PAYLOAD / 'cloudstick-storage'
        for file, variable in (('CloudStick_Storage_Stage07.py', 'SHA04'),
                               ('CloudStick_Storage_Stage09.py', 'DEPS'), ('coordinator.py', 'EXPECTED')):
            node = next(n for n in ast.parse((storage / file).read_text()).body
                        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == variable for t in n.targets))
            pins = ast.literal_eval(node.value)
            if isinstance(pins, str): pins = {'CloudStick_Storage_Stage04.py': pins}
            for name, digest in pins.items():
                self.assertEqual(hashlib.sha256((storage / name).read_bytes()).hexdigest(), digest)
        for file in ('backup-release-v1/backup_executor_pins.json', 'restore-release-v1/pins.json'):
            for name, digest in json.loads((storage / file).read_text()).items():
                source = storage / name
                if file.startswith('backup') and name == 'file_backup.py': source = storage / 'backup-release-v1' / name
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), digest)

    def test_all_ten_process_boundaries_under_hostile_path(self):
        # Actual harmless executables prove basename lookup selects the hostile
        # PATH entry. Canonical calls are intercepted, never executed on this host.
        with tempfile.TemporaryDirectory() as td:
            for name in ('curl', 'python3', 'mountpoint', 'systemctl', 'findmnt', 'losetup'):
                p = Path(td) / name
                p.write_text('#!/bin/sh\nprintf hostile\n')
                p.chmod(0o700)
            for relative, sites in SITES.items():
                for line, canonical in sites:
                    with self.subTest(relative=relative, line=line):
                        node = next(n for n in ast.walk(tree(relative)) if isinstance(n, ast.Call)
                                    and isinstance(n.func, ast.Attribute)
                                    and isinstance(n.func.value, ast.Name)
                                    and n.func.value.id == 'subprocess'
                                    and n.args and isinstance(n.args[0], ast.List)
                                    and n.args[0].lineno == line)
                        self.assertEqual(node.args[0].elts[0].value, canonical)
                        ns = dict(url='https://synthetic.invalid', SELECTOR='/synthetic/selector.py',
                                  target='/synthetic/mount', mountpoint='/synthetic/mount',
                                  p='/synthetic/mount', u='synthetic.service', unit='synthetic.service',
                                  fields=['/dev/synthetic'])
                        args = eval(compile(ast.Expression(node.args[0]), relative, 'eval'), ns)
                        kwargs = {k.arg: ast.literal_eval(k.value) for k in node.keywords}
                        old_args = [Path(canonical).name] + args[1:]
                        old = subprocess.run(old_args, env={'PATH': td}, capture_output=True, text=True, timeout=2)
                        self.assertEqual(old.stdout, 'hostile')
                        for effect in (types.SimpleNamespace(returncode=1, stdout=''),
                                       FileNotFoundError(canonical), subprocess.TimeoutExpired(args, 1)):
                            calls = []
                            def boundary(actual, **actual_kwargs):
                                calls.append(actual)
                                self.assertEqual(actual, args)
                                self.assertEqual(actual_kwargs, kwargs)
                                if isinstance(effect, Exception):
                                    raise effect
                                return effect
                            ns['subprocess'] = types.SimpleNamespace(run=boundary, check_output=boundary)
                            with patch.dict(os.environ, {'PATH': td}):
                                if isinstance(effect, Exception):
                                    with self.assertRaises(type(effect)):
                                        eval(compile(ast.Expression(node), relative, 'eval'), ns)
                                else:
                                    self.assertIs(eval(compile(ast.Expression(node), relative, 'eval'), ns), effect)
                            self.assertEqual(len(calls), 1, 'No PATH fallback')

    def test_wifi_decisions_and_missing_selector(self):
        relative = 'cloudstick-guardian/wifi_decision.py'
        for effect in (types.SimpleNamespace(returncode=0, stdout='204'),
                       types.SimpleNamespace(returncode=1, stdout='204'),
                       types.SimpleNamespace(returncode=0, stdout='200'),
                       FileNotFoundError(), subprocess.TimeoutExpired('synthetic', 7)):
            run = Mock(side_effect=effect if isinstance(effect, Exception) else None, return_value=effect)
            probe = function(relative, 'internet_available', subprocess=types.SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
            self.assertEqual(probe(), not isinstance(effect, Exception) and effect.returncode == 0 and effect.stdout == '204')
            self.assertTrue(all(c.args[0][0] == '/usr/bin/curl' for c in run.call_args_list))
        for error in (FileNotFoundError(), subprocess.TimeoutExpired('synthetic', 90), subprocess.CalledProcessError(1, 'synthetic')):
            output = Mock(side_effect=error)
            main = function(relative, 'main', subprocess=types.SimpleNamespace(check_output=output), SELECTOR='/synthetic', json=json)
            with patch('sys.argv', ['synthetic']), self.assertRaises(type(error)):
                main()
            self.assertEqual(output.call_count, 1)

    def test_service_unknown_semantics(self):
        for effect, expected in ((FileNotFoundError(), 'unknown'), (subprocess.TimeoutExpired('synthetic', 10), 'unknown'),
                                 (types.SimpleNamespace(returncode=3, stdout='inactive\n'), 'inactive'),
                                 (types.SimpleNamespace(returncode=1, stdout=''), 'unknown')):
            run = Mock(side_effect=effect if isinstance(effect, Exception) else None, return_value=effect)
            status = function('cloudstick-storage/coordinator.py', 'service_status',
                              subprocess=types.SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
            self.assertEqual(status('synthetic.service'), expected)
            self.assertEqual(run.call_count, 1)

    def test_restoration_mount_decisions(self):
        import urllib.request
        import urllib.error
        class Response:
            def __init__(self, status): self.status = status
            def __enter__(self): return self
            def __exit__(self, *_args): return False
        opener = Mock()
        opener.open.side_effect = lambda url, **_kw: Response(401 if ':8091/' in url else 200)
        live = Mock()
        live.__str__ = Mock(return_value='/synthetic/image')
        live.stat.return_value.st_size = 1024**3
        for mount_rc, mount_text, loop_rc, loop_text, expected, count in (
                (1, '', 0, '', False, 1),
                (0, '/dev/synthetic ext4 ro', 0, '', False, 1),
                (0, '/dev/synthetic vfat rw', 0, '', False, 1),
                (0, '/dev/synthetic vfat ro', 1, '/synthetic/image', False, 2),
                (0, '/dev/synthetic vfat ro', 0, '/other', False, 2),
                (0, '/dev/synthetic vfat ro', 0, '/synthetic/image', True, 2)):
            run = Mock(side_effect=[types.SimpleNamespace(returncode=mount_rc, stdout=mount_text),
                                    types.SimpleNamespace(returncode=loop_rc, stdout=loop_text)])
            verify = function('cloudstick-storage/coordinator.py', 'verify_services_restored',
                              subprocess=types.SimpleNamespace(run=run), service_status=lambda _u: 'active', LIVE=live, GIB=1024**3)
            with patch.object(urllib.request, 'build_opener', return_value=opener):
                self.assertEqual(verify()['verified'], expected)
            self.assertEqual(run.call_count, count)
        for fail_at in (0, 1):
            for error in (FileNotFoundError(), subprocess.TimeoutExpired('synthetic', 10)):
                effects = [types.SimpleNamespace(returncode=0, stdout='/dev/synthetic vfat ro')]*fail_at+[error]
                run = Mock(side_effect=effects)
                verify = function('cloudstick-storage/coordinator.py', 'verify_services_restored',
                                  subprocess=types.SimpleNamespace(run=run), service_status=lambda _u: 'active', LIVE=live, GIB=1024**3)
                with patch.object(urllib.request, 'build_opener', return_value=opener), self.assertRaises(type(error)):
                    verify()
                self.assertEqual(run.call_count, fail_at+1)

    def test_masked_start_guard(self):
        relative = 'cloudstick-storage/CloudStick_Storage_Stage07.py'
        node = next(n for n in tree(relative).body if isinstance(n, ast.FunctionDef) and n.name == 'systemd_test')
        start = next(i for i, n in enumerate(node.body) if getattr(n, 'lineno', 0) == 154)
        code = compile(ast.Module(body=node.body[start:start+2], type_ignores=[]), relative, 'exec')
        for rc, masked, allowed in ((0, True, False), (1, False, False), (1, True, True)):
            ns = dict(subprocess=types.SimpleNamespace(run=Mock(return_value=types.SimpleNamespace(returncode=rc))),
                      need=need, inactive_mask=lambda _u: masked, u='synthetic.service')
            if allowed: exec(code, ns)
            else:
                with self.assertRaises(RuntimeError): exec(code, ns)

    def test_cleanup_loops_keep_release_guards(self):
        # Execute only the actual cleanup loop, never its root lab entrypoint.
        for relative, sites in SITES.items():
            for line, canonical in sites:
                if canonical != '/usr/bin/mountpoint':
                    continue
                module = tree(relative)
                loop = next(n for n in ast.walk(module) if isinstance(n, ast.For)
                            and n.lineno < line <= n.end_lineno and any(isinstance(x, ast.Call)
                            and isinstance(x.func, ast.Attribute) and x.func.attr == 'rmdir' for x in ast.walk(n)))
                for rc in (0, 1, 32):
                    target = Mock()
                    ns = dict(subprocess=types.SimpleNamespace(run=Mock(return_value=types.SimpleNamespace(returncode=rc))), need=need,
                              a=target, b=target, m=target, good=Path('/synthetic/good'), failure=Path('/synthetic/failure'),
                              mounts=[target], RuntimeError=RuntimeError)
                    # Supply only synthetic targets; preserve the production body.
                    isolated = ast.For(target=loop.target, iter=ast.Name(id='targets', ctx=ast.Load()), body=loop.body, orelse=[])
                    ns['targets'] = [target]
                    code = compile(ast.fix_missing_locations(ast.Module(body=[isolated], type_ignores=[])), relative, 'exec')
                    if rc == 32:
                        exec(code, ns)
                        target.rmdir.assert_called_once()
                    else:
                        with self.assertRaises(RuntimeError):
                            exec(code, ns)
                        target.rmdir.assert_not_called()
                for error in (FileNotFoundError(), subprocess.TimeoutExpired('synthetic', 1)):
                    ns['subprocess'].run = Mock(side_effect=error)
                    target.reset_mock()
                    with self.assertRaises(type(error)): exec(code, ns)
                    target.rmdir.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)

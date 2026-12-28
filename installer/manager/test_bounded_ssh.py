"""Exercise the production readers with small, local, disposable children only."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import compatibility
from connection_routes import ConnectionRoutes
from device_integration import SessionRoute
from device_registry import Registry, fingerprint
import package_transfer
import service_control
import ssh_auth
from ssh_connection import Device, inspect_device
from test_device_registry import synthetic_key


class OutputContracts(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.registry = Registry(root / 'registry')
        key = synthetic_key()
        self.device = Device('synthetic.invalid')
        self.registry.enroll('Fixture', self.device, key, fingerprint(key))
        self.routes = ConnectionRoutes(self.registry)
        self.trust = '/tmp/cloudstick-trust-fixture/known_hosts'
        self.package = root / 'input.deb'
        self.data = b'synthetic' * 20000
        self.package.write_bytes(self.data)
        self.package.chmod(0o600)
        self.checksum = hashlib.sha256(self.data).hexdigest()
        self.enterContext(patch.object(ssh_auth, 'password_environment', return_value={}))
        self.spawn = subprocess.Popen

    def transfer(self):
        return package_transfer.transfer_registered(self.routes, 'Fixture', self.package,
                                                    self.checksum, len(self.data), 'local')

    def test_each_budget_combined_pipes_oversize_and_owned_cleanup(self):
        for limit, expected, call in [
            (8192, 'INVALID_REMOTE_RESPONSE', lambda: inspect_device(self.device, self.trust)),
            (16384, 'INVALID_REMOTE_RESPONSE', lambda: compatibility.inspect_remote(self.device, self.trust)),
            (8192, 'INVALID_REMOTE_RESPONSE', lambda: inspect_device(
                self.device, self.trust, password_session=ssh_auth.PasswordSession())),
            (16384, 'INVALID_REMOTE_RESPONSE', lambda: compatibility.inspect_remote(
                self.device, self.trust, password_session=ssh_auth.PasswordSession())),
            (2048, 'RESTART_OUTCOME_UNKNOWN', lambda: service_control.restart_website(
                self.routes, 'Fixture', mode='local', approved=True)),
            (8192, 'TRANSFER_OUTCOME_UNKNOWN', self.transfer),
        ]:
            for out, err in [(limit+1,0),(0,limit+1),(limit//2,limit//2+1)]:
                children = []
                def substitute(argv, **kwargs):
                    self.assertEqual(argv[0], '/usr/bin/ssh')
                    self.assertTrue(kwargs['start_new_session'])
                    self.assertFalse(kwargs['shell'])
                    code = (f"import os,time; os.write(1,b'x'*{out}); os.write(2,b'y'*{err}); "
                            "time.sleep(2)")
                    child = self.spawn([sys.executable, '-I', '-c', code], **kwargs)
                    children.append(child)
                    return child
                with self.subTest(limit=limit, expected=expected, out=out), patch('subprocess.Popen', substitute):
                    result = call()
                    self.assertEqual(result['status'], expected)
                    self.assertFalse(result.get('installation_authorized'))
                    self.assertEqual(len(children), 1)
                    self.assertLess(children[0].returncode, 0)
                    self.assertTrue(children[0].stdout.closed and children[0].stderr.closed)

    def test_transfer_streams_open_file_and_timeout_is_unknown(self):
        def read_input(argv, **kwargs):
            self.assertEqual(kwargs['stdin'].tell(), 0)
            code = ("import hashlib,sys; d=sys.stdin.buffer.read(); "
                    "print(hashlib.sha256(d).hexdigest())")
            return self.spawn([sys.executable, '-I', '-c', code], **kwargs)
        with self.package.open('rb') as source, patch('subprocess.Popen', read_input):
            response = ssh_auth.run_bounded_probe(['fixture'], stdin=source, timeout=3, output_limit=8192)
            self.assertEqual(response.stdout.strip(), self.checksum)
        with patch.object(package_transfer, 'run_bounded_probe',
                          side_effect=subprocess.TimeoutExpired('fixture', 900)) as send:
            self.assertEqual(self.transfer()['status'], 'TRANSFER_OUTCOME_UNKNOWN')
            send.assert_called_once()
            self.assertTrue(send.call_args.kwargs['stdin'].closed)

    def test_automatic_agent_is_scoped_to_pinned_probe(self):
        self.routes.register_tailscale('Fixture','100.64.0.8')
        route = SessionRoute(self.routes,'Fixture','automatic',ssh_auth.KEY,'Light')
        def substitute(argv, **kwargs):
            self.assertEqual(kwargs['env']['SSH_AUTH_SOCK'], '/synthetic/agent')
            self.assertIn('StrictHostKeyChecking=yes', argv)
            code = """print('{"hostname":"test","model":"Raspberry Pi Zero 2 W","architecture":"aarch64"}')"""
            return self.spawn([sys.executable, '-I', '-c', code], **kwargs)
        with patch('subprocess.Popen', substitute):
            self.assertEqual(route.resolve(('/synthetic/agent', ())), 'local')

    def test_cancel_during_password_collection_reaps_process(self):
        session = ssh_auth.PasswordSession()
        started = threading.Event()
        children, results = [], []
        def substitute(argv, **kwargs):
            child = self.spawn([sys.executable, '-I', '-c', 'import time; time.sleep(5)'], **kwargs)
            children.append(child)
            started.set()
            return child
        with patch('subprocess.Popen', substitute):
            worker = threading.Thread(target=lambda: results.append(inspect_device(
                self.device, self.trust, password_session=session)))
            worker.start()
            self.assertTrue(started.wait(2))
            session.cancel()
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.assertEqual(results[0]['status'], 'AUTHENTICATION_REQUIRED')
        self.assertLess(children[0].returncode, 0)
        self.assertIsNone(session.process)

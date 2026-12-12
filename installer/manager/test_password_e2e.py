"""TEST ONLY: installed Paramiko serves a disposable loopback OpenSSH fixture.

No product dependency. Automated dummy ASKPASS stand-in tests transport; actual
product dialog is tested separately in test_password_gui and by coordinator.
"""
import io
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import ssh_auth as auth
from connection_routes import ConnectionRoutes
from device_integration import EnrollmentConnection, check_enrollment, finish_enrollment
from device_registry import Registry, fingerprint
from ssh_connection import Device, IDENTITY_COMMAND, inspect_device

try:
    import paramiko
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption
except ImportError:
    paramiko = None

IDENTITY = {"hostname": "synthetic", "architecture": "aarch64", "model": "Raspberry Pi Zero 2 W"}
DUMMY = "synthetic-fixture-only"


@unittest.skipIf(paramiko is None, "Already installed system Paramiko unavailable; no installation allowed")
class LocalPasswordSSH(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One bounded socket capability check, never retry an unavailable sandbox.
        listener = None
        try:
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
        except OSError as error:
            raise unittest.SkipTest("Sandbox cannot bind localhost; coordinator must run /usr/bin/python3 -B installer/manager/test_password_e2e.py") from error
        finally:
            if listener is not None:
                listener.close()

    def key(self):
        raw = Ed25519PrivateKey.generate().private_bytes(Encoding.PEM, PrivateFormat.OpenSSH, NoEncryption())
        return paramiko.Ed25519Key.from_private_key(io.StringIO(raw.decode()))

    def exercise(self, response="correct", mismatch=False, real_helper=False, accept_empty=False, enroll=False):
        key = self.key()
        attempts, commands, errors = [], [], []
        done = threading.Event()

        class Server(paramiko.ServerInterface):
            def get_allowed_auths(self, username):
                return "password"

            def check_auth_password(self, username, password):
                attempts.append(username)  # Never retain the response in evidence.
                return paramiko.AUTH_SUCCESSFUL if username == "pi" and (password == DUMMY or (accept_empty and password == "")) else paramiko.AUTH_FAILED

            def check_channel_request(self, kind, chanid):
                return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

            def check_channel_exec_request(self, channel, command):
                commands.append(command.decode())
                done.set()
                return True

        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(8)
        port = listener.getsockname()[1]

        def serve_connection():
            transport = None
            try:
                connection, _ = listener.accept()
                transport = paramiko.Transport(connection)
                transport.add_server_key(key)
                transport.start_server(server=Server())
                channel = transport.accept(8)
                if channel and done.wait(3):
                    channel.sendall(json.dumps(IDENTITY).encode())
                    channel.send_exit_status(0)
                    channel.close()
                    # Let OpenSSH finish its disconnect before forcing teardown.
                    # Bounded wait; the existing 8s/3s/12s limits are unchanged.
                    transport.join(1)
            except (EOFError, OSError, paramiko.SSHException) as error:
                errors.append(type(error).__name__)
            finally:
                if transport:
                    transport.close()

        def serve():
            try:
                for _ in range(2 if enroll else 1):
                    serve_connection()
            finally:
                listener.close()

        thread = threading.Thread(target=serve)
        thread.start()
        try:
            with tempfile.TemporaryDirectory(prefix="cloudstick-trust-", dir="/tmp") as td:
                trust = Path(td)/"known_hosts"
                pin = self.key() if mismatch else key
                trust.write_text("cloudstick-enrolled " + pin.get_name() + " " + pin.get_base64() + "\n")
                # This dummy-only stand-in is test presentation glue, never shipped.
                helper = Path(td)/"synthetic-askpass"
                marker = Path(td)/"prompt-count"
                body = "#!/usr/bin/python3 -I\nfrom pathlib import Path\nimport sys\nPath("+repr(str(marker))+").touch()\n"
                if response == "cancel":
                    body += "sys.exit(1)\n"
                else:
                    body += "print("+repr(DUMMY if response == "correct" else "synthetic-wrong")+")\n"
                helper.write_text(body)
                helper.chmod(0o700)
                with patch.dict("os.environ", {"DISPLAY": ":9999", "XAUTHORITY": "/tmp/synthetic-nonexistent-authority"}, clear=True), patch.object(auth, "HELPER", auth.HELPER if real_helper else helper):
                    device = Device("127.0.0.1", port=port)
                    session = auth.PasswordSession()
                    if enroll:
                        request = EnrollmentConnection("", device, "")
                        expected = fingerprint(pin.get_name() + " " + pin.get_base64())
                        report = check_enrollment(request, expected, "", auth.PASSWORD, session)
                        if report.get("connected") is True:
                            registry = Registry(Path(td) / "registry")
                            routes = ConnectionRoutes(registry)
                            name = finish_enrollment(registry, routes, request, None, expected, report)
                            self.assertEqual(registry.get(name)["fingerprint"], expected)
                    else:
                        report = inspect_device(device, trust, password_session=session)
                prompted = marker.exists()
        finally:
            thread.join(12)
            listener.close()
        self.assertFalse(thread.is_alive(), "Disposable SSH fixture did not stop")
        self.assertNotIn(DUMMY, repr(report))
        return report, attempts, commands, prompted

    def test_real_openssh_password_login_fixed_identity_probe(self):
        report, attempts, commands, prompted = self.exercise()
        self.assertEqual(report["status"], "CONNECTED")
        self.assertEqual(attempts, ["pi"])
        self.assertEqual(commands, [IDENTITY_COMMAND])
        self.assertTrue(prompted)

    def test_connect_and_save_uses_one_verified_password_attempt(self):
        report, attempts, commands, prompted = self.exercise(enroll=True)
        self.assertEqual(report["status"], "CONNECTED")
        self.assertEqual(attempts, ["pi"])
        self.assertEqual(commands, [IDENTITY_COMMAND])
        self.assertTrue(prompted)

    def test_wrong_password_one_attempt_no_probe(self):
        report, attempts, commands, prompted = self.exercise("wrong")
        self.assertEqual(report["status"], "AUTHENTICATION_REQUIRED")
        self.assertEqual(attempts, ["pi"])
        self.assertEqual(commands, [])
        self.assertTrue(prompted)

    def test_cancel_no_probe(self):
        report, _, commands, prompted = self.exercise("cancel")
        self.assertEqual(report["status"], "AUTHENTICATION_REQUIRED")
        self.assertEqual(commands, [])
        self.assertTrue(prompted)

    def test_mismatched_pin_before_prompt_or_auth(self):
        report, attempts, commands, prompted = self.exercise(mismatch=True)
        self.assertEqual(report["status"], "HOST_IDENTITY_REJECTED")
        self.assertEqual(attempts, [])
        self.assertEqual(commands, [])
        self.assertFalse(prompted)

    def test_real_helper_missing_authenticated_display_rejects(self):
        report, attempts, commands, _ = self.exercise(real_helper=True, accept_empty=True)
        self.assertEqual(report["status"], "AUTHENTICATION_REQUIRED")
        self.assertEqual(attempts, [], "No empty response may reach even an empty-password-accepting server")
        self.assertEqual(commands, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

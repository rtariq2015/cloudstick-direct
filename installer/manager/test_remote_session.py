"""Session argument, identity pinning and permission boundary tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from connection_routes import ConnectionRoutes
from device_registry import Registry, fingerprint
from ssh_connection import Device, ConnectionBlocked
from remote_session import open_session, session_arguments
from test_device_registry import synthetic_key


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.registry = Registry(Path(self.temp.name)/"registry")
        self.key = synthetic_key()
        self.registry.enroll("Test", Device("pi-test.local", "pi", 2222),
                             self.key, fingerprint(self.key))
        self.routes = ConnectionRoutes(self.registry)
        self.routes.register_tailscale("Test","100.64.10.20")
        self.tty_in = patch("remote_session.sys.stdin.isatty",return_value=True)
        self.tty_out = patch("remote_session.sys.stdout.isatty",return_value=True)
        self.tty_in.start()
        self.tty_out.start()
        self.addCleanup(self.tty_in.stop)
        self.addCleanup(self.tty_out.stop)

    def invoke(self, kind="terminal", mode="local", approved=True):
        return open_session(self.routes,"Test",kind,mode=mode,approved=approved)

    def test_terminal_pinned_session(self):
        def run(args,**kwargs):
            self.assertEqual(args[0],"/usr/bin/ssh")
            self.assertIn("-tt",args)
            self.assertNotIn("-T",args)
            self.assertEqual(args[-1],"pi@pi-test.local")
            self.assertIn("StrictHostKeyChecking=yes",args)
            self.assertIn("ForwardAgent=no",args)
            self.assertIn("ClearAllForwardings=yes",args)
            path=Path(next(a.split("=",1)[1] for a in args
                           if a.startswith("UserKnownHostsFile=")))
            self.assertEqual(path.read_text(),"cloudstick-enrolled "+self.key+"\n")
            self.trust=path
            self.assertFalse(kwargs["shell"])
            return Mock(returncode=0)
        with patch("remote_session.subprocess.run",side_effect=run):
            self.assertEqual(self.invoke()["returncode"],0)
        self.assertFalse(self.trust.exists())

    def test_sftp_private_route_and_port(self):
        with patch("remote_session.subprocess.run",return_value=Mock(returncode=0)) as run:
            self.invoke("files","tailscale")
            args=run.call_args.args[0]
            self.assertEqual(args[0],"/usr/bin/sftp")
            self.assertEqual(args[-1],"pi@100.64.10.20")
            self.assertEqual(args[args.index("-P")+1],"2222")
            self.assertNotIn("-T",args)
            self.assertIn("HostKeyAlgorithms=ssh-ed25519",args)

    def test_no_automatic_route(self):
        with patch("remote_session.subprocess.run") as run:
            with self.assertRaises(ConnectionBlocked):
                self.invoke(mode="automatic")
            run.assert_not_called()

    def test_approval_required(self):
        with patch("remote_session.subprocess.run") as run:
            with self.assertRaises(ConnectionBlocked):
                self.invoke(approved=False)
            run.assert_not_called()

    def test_noninteractive_blocked(self):
        with patch("remote_session.sys.stdin.isatty",return_value=False):
            with self.assertRaises(ConnectionBlocked):
                self.invoke()

    def test_root_blocked(self):
        with patch("remote_session.os.geteuid",return_value=0):
            with self.assertRaises(ConnectionBlocked):
                self.invoke()

    def test_untrusted_session_rejected(self):
        with self.assertRaises(ConnectionBlocked):
            session_arguments(Device("pi-test.local"),None,"terminal")

    def test_no_retry_after_failure(self):
        with patch("remote_session.subprocess.run",return_value=Mock(returncode=255)) as run:
            self.assertEqual(self.invoke()["returncode"],255)
            run.assert_called_once()

    def test_invalid_session_type(self):
        with self.assertRaises(ConnectionBlocked):
            self.invoke(kind="arbitrary command")


if __name__=="__main__":
    unittest.main(verbosity=2)

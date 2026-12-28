"""Real key fixtures; no production trust or system file modifications."""
import base64
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from device_trust import (
    TrustBlocked, fingerprint, parse_policy, protected_read, verify_request_policy,
)
from release_auth import canonical
from background_worker import BackgroundPreflight
from operation_store import OperationStore


def key(byte):
    raw = struct.pack(">I", 11) + b"ssh-ed25519" + struct.pack(">I", 32) + bytes([byte])*32
    return "ssh-ed25519 " + base64.b64encode(raw).decode()


class TrustTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(schema=1, publisher_key=key(1), owner_key=key(2),
                         device_fingerprint=fingerprint(key(3)),
                         expected_version="0.5.0~dev1", expected_commit="a"*40)

    def test_valid_policy(self):
        self.assertEqual(parse_policy(canonical(self.data), key(3)), self.data)

    def test_wrong_device(self):
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data), key(4))

    def test_same_signing_roles(self):
        self.data["owner_key"] = self.data["publisher_key"]
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data), key(3))

    def test_invalid_release_commit(self):
        self.data["expected_commit"] = "main"
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data), key(3))

    def test_noncanonical_policy(self):
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data)+b" ", key(3))

    def test_wrong_request_release(self):
        for values in ((key(4),"0.5.0~dev1","a"*40),
                       (key(1),"0.4.0","a"*40),
                       (key(1),"0.5.0~dev1","b"*40)):
            with self.assertRaises(TrustBlocked):
                verify_request_policy(self.data,*values)

    def test_protected_reader(self):
        # Home is used because /tmp is intentionally world-writable.
        with tempfile.TemporaryDirectory(dir=Path.home()) as td:
            path=Path(td)/"policy.json"
            path.write_bytes(canonical(self.data))
            path.chmod(0o600)
            self.assertEqual(protected_read(path,os.geteuid(),8192),canonical(self.data))
            path.chmod(0o666)
            with self.assertRaises(TrustBlocked):
                protected_read(path,os.geteuid(),8192)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path.home()) as td:
            p=Path(td)/"key"
            p.write_text("fixture")
            link=p.with_name("link")
            link.symlink_to(p)
            with self.assertRaises(OSError):
                protected_read(link,os.geteuid(),8192)

    def test_worker_rejects_untrusted_request_before_execution(self):
        with tempfile.TemporaryDirectory() as td:
            store=OperationStore(Path(td)/"ops")
            op=store.create("INSTALL","CORE")
            worker=BackgroundPreflight(store)
            worker.submit(op,"unused",b"fixture",b"signature",key(4),
                          "0.5.0~dev1","a"*40)
            with patch("background_worker.preflight") as probe:
                result=worker.run(op,trust_policy=self.data)
                self.assertEqual(result["state"],"PREFLIGHT_FAILED")
                probe.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)

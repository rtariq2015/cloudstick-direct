#!/usr/bin/env python3
"""Disposable package receiver and transport tests."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import package_receiver as receiver
import package_transfer as transfer

from ssh_connection import Device


class TestPackageTransfer(unittest.TestCase):

    def setUp(self):
        self.temp = (
            tempfile.TemporaryDirectory()
        )

        self.addCleanup(
            self.temp.cleanup
        )

        self.root = Path(
            self.temp.name
        )

        self.directory = (
            self.root / "incoming"
        )

        self.content = (
            b"CloudStick synthetic package"
            * 20000
        )

        self.size = len(self.content)

        self.sha = hashlib.sha256(
            self.content
        ).hexdigest()

    def receive(self, content=None):
        if content is None:
            content = self.content

        return receiver.receive(
            self.directory,
            io.BytesIO(content),
            self.sha,
            self.size,
        )

    def test_complete_transfer(self):
        result = self.receive()

        self.assertEqual(
            result["status"],
            "PACKAGE_RECEIVED",
        )

        self.assertFalse(
            result[
                "installation_authorized"
            ]
        )

        self.assertEqual(
            (
                self.directory
                / (self.sha + ".deb")
            ).read_bytes(),
            self.content,
        )

    def test_duplicate_package(self):
        self.receive()

        result = self.receive()

        self.assertEqual(
            result["status"],
            "PACKAGE_REUSED",
        )

        self.assertEqual(
            len(list(
                self.directory.glob("*.deb")
            )),
            1,
        )

    def test_interrupted_transfer(self):
        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive(
                self.content[:100]
            )

        self.assertEqual(
            list(self.directory.glob("*.deb")),
            [],
        )

        self.assertEqual(
            list(
                self.directory.glob(
                    ".incoming-*"
                )
            ),
            [],
        )

    def test_restart_after_interruption(self):
        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive(b"partial")

        self.assertEqual(
            self.receive()["status"],
            "PACKAGE_RECEIVED",
        )

    def test_modified_package(self):
        content = (
            b"X" + self.content[1:]
        )

        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive(content)

    def test_oversized_transfer(self):
        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive(
                self.content + b"extra"
            )

    def test_duplicate_corruption_rejected(self):
        self.receive()

        path = (
            self.directory
            / (self.sha + ".deb")
        )

        path.chmod(0o600)

        path.write_bytes(
            b"X" + self.content[1:]
        )

        path.chmod(0o400)

        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive()

    def test_unsafe_directory(self):
        self.directory.mkdir(
            mode=0o755
        )

        self.directory.chmod(0o755)

        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive()

    def test_symlink_directory(self):
        target = self.root / "target"

        target.mkdir(mode=0o700)

        self.directory.symlink_to(
            target,
            target_is_directory=True,
        )

        with self.assertRaises(
            receiver.TransferRejected
        ):
            self.receive()

    def test_invalid_checksum(self):
        with self.assertRaises(
            receiver.TransferRejected
        ):
            receiver.validate_request(
                "../bad", self.size
            )

    def test_invalid_size(self):
        for value in (
            0, -1, True,
            receiver.MAX_SIZE + 1
        ):
            with self.subTest(
                value=value
            ):
                with self.assertRaises(
                    receiver.TransferRejected
                ):
                    receiver.validate_request(
                        self.sha, value
                    )

    def test_received_package_read_only(self):
        self.receive()

        path = (
            self.directory
            / (self.sha + ".deb")
        )

        self.assertEqual(
            path.stat().st_mode & 0o777,
            0o400,
        )

    def test_receiver_never_authorizes(self):
        result = self.receive()

        self.assertFalse(
            result[
                "publisher_authenticated"
            ]
        )

        self.assertFalse(
            result["package_executed"]
        )

    def test_invalid_remote_response(self):
        result = self.receive()

        result[
            "installation_authorized"
        ] = True

        with self.assertRaises(
            receiver.TransferRejected
        ):
            transfer.validate_response(
                result,
                self.sha,
                self.size,
            )

    def test_pinned_identity_required(self):
        with self.assertRaises(
            receiver.TransferRejected
        ):
            transfer.transfer_package(
                Device("127.0.0.1"),
                None,
                "unused.deb",
                self.sha,
                self.size,
            )

    def test_explicit_route_required(self):
        with self.assertRaises(
            receiver.TransferRejected
        ):
            transfer.transfer_registered(
                None,
                "fixture",
                "unused.deb",
                self.sha,
                self.size,
                "automatic",
            )

    def test_real_receiver_subprocess(self):
        # Execute receiver code in a disposable
        # subprocess using real binary stdin.
        # No SSH or Raspberry Pi is contacted.

        source = (
            transfer.RECEIVER.read_text()
        )

        source = source.replace(
            "if __name__ == \"__main__\":\n"
            "    main()",
            "",
        )

        source += (
            "\nprint(json.dumps(receive("
            "Path(sys.argv[1]), "
            "sys.stdin.buffer, "
            "sys.argv[2], "
            "int(sys.argv[3]))))\n"
        )

        result = subprocess.run(
            [
                sys.executable,
                "-I", "-B", "-c", source,
                str(self.directory),
                self.sha,
                str(self.size),
            ],
            input=self.content,
            capture_output=True,
            check=True,
            timeout=30,
        )

        report = json.loads(
            result.stdout
        )

        self.assertEqual(
            report["status"],
            "PACKAGE_RECEIVED",
        )

    def test_ssh_transport_arguments(self):
        package = (
            self.root / "fixture.deb"
        )

        package.write_bytes(
            self.content
        )

        package.chmod(0o600)

        receipt = {
            "status": "PACKAGE_RECEIVED",
            "sha256": self.sha,
            "size": self.size,
            "publisher_authenticated": False,
            "installation_authorized": False,
            "package_executed": False,
        }

        fake_result = (
            subprocess.CompletedProcess(
                [],
                0,
                json.dumps(receipt).encode(),
                b"",
            )
        )

        with patch.object(
            transfer.subprocess,
            "run",
            return_value=fake_result,
        ) as run:

            result = (
                transfer.transfer_package(
                    Device("127.0.0.1"),
                    Path(
                        "/tmp/"
                        "cloudstick-trust-fixture/"
                        "known_hosts"
                    ),
                    package,
                    self.sha,
                    self.size,
                )
            )

        arguments = run.call_args.args[0]

        self.assertIn(
            "StrictHostKeyChecking=yes",
            arguments,
        )

        self.assertIn(
            "HostKeyAlias=cloudstick-enrolled",
            arguments,
        )

        self.assertFalse(
            run.call_args.kwargs["shell"]
        )

        self.assertEqual(
            result["status"],
            "PACKAGE_RECEIVED",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

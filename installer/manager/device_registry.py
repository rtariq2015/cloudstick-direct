#!/usr/bin/env python3
"""Persistent verified device registration."""

import base64
import hashlib
import hmac
import os
import re
import sqlite3
import struct
import tempfile

from pathlib import Path
from contextlib import closing

from ssh_connection import Device, inspect_device


class EnrollmentBlocked(RuntimeError):
    pass


def validate_name(name):
    if not isinstance(name, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}", name
    ):
        raise EnrollmentBlocked("Invalid device name")

    return name


def validate_public_key(public_key):
    if (
        not isinstance(public_key, str)
        or len(public_key) > 256
    ):
        raise EnrollmentBlocked("Invalid public key")

    parts = public_key.split()

    if len(parts) != 2 or parts[0] != "ssh-ed25519":
        raise EnrollmentBlocked(
            "An Ed25519 public host key is required"
        )

    try:
        raw = base64.b64decode(
            parts[1], validate=True
        )
    except (ValueError, TypeError) as error:
        raise EnrollmentBlocked(
            "Invalid public key encoding"
        ) from error

    prefix = (
        struct.pack(">I", 11)
        + b"ssh-ed25519"
        + struct.pack(">I", 32)
    )

    if (
        not raw.startswith(prefix)
        or len(raw) != len(prefix) + 32
    ):
        raise EnrollmentBlocked(
            "Malformed Ed25519 public key"
        )

    return "ssh-ed25519 " + base64.b64encode(
        raw
    ).decode("ascii")


def fingerprint(public_key):
    public_key = validate_public_key(public_key)

    raw = base64.b64decode(
        public_key.split()[1]
    )

    return "SHA256:" + base64.b64encode(
        hashlib.sha256(raw).digest()
    ).decode("ascii").rstrip("=")


def inspect_pinned(device, public_key, probe):
    key = validate_public_key(public_key)
    with tempfile.TemporaryDirectory(prefix="cloudstick-trust-", dir="/tmp") as directory:
        path = Path(directory) / "known_hosts"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write("cloudstick-enrolled " + key + "\n")
        return probe(device, known_hosts=path)


class Registry:

    def __init__(self, directory):
        self.directory = Path(directory)

        self.directory.mkdir(
            mode=0o700,
            exist_ok=True,
        )

        info = self.directory.lstat()

        if (
            self.directory.is_symlink()
            or not self.directory.is_dir()
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise EnrollmentBlocked(
                "Registry directory is not private"
            )

        self.path = (
            self.directory / "devices.sqlite3"
        )

        fd = os.open(
            self.path,
            os.O_CREAT
            | os.O_RDWR
            | os.O_NOFOLLOW
            | os.O_NONBLOCK,
            0o600,
        )

        try:
            import stat

            info = os.fstat(fd)

            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.getuid()
                or stat.S_IMODE(info.st_mode)
                != 0o600
                or info.st_nlink != 1
            ):
                raise EnrollmentBlocked(
                    "Unsafe registry database"
                )
        finally:
            os.close(fd)

        with closing(self.connect()) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS devices (
                    name TEXT PRIMARY KEY,
                    host TEXT NOT NULL,
                    username TEXT NOT NULL,
                    port INTEGER NOT NULL,
                    public_key TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    UNIQUE(host, port),
                    UNIQUE(fingerprint)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS device_labels (
                    fingerprint TEXT PRIMARY KEY,
                    label TEXT NOT NULL UNIQUE COLLATE NOCASE
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS connection_preferences (
                    fingerprint TEXT PRIMARY KEY, route TEXT NOT NULL, method TEXT NOT NULL,
                    selected INTEGER NOT NULL
                )
            """)
            db.commit()

    def remember_connection(self, name, expected, route, method):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT fingerprint FROM devices WHERE name=?", (name,)).fetchone() != (expected,):
                raise EnrollmentBlocked("Device changed")
            db.execute("UPDATE connection_preferences SET selected=0 WHERE selected=1")
            db.execute("INSERT OR REPLACE INTO connection_preferences VALUES (?, ?, ?, 1)",
                       (expected, route, method))

    def connection_preferences(self, name=None):
        with closing(self.connect()) as db:
            return db.execute("""
                SELECT name, route, method FROM devices JOIN connection_preferences USING (fingerprint)
                WHERE (name=? OR (? IS NULL AND selected=1))
            """, (name, name)).fetchone()

    def display_labels(self):
        with closing(self.connect()) as db:
            return dict(db.execute("""
                SELECT devices.name, device_labels.label
                FROM devices JOIN device_labels USING (fingerprint)
            """))

    def set_display_label(self, name, expected_fingerprint, label):
        label = label.strip()
        if (not label or len(label) > 64 or not label.isprintable()):
            raise EnrollmentBlocked("Enter a name from 1 to 64 printable characters")
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            record = db.execute("SELECT fingerprint FROM devices WHERE name = ?", (name,)).fetchone()
            if record != (expected_fingerprint,):
                raise EnrollmentBlocked("Device identity changed")
            if db.execute("SELECT 1 FROM devices WHERE name = ? COLLATE NOCASE AND name != ?",
                          (label, name)).fetchone():
                raise EnrollmentBlocked("This display name is already in use")
            try:
                db.execute("""
                    INSERT INTO device_labels VALUES (?, ?)
                    ON CONFLICT(fingerprint) DO UPDATE SET label = excluded.label
                """, (expected_fingerprint, label))
            except sqlite3.IntegrityError as error:
                raise EnrollmentBlocked("This display name is already in use") from error

    def connect(self):
        import stat

        directory = self.directory.lstat()
        info = self.path.lstat()

        if (
            not stat.S_ISDIR(directory.st_mode)
            or directory.st_uid != os.getuid()
            or directory.st_mode & 0o077
            or not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise EnrollmentBlocked(
                "Unsafe registry storage"
            )

        return sqlite3.connect(
            self.path, timeout=5
        )

    def enroll(
        self,
        name,
        device,
        public_key,
        expected_fingerprint,
        *,
        private_address="",
        private_only=False,
    ):
        validate_name(name)

        if not isinstance(device, Device):
            raise EnrollmentBlocked(
                "Invalid device"
            )

        public_key = validate_public_key(
            public_key
        )

        actual = fingerprint(public_key)

        if (
            not isinstance(
                expected_fingerprint, str
            )
            or not re.fullmatch(
                r"SHA256:[A-Za-z0-9+/]{43}",
                expected_fingerprint,
            )
            or not hmac.compare_digest(
                actual, expected_fingerprint
            )
        ):
            raise EnrollmentBlocked(
                "Host fingerprint mismatch"
            )

        if private_only and not private_address:
            raise EnrollmentBlocked("Missing private address")
        if private_address:
            from connection_routes import validate_tailscale_address

            private_address = validate_tailscale_address(private_address)
            if (device.host.lower() == private_address) != private_only:
                raise EnrollmentBlocked("Duplicate connection address")

        try:
            with closing(self.connect()) as db:
                # The Connect and save workflow commits both addresses together.
                if private_address:
                    db.execute("BEGIN IMMEDIATE")
                    if db.execute("""
                        SELECT 1 FROM private_routes JOIN devices USING (name, fingerprint)
                        WHERE private_routes.address = ? AND devices.port = ?
                    """, (private_address, device.port)).fetchone():
                        raise EnrollmentBlocked("Private address already registered")
                db.execute(
                    """
                    INSERT INTO devices
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        device.host,
                        device.username,
                        device.port,
                        public_key,
                        actual,
                    ),
                )
                if private_address:
                    db.execute("INSERT INTO private_routes VALUES (?, ?, ?)",
                               (name, private_address, actual))
                db.commit()

        except sqlite3.IntegrityError as error:
            raise EnrollmentBlocked(
                "Device already registered"
            ) from error

        return self.get(name)

    def get(self, name):
        validate_name(name)

        with closing(self.connect()) as db:
            db.row_factory = sqlite3.Row

            row = db.execute(
                """
                SELECT * FROM devices
                WHERE name = ?
                """,
                (name,),
            ).fetchone()

        if row is None:
            raise EnrollmentBlocked(
                "Device is not registered"
            )

        record = dict(row)

        key = validate_public_key(
            record["public_key"]
        )

        if fingerprint(key) != record["fingerprint"]:
            raise EnrollmentBlocked(
                "Registry identity integrity failure"
            )

        Device(
            record["host"],
            record["username"],
            record["port"],
        )

        return record

    def names(self):
        with closing(self.connect()) as db:
            return [
                row[0]
                for row in db.execute(
                    "SELECT name FROM devices "
                    "ORDER BY name"
                )
            ]

    def inspect(self, name):
        return self.inspect_with_endpoint(
            name, inspect_device
        )

    def compatibility(self, name):
        from compatibility import inspect_remote

        return self.inspect_with_endpoint(
            name, inspect_remote
        )

    def monitor(self, name):
        from system_monitor import inspect_remote

        return self.inspect_with_endpoint(
            name, inspect_remote
        )

    def inspect_with_endpoint(
        self, name, probe, endpoint=None
    ):
        record = self.get(name)

        device = Device(
            record["host"],
            record["username"],
            record["port"],
        )

        if endpoint is not None:
            if (
                not isinstance(endpoint, Device)
                or endpoint.username != device.username
                or endpoint.port != device.port
            ):
                raise EnrollmentBlocked(
                    "Invalid alternate endpoint"
                )

            device = endpoint

        return inspect_pinned(device, record["public_key"], probe)

#!/usr/bin/env python3
"""Persistent operation and diagnostic event storage.

Storage only: does not execute system commands,
perform repairs, or authorize installation.
"""

import os
import re
import stat
import sqlite3
import uuid

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from diagnostics import (
    DIAGNOSTIC_EVENTS,
    diagnostic_event,
)


class OperationBlocked(RuntimeError):
    pass


OPERATIONS = {
    "INSTALL",
    "UPDATE",
    "MAINTENANCE",
    "REPAIR",
    "ROLLBACK",
}

COMPONENTS = {
    "CORE",
    "DEPENDENCIES",
    "USB",
    "WEBSITE",
    "FILEN",
    "TAILSCALE",
    "BOOT",
    "SYSTEM",
}

EVENT_CODES = {
    "OPERATION_CREATED",
    "OPERATION_STARTED",
    "STAGE_STARTED",
    "STAGE_VERIFIED",
    "STAGE_FAILED",
    "RECOVERY_REQUIRED",
    "RETRY_RESERVED",
    "OPERATION_VERIFIED",
    "OPERATION_COMPLETED",
    "OPERATION_FAILED",
    "REPAIR_BLOCKED",
    "REPAIR_STARTED",
    "REPAIR_VERIFIED",
    "REPAIR_FAILED",
    "RECOVERY_CONTINUED",
} | DIAGNOSTIC_EVENTS

TRANSITIONS = {
    "QUEUED": {"RUNNING", "FAILED"},
    "RUNNING": {
        "RECOVERY_REQUIRED",
        "VERIFIED",
        "FAILED",
    },
    "RECOVERY_REQUIRED": {
        "FAILED",
    },
    "VERIFIED": {"COMPLETED", "FAILED"},
    "COMPLETED": set(),
    "FAILED": set(),
}

STATE_EVENTS = {
    "RUNNING": "OPERATION_STARTED",
    "RECOVERY_REQUIRED": "RECOVERY_REQUIRED",
    "VERIFIED": "OPERATION_VERIFIED",
    "COMPLETED": "OPERATION_COMPLETED",
    "FAILED": "OPERATION_FAILED",
}

MAX_RETRIES = 2


def timestamp():
    return datetime.now(
        timezone.utc
    ).isoformat(timespec="milliseconds")


class OperationStore:

    def __init__(self, directory):
        self.directory = Path(directory)

        self.directory.mkdir(
            mode=0o700,
            exist_ok=True,
        )

        self.path = (
            self.directory / "operations.sqlite3"
        )

        self.check_directory()

        fd = os.open(
            self.path,
            os.O_RDWR
            | os.O_CREAT
            | os.O_NOFOLLOW
            | os.O_NONBLOCK,
            0o600,
        )

        try:
            self.check_metadata(os.fstat(fd))
        finally:
            os.close(fd)

        with self.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS operations (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    component TEXT NOT NULL,
                    state TEXT NOT NULL,
                    retries INTEGER NOT NULL DEFAULT 0,
                    created TEXT NOT NULL,
                    updated TEXT NOT NULL
                )
            """)

            db.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                    single_active_operation
                ON operations ((1))
                WHERE state NOT IN (
                    'COMPLETED', 'FAILED'
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY
                        AUTOINCREMENT,
                    operation_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    component TEXT NOT NULL,
                    code TEXT NOT NULL,
                    FOREIGN KEY(operation_id)
                        REFERENCES operations(id)
                )
            """)

    def check_directory(self):
        info = self.directory.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            raise OperationBlocked(
                "Operation directory is not private"
            )

    @staticmethod
    def check_metadata(info):
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise OperationBlocked(
                "Unsafe operation database"
            )

    @contextmanager
    def transaction(self):
        self.check_directory()
        self.check_metadata(self.path.lstat())

        db = sqlite3.connect(
            self.path,
            timeout=5,
            isolation_level=None,
        )

        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")

            yield db

            db.execute("COMMIT")

        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

        finally:
            db.close()

    @staticmethod
    def validate_id(operation_id):
        if (
            not isinstance(operation_id, str)
            or not re.fullmatch(
                r"[a-f0-9]{32}", operation_id
            )
        ):
            raise OperationBlocked(
                "Invalid operation identity"
            )

    def event(
        self,
        db,
        operation_id,
        component,
        code,
    ):
        if component not in COMPONENTS:
            raise OperationBlocked(
                "Unknown diagnostic component"
            )

        if code not in EVENT_CODES:
            raise OperationBlocked(
                "Unknown diagnostic event"
            )

        db.execute(
            """
            INSERT INTO events (
                operation_id,
                timestamp,
                component,
                code
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                operation_id,
                timestamp(),
                component,
                code,
            ),
        )

    def create(self, kind, component):
        if kind not in OPERATIONS:
            raise OperationBlocked(
                "Unsupported operation"
            )

        if component not in COMPONENTS:
            raise OperationBlocked(
                "Unsupported component"
            )

        operation_id = uuid.uuid4().hex
        now = timestamp()

        try:
            with self.transaction() as db:
                db.execute(
                    """
                    INSERT INTO operations
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        operation_id,
                        kind,
                        component,
                        "QUEUED",
                        0,
                        now,
                        now,
                    ),
                )

                self.event(
                    db,
                    operation_id,
                    component,
                    "OPERATION_CREATED",
                )

        except sqlite3.IntegrityError as error:
            raise OperationBlocked(
                "Another operation is active"
            ) from error

        return operation_id

    def read(self, db, operation_id):
        self.validate_id(operation_id)

        row = db.execute(
            "SELECT * FROM operations WHERE id=?",
            (operation_id,),
        ).fetchone()

        if row is None:
            raise OperationBlocked(
                "Operation not found"
            )

        return dict(row)

    def get(self, operation_id):
        with self.transaction() as db:
            return self.read(db, operation_id)

    def transition(
        self,
        operation_id,
        next_state,
    ):
        with self.transaction() as db:
            record = self.read(
                db, operation_id
            )

            allowed = TRANSITIONS[
                record["state"]
            ]

            if next_state not in allowed:
                raise OperationBlocked(
                    "Unsafe operation transition"
                )

            db.execute(
                """
                UPDATE operations
                SET state=?, updated=?
                WHERE id=?
                """,
                (
                    next_state,
                    timestamp(),
                    operation_id,
                ),
            )

            self.event(
                db,
                operation_id,
                record["component"],
                STATE_EVENTS[next_state],
            )

        return self.get(operation_id)

    def record_stage(
        self,
        operation_id,
        component,
        code,
    ):
        if code not in {
            "STAGE_STARTED",
            "STAGE_VERIFIED",
            "STAGE_FAILED",
        }:
            raise OperationBlocked(
                "Invalid stage event"
            )

        with self.transaction() as db:
            record = self.read(
                db, operation_id
            )

            if record["state"] != "RUNNING":
                raise OperationBlocked(
                    "Operation is not running"
                )

            self.event(
                db,
                operation_id,
                component,
                code,
            )

    def fail_stage(
        self,
        operation_id,
        component,
        reason,
    ):
        code = diagnostic_event(reason)

        with self.transaction() as db:
            record = self.read(
                db, operation_id
            )

            if record["state"] != "RUNNING":
                raise OperationBlocked(
                    "Operation is not running"
                )

            self.event(
                db,
                operation_id,
                component,
                "STAGE_FAILED",
            )

            self.event(
                db,
                operation_id,
                component,
                code,
            )

            db.execute(
                """
                UPDATE operations
                SET state=?, updated=?
                WHERE id=?
                """,
                (
                    "RECOVERY_REQUIRED",
                    timestamp(),
                    operation_id,
                ),
            )

            self.event(
                db,
                operation_id,
                record["component"],
                "RECOVERY_REQUIRED",
            )

        return self.get(operation_id)

    def record_recovery(
        self,
        operation_id,
        component,
        code,
    ):
        if code not in {
            "REPAIR_BLOCKED",
            "REPAIR_STARTED",
            "REPAIR_VERIFIED",
            "REPAIR_FAILED",
        }:
            raise OperationBlocked(
                "Invalid recovery event"
            )

        with self.transaction() as db:
            record = self.read(
                db, operation_id
            )

            if (
                record["state"]
                != "RECOVERY_REQUIRED"
            ):
                raise OperationBlocked(
                    "Recovery state required"
                )

            self.event(
                db,
                operation_id,
                component,
                code,
            )

    def reserve_retry(self, operation_id):
        with self.transaction() as db:
            record = self.read(
                db, operation_id
            )

            if (
                record["state"]
                != "RECOVERY_REQUIRED"
            ):
                raise OperationBlocked(
                    "Recovery review required"
                )

            if record["retries"] >= MAX_RETRIES:
                raise OperationBlocked(
                    "Retry limit exhausted"
                )

            db.execute(
                """
                UPDATE operations
                SET retries=retries+1,
                    updated=?
                WHERE id=?
                """,
                (
                    timestamp(),
                    operation_id,
                ),
            )

            self.event(
                db,
                operation_id,
                record["component"],
                "RETRY_RESERVED",
            )

        return self.get(operation_id)

    def history(self, operation_id):
        with self.transaction() as db:
            self.read(db, operation_id)

            return [
                dict(row)
                for row in db.execute(
                    """
                    SELECT * FROM events
                    WHERE operation_id=?
                    ORDER BY sequence
                    """,
                    (operation_id,),
                )
            ]

    def active(self):
        with self.transaction() as db:
            row = db.execute("""
                SELECT * FROM operations
                WHERE state NOT IN (
                    'COMPLETED', 'FAILED'
                )
            """).fetchone()

            return dict(row) if row else None

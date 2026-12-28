#!/usr/bin/env python3
"""Durable installation checkpoint tracking candidate."""

import argparse
import json
import os
import stat
import tempfile
from pathlib import Path

STAGES = (
    "dependencies",
    "usb_boot",
    "prepare",
    "commission",
    "tailscale",
    "filen",
    "diagnostics",
)

STATES = (
    "IN_PROGRESS",
    "COMPLETED",
    "FAILED",
    "REVIEW_REQUIRED",
)


class RecoveryBlocked(RuntimeError):
    pass


def validate_record(record):
    if not isinstance(record, dict):
        raise RecoveryBlocked("Invalid recovery record")

    if set(record) != {"version", "stage", "state"}:
        raise RecoveryBlocked("Unexpected recovery fields")

    if type(record["version"]) is not int:
        raise RecoveryBlocked("Invalid record version")

    if record["version"] != 1:
        raise RecoveryBlocked("Unknown recovery version")

    if record["stage"] not in STAGES:
        raise RecoveryBlocked("Unknown installation stage")

    if record["state"] not in STATES:
        raise RecoveryBlocked("Unknown installation state")

    return record


def check_directory(directory):
    info = directory.lstat()

    if not stat.S_ISDIR(info.st_mode):
        raise RecoveryBlocked("Invalid recovery directory")

    if info.st_uid != os.geteuid():
        raise RecoveryBlocked("Unexpected directory owner")

    if stat.S_IMODE(info.st_mode) != 0o700:
        raise RecoveryBlocked("Unsafe directory permissions")


def save_checkpoint(directory, stage, state):
    directory = Path(directory)
    check_directory(directory)

    record = validate_record({
        "version": 1,
        "stage": stage,
        "state": state,
    })

    fd, temporary = tempfile.mkstemp(
        prefix=".checkpoint-",
        dir=directory,
    )

    try:
        with os.fdopen(fd, "w") as handle:
            os.fchmod(handle.fileno(), 0o600)
            json.dump(record, handle)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(
            temporary,
            directory / "checkpoint.json",
        )

        fd = os.open(
            directory,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
        )

        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)

    return record


def load_checkpoint(directory):
    directory = Path(directory)
    check_directory(directory)

    path = directory / "checkpoint.json"

    try:
        fd = os.open(
            path,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
        )
    except FileNotFoundError:
        return None

    with os.fdopen(fd, "r") as handle:
        info = os.fstat(handle.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600
            or info.st_size > 4096
        ):
            raise RecoveryBlocked("Unsafe recovery file")

        return validate_record(json.load(handle))


def recovery_status(record):
    if record is None:
        return "NO_CHECKPOINT"

    validate_record(record)

    if record["state"] == "COMPLETED":
        return "VERIFY_BEFORE_CONTINUING"

    return "STOP_FOR_REVIEW"


def self_test():
    with tempfile.TemporaryDirectory() as td:
        directory = Path(td)

        assert load_checkpoint(directory) is None
        print("PASS: Fresh installation detection")

        save_checkpoint(
            directory,
            "dependencies",
            "IN_PROGRESS",
        )

        record = load_checkpoint(directory)

        assert record["stage"] == "dependencies"
        assert recovery_status(record) == "STOP_FOR_REVIEW"

        print("PASS: Interrupted installation detected")

        save_checkpoint(
            directory,
            "dependencies",
            "COMPLETED",
        )

        assert recovery_status(
            load_checkpoint(directory)
        ) == "VERIFY_BEFORE_CONTINUING"

        print("PASS: Completed checkpoint retained")

        save_checkpoint(
            directory,
            "prepare",
            "FAILED",
        )

        assert recovery_status(
            load_checkpoint(directory)
        ) == "STOP_FOR_REVIEW"

        print("PASS: Failed installation blocks continuation")

        try:
            save_checkpoint(
                directory,
                "unknown-stage",
                "IN_PROGRESS",
            )
        except RecoveryBlocked:
            print("PASS: Invalid stage rejected")
        else:
            raise RuntimeError("Invalid stage accepted")

        path = directory / "checkpoint.json"

        assert stat.S_IMODE(
            path.stat().st_mode
        ) == 0o600

        print("PASS: Private checkpoint permissions")

        path.unlink()
        path.symlink_to("/etc/passwd")

        try:
            load_checkpoint(directory)
        except OSError:
            print("PASS: Symbolic link rejected")
        else:
            raise RuntimeError("Unsafe link accepted")

    print("SUCCESS: Recovery checkpoint tests")
    print("Only disposable test files were created")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("self-test",),
    )

    parser.parse_args()
    self_test()


if __name__ == "__main__":
    main()

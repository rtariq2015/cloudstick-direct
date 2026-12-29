import os

import hashlib
import runpy
import json
import shutil
import stat
import subprocess
from pathlib import Path

ROOT = Path("/opt/cloudstick-storage")
LIVE = Path("/piusb.img")
GIB = 1024**3

EXPECTED = {
    "storage_core.py":
        "1828e95f68473ed22e01324872f7f7136af616379f12a60425e745b5dbb6fd88",
    "CloudStick_Storage_Stage04.py":
        "a50e51f0b9384c49c51e7b32c044a75dcafab00f1cc5357bfbe8a376af6d54b6",
    "CloudStick_Storage_Stage07.py":
        "21bf1c77b078e2ba50958b3f5481b6e70ae9887ebbd8d7141b093f9b6889a8b7",
    "CloudStick_Storage_Stage09.py":
        "e96ec08ca36af82c99caa0bb4c156fb8df851d6b6229366b6b08514a5d8e63ff"
}

def verify_components():
    for name, expected in EXPECTED.items():
        p = ROOT / name
        s = p.lstat()

        if not (
            stat.S_ISREG(s.st_mode)
            and s.st_uid == 0
            and s.st_nlink == 1
            and not s.st_mode & 0o022
        ):
            raise RuntimeError("Unsafe component: " + name)

        if hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Checksum mismatch: " + name)

def service_status(unit):
    try:
        r = subprocess.run(
            ['/usr/bin/systemctl', "is-active", unit],
            capture_output=True,
            text=True,
            timeout=10
        )
        return r.stdout.strip() or "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"

def audit():
    verify_components()

    core = runpy.run_path(str(ROOT / "storage_core.py"))
    data = core["audit"]()

    controllers = list(Path("/sys/class/udc").glob("*/state"))

    units = (
        "cloudstick-gadget.service",
        "cloudstick-direct-ui.service",
        "cloudstick-direct-refresh.timer",
        "cloudstick-maintenance.socket",
        "cloudstick-guardian.timer",
        "cloudstick-clock.timer",
        "tailscaled.service"
    )

    return {
        "version": "8.3.4-coordinator-preview",
        "component_integrity": True,
        "current_capacity_gib": LIVE.stat().st_size / GIB,
        "available_sd_gib": round(
            shutil.disk_usage("/").free / GIB, 2
        ),
        "usb_host_detached": bool(controllers) and all(
            p.read_text().strip() == "not attached"
            for p in controllers
        ),
        "services": {
            unit: service_status(unit)
            for unit in units
        },
        "capacity_plans": data["plans"],
        "production_operations_enabled": False
    }


TRANSACTIONS = Path("/var/lib/cloudstick-storage")

def write_transaction(folder, record):
    import tempfile

    folder = Path(folder)

    info = folder.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
        or folder.resolve() != folder
    ):
        raise RuntimeError("Unsafe transaction directory")

    fd, temporary = tempfile.mkstemp(
        prefix=".transaction-", dir=folder
    )

    try:
        with os.fdopen(fd, "w") as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump(record, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())

        os.replace(
            temporary,
            folder / "transaction.json"
        )

        directory = os.open(
            folder, os.O_RDONLY | os.O_DIRECTORY
        )

        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def transaction_status(folder=TRANSACTIONS):
    path = Path(folder) / "transaction.json"

    if not os.path.lexists(path):
        return {"state": "IDLE", "recovery_required": False}

    try:
        info = path.lstat()

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or info.st_size > 65536
        ):
            raise ValueError("Unsafe journal")

        record = json.loads(path.read_text())

        state = record["state"]

        if state not in (
            "PREPARING",
            "OFFLINE",
            "BACKUP_VERIFIED",
            "RESTORE_VERIFIED",
            "SWITCH_INTENT",
            "RESTORING_SERVICES",
            "COMPLETED",
            "FAILED"
        ):
            raise ValueError("Unknown transaction state")

        return {
            "state": state,
            "recovery_required": state != "COMPLETED"
        }

    except (OSError, ValueError, KeyError, TypeError):
        return {
            "state": "UNKNOWN",
            "recovery_required": True
        }


TRANSITIONS = {
    "IDLE": {"PREPARING"},
    "PREPARING": {"OFFLINE", "FAILED"},
    "OFFLINE": {
        "BACKUP_VERIFIED",
        "RESTORE_VERIFIED",
        "FAILED"
    },
    "BACKUP_VERIFIED": {
        "RESTORING_SERVICES", "FAILED"
    },
    "RESTORE_VERIFIED": {
        "SWITCH_INTENT", "FAILED"
    },
    "SWITCH_INTENT": {
        "RESTORING_SERVICES", "FAILED"
    },
    "RESTORING_SERVICES": {
        "COMPLETED", "FAILED"
    },
    "COMPLETED": {"PREPARING"},
    "FAILED": set(),
    "UNKNOWN": set()
}

def transition(folder, target):
    current = transaction_status(folder)["state"]

    if target not in TRANSITIONS.get(current, set()):
        raise RuntimeError(
            "Unsafe transaction transition: "
            + current + " -> " + target
        )

    write_transaction(folder, {"state": target})

    return transaction_status(folder)

def require_idle(folder):
    status = transaction_status(folder)

    if status["state"] not in ("IDLE", "COMPLETED"):
        raise RuntimeError(
            "Unfinished operation requires recovery"
        )

    return True


from contextlib import contextmanager
import fcntl

@contextmanager
def operation_lock(folder):
    folder = Path(folder)
    info = folder.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
        or folder.resolve() != folder
    ):
        raise RuntimeError("Unsafe operation directory")

    path = folder / "operation.lock"

    fd = os.open(
        path,
        os.O_RDWR | os.O_CREAT |
        os.O_NOFOLLOW | os.O_CLOEXEC,
        0o600
    )

    try:
        info = os.fstat(fd)

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
        ):
            raise RuntimeError("Unsafe operation lock")

        try:
            fcntl.flock(
                fd, fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            raise RuntimeError(
                "Another storage operation is running"
            ) from None

        # Check under the operation lock, including after Guardian exits.
        try:
            os.lstat('/run/cloudstick-radio-shutdown')
        except FileNotFoundError:
            pass
        else:
            raise RuntimeError('Storage unavailable during shutdown')
        yield

    finally:
        os.close(fd)


@contextmanager
def maintenance_admission(folder):
    if os.geteuid() != 0:
        raise RuntimeError("Root authorization required")

    verify_components()

    import runpy

    safety = runpy.run_path(
        str(ROOT / "CloudStick_Storage_Stage04.py")
    )

    with operation_lock(folder):
        require_idle(folder)

        with safety["existing_locks"]() as checkpoint:
            checkpoint()

            if os.path.lexists(
                "/var/lib/cloudstick-desktop/paused"
            ):
                raise RuntimeError(
                    "Desktop maintenance already active"
                )

            controllers = list(
                Path("/sys/class/udc").glob("*/state")
            )

            if not controllers or not all(
                p.read_text().strip() == "not attached"
                for p in controllers
            ):
                raise RuntimeError(
                    "USB host is not safely disconnected"
                )

            checkpoint()
            yield checkpoint
            checkpoint()


def verify_services_restored():
    import urllib.request
    import urllib.error

    required = (
        "cloudstick-gadget.service",
        "cloudstick-direct-ui.service",
        "cloudstick-maintenance.socket",
        "cloudstick-direct-refresh.timer",
        "cloudstick-guardian.timer",
        "cloudstick-clock.timer",
        "tailscaled.service"
    )

    results = {}

    for unit in required:
        results[unit] = service_status(unit) == "active"

    def http_status(port):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )

        try:
            with opener.open(
                f"http://127.0.0.1:{port}/",
                timeout=10
            ) as response:
                return response.status
        except urllib.error.HTTPError as e:
            with e:
                return e.code
        except OSError:
            return 0

    results["protected_website"] = http_status(8091) == 401
    results["local_administration"] = http_status(8092) == 200

    mount = subprocess.run(
        ['/usr/bin/findmnt', "-rn", "-M", "/mnt/cloudstick_ro",
         "-o", "SOURCE,FSTYPE,OPTIONS"],
        capture_output=True,
        text=True,
        timeout=10
    )

    fields = mount.stdout.strip().split()

    mounted_correctly = (
        mount.returncode == 0
        and len(fields) == 3
        and fields[1] == "vfat"
        and "ro" in fields[2].split(",")
    )

    if mounted_correctly:
        loop = subprocess.run(
            ['/usr/sbin/losetup', "-n", "-O", "BACK-FILE", fields[0]],
            capture_output=True,
            text=True,
            timeout=10
        )

        mounted_correctly = (
            loop.returncode == 0
            and loop.stdout.strip() == str(LIVE)
        )

    results["usb_read_only_mount"] = mounted_correctly

    return {
        "verified": all(results.values()),
        "checks": results,
        "usb_capacity_gib": LIVE.stat().st_size / GIB
    }

if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))

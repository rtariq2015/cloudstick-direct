"""Opt-in Guardian companion. Never trust per-user Guardian state as root."""

import contextlib
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path("/var/lib/cloudstick-radio")
WLAN = Path("/sys/class/net/wlan0")
DRIVER = Path("/sys/bus/sdio/drivers/brcmfmac")
BUS = Path("/sys/bus/sdio/devices")
LOCKS = (
    Path("/run/cloudstick-backup.lock"),
    Path("/var/cloudstick/software-install.lock"),
    Path("/var/lib/cloudstick-storage/operation.lock"),
)
CTL = "/usr/bin/systemctl"
NM = "/usr/bin/nmcli"
DEVICE = re.compile(r"mmc[0-9]+:[0-9a-f]{4}:1")
FAULT = re.compile(
    r"\bbrcmfmac\b.*(?:brcmf_sdio_bus_rxctl: resumed on timeout|"
    r"brcmf_fil_cmd_data:.*(?:-110\b|timed out)|Firmware has halted)",
    re.IGNORECASE,
)


def command(*args):
    return subprocess.run(
        args,
        check=True,
        timeout=7,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ).stdout.strip()


def durable(path, data):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream)
            stream.flush()
            os.fsync(fd)
        os.replace(name, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(name).unlink(missing_ok=True)


def read(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}


def latest_fault(log, now):
    latest = 0
    for row in log.splitlines():
        entry = json.loads(row)
        stamp = int(entry["__MONOTONIC_TIMESTAMP"])
        if 0 <= now * 1_000_000 - stamp <= 100_000_000 and FAULT.search(
            str(entry.get("MESSAGE", ""))
        ):
            latest = max(latest, stamp)
    return latest


def target():
    dev = (WLAN / "device").resolve(strict=True)
    if (
        not DEVICE.fullmatch(dev.name)
        or (BUS / dev.name).resolve(strict=True) != dev
        or (dev / "driver").resolve(strict=True) != DRIVER.resolve(strict=True)
        or [x.name for x in DRIVER.iterdir() if DEVICE.fullmatch(x.name)] != [dev.name]
        or {x.name for x in (dev / "net").iterdir()} != {"wlan0"}
    ):
        raise ValueError("Unsupported Wi-Fi device")
    return dev.name


def disconnected():
    if (WLAN / "carrier").read_text().strip() != "0":
        return False
    if not int((WLAN / "flags").read_text(), 16) & 1:
        return False
    if command(NM, "radio", "wifi") != "enabled":
        return False
    fields = command(
        NM, "-g", "GENERAL.STATE,GENERAL.AUTOCONNECT", "device", "show", "wlan0"
    )
    return (
        len(fields.splitlines()) == 2
        and fields.splitlines()[0].startswith("30 ")
        and fields.splitlines()[1] == "yes"
    )


GATE = Path("/run/cloudstick-radio-admission.lock")
SHUTDOWN = Path("/run/cloudstick-radio-shutdown")
CONDITION = "/usr/bin/flock --shared --timeout 80 /run/cloudstick-radio-admission.lock /usr/bin/test ! -e /run/cloudstick-radio-shutdown"
DROPIN = "[Service]\nExecCondition=+" + CONDITION + "\n"
PARTICIPANTS = (
    "cloudstick-guardian",
    "cloudstick-direct-refresh",
    "cloudstick-sd-finalize",
    "cloudstick-filen-usb",
    "cloudstick-gadget",
    "apt-daily",
    "apt-daily-upgrade",
    "packagekit",
    "cloudstick-maintenance",
)
PACKAGE_LOCKS = (Path("/var/lib/dpkg/lock-frontend"), Path("/var/lib/dpkg/lock"))
TRANSACTIONS = Path("/var/lib/cloudstick-storage")
COORDINATOR = Path("/opt/cloudstick-storage/coordinator.py")
GUARDED_FILES = {
    "/opt/cloudstick-storage/CloudStick_Storage_Stage04.py": "a50e51f0b9384c49c51e7b32c044a75dcafab00f1cc5357bfbe8a376af6d54b6",
    "/opt/cloudstick-storage/CloudStick_Storage_Stage07.py": "21bf1c77b078e2ba50958b3f5481b6e70ae9887ebbd8d7141b093f9b6889a8b7",
    "/opt/cloudstick-storage/CloudStick_Storage_Stage09.py": "e96ec08ca36af82c99caa0bb4c156fb8df851d6b6229366b6b08514a5d8e63ff",
    "/opt/cloudstick-storage/coordinator.py": "1b1342a0962e18f09d4758ed2fe219b6f6e710a87f16fa62be755e0bf83e6173",
    "/opt/cloudstick-storage/backup-release-v1/backup_executor_pins.json": "3c16772d799264111ed88ea1bdfa6df5c236d2db978e41bc2c1b7172e92034b4",
    "/opt/cloudstick-storage/restore-release-v1/pins.json": "6debbf636ccf2511e57198fbd99f7c0b463f66e504c179363f3034b51ad78c62",
    "/usr/local/sbin/cloudstick-direct-refresh": "786a4ca80cde4ee78d1d5ed9dad530821c8ae9af934250a113d249982d411767",
}
COORD_HASH = GUARDED_FILES[str(COORDINATOR)]
IMAGE = Path("/piusb.img")


def effective_guard(unit):
    # Typed argv boundaries and execution flags matter. A rendered command
    # string cannot distinguish ignored exit status or a single joined argument.
    encoded = re.sub(r"[^a-zA-Z0-9]", lambda m: f"_{ord(m[0]):02x}", unit)
    prop = json.loads(
        command(
            "/usr/bin/busctl",
            "--system",
            "--json=short",
            "get-property",
            "org.freedesktop.systemd1",
            "/org/freedesktop/systemd1/unit/" + encoded,
            "org.freedesktop.systemd1.Service",
            "ExecConditionEx",
        )
    )
    if prop.get("type") != "a(sasasttttuii)" or not isinstance(prop.get("data"), list):
        return False
    expected = ["/usr/bin/flock", CONDITION.split(), ["privileged"]]
    return any(
        isinstance(row, list) and len(row) == 10 and row[:3] == expected
        for row in prop["data"]
    )


def guarded_bundle():
    for name, digest in GUARDED_FILES.items():
        path = Path(name)
        st = path.lstat()
        if (
            not stat.S_ISREG(st.st_mode)
            or st.st_uid
            or st.st_mode & 0o022
            or path.resolve(strict=True) != path
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            return False
    return True


def services_guarded():
    for participant in PARTICIPANTS:
        unit = participant + ".service"
        path = Path("/etc/systemd/system") / (unit + ".d") / "90-radio.conf"
        props = command(
            CTL,
            "show",
            "-p",
            "LoadState,NeedDaemonReload,DropInPaths,ActiveState",
            unit,
        )
        fields = dict(line.split("=", 1) for line in props.splitlines())
        if fields["LoadState"] == "not-found":
            if participant in (
                "packagekit",
                "cloudstick-maintenance",
                "cloudstick-sd-finalize",
            ):
                continue
            return False
        if (
            fields["LoadState"] != "loaded"
            or fields["NeedDaemonReload"] != "no"
            or str(path) not in fields["DropInPaths"].split()
            or not effective_guard(unit)
            or path.read_text() != DROPIN
        ):
            return False
        allowed = (
            ("inactive", "active")
            if participant in ("cloudstick-filen-usb", "cloudstick-gadget")
            else ("inactive",)
        )
        if fields["ActiveState"] not in allowed:
            return False
    return True


def storage_idle():
    # Execute only the exact pinned, self-contained coordinator in isolated Python.
    code = COORDINATOR.read_bytes()
    if hashlib.sha256(code).hexdigest() != COORD_HASH:
        return False
    if os.path.lexists("/var/lib/cloudstick-desktop/paused"):
        return False
    namespace = {"__name__": "radio_storage_check", "__file__": str(COORDINATOR)}
    exec(compile(code, str(COORDINATOR), "exec"), namespace)
    namespace["require_idle"](TRANSACTIONS)
    return image_matches()


def image_matches():
    info = IMAGE.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid
        or info.st_nlink != 1
        or info.st_mode & 0o022
    ):
        return False
    mount = command(
        "/usr/bin/findmnt",
        "-rn",
        "-M",
        "/mnt/cloudstick_ro",
        "-t",
        "vfat",
        "-o",
        "SOURCE,FSROOT,OPTIONS",
    )
    parts = mount.split()
    if (
        len(parts) != 3
        or not re.fullmatch(r"/dev/loop[0-9]+", parts[0])
        or parts[1] != "/"
    ):
        return False
    if "ro" not in parts[2].split(",") or "rw" in parts[2].split(","):
        return False
    backing = command(
        "/usr/sbin/losetup",
        "--list",
        "--noheadings",
        "--raw",
        "--output",
        "BACK-MAJ:MIN,BACK-INO,RO,OFFSET,SIZELIMIT",
        parts[0],
    )
    return backing.split() == [
        f"{os.major(info.st_dev)}:{os.minor(info.st_dev)}",
        str(info.st_ino),
        "1",
        "0",
        "0",
    ]


@contextlib.contextmanager
def admission():
    with exclusive((GATE, *LOCKS)), contextlib.ExitStack() as stack:
        if os.path.lexists(SHUTDOWN):
            raise RuntimeError("Shutdown already reserved")
        # dpkg uses POSIX record locks, not flock. Never create or remove its locks.
        for path in PACKAGE_LOCKS:
            fd = os.open(path, os.O_NOFOLLOW | os.O_RDWR)
            stack.callback(os.close, fd)
            st = os.fstat(fd)
            if (
                st.st_uid
                or st.st_nlink != 1
                or not stat.S_ISREG(st.st_mode)
                or st.st_mode & 0o022
            ):
                raise ValueError("Unsafe package lock")
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not guarded_bundle() or not services_guarded() or not storage_idle():
            raise RuntimeError("Service or storage admission denied")
        yield


def inactive(unit):
    return command(CTL, "show", "-p", "ActiveState", "--value", unit) == "inactive"


def safe(action):
    devices = list(Path("/sys/class/udc").glob("*/state"))
    if len(devices) != 1 or devices[0].read_text().strip() != "not attached":
        return False
    if not image_matches():
        return False
    if action == "reboot":
        return (
            inactive("cloudstick-filen-usb.service")
            and inactive("cloudstick-gadget.service")
            and not Path("/sys/module/g_mass_storage").exists()
        )
    return True


@contextlib.contextmanager
def exclusive(paths):
    with contextlib.ExitStack() as stack:
        for path in paths:
            if path.parent.resolve(strict=True) != path.parent:
                raise ValueError("Unexpected lock directory")
            folder = path.parent.stat()
            if folder.st_uid or folder.st_mode & 0o022:
                raise ValueError("Unsafe lock directory")
            fd = os.open(path, os.O_NOFOLLOW | os.O_RDWR | os.O_CREAT, 0o600)
            stack.callback(os.close, fd)
            info = os.fstat(fd)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_uid
                or info.st_mode & 0o022
            ):
                raise ValueError("Unsafe lock")
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def restore(root):
    pending = root / "pending"
    record = read(pending)
    name = record.get("device")
    if not name:
        return
    if not DEVICE.fullmatch(name):
        raise ValueError("Invalid SDIO binding")
    if record.get("boot") != boot_id():
        raise ValueError("Stale binding requires inspection")
    dev = BUS / name
    if not (dev / "driver").exists():
        attempts = record.get("attempts")
        if type(attempts) is not int or not 0 <= attempts < 2:
            raise RuntimeError("Binding quarantined. Manual inspection required.")
        durable(pending, {**record, "attempts": attempts + 1})
        (DRIVER / "bind").write_text(name)
    if (dev / "driver").resolve(strict=True) != DRIVER.resolve(strict=True):
        raise ValueError("Unexpected driver")
    if target() != name:
        raise ValueError("Rebound interface identity unconfirmed")
    pending.unlink()


def reset(root, name):
    if target() != name:
        raise ValueError("Device changed")
    if os.path.lexists(root / "pending"):
        raise RuntimeError("Previous recovery unresolved")
    durable(root / "pending", {"device": name, "boot": boot_id(), "attempts": 0})
    try:
        (DRIVER / "unbind").write_text(name)
    finally:
        restore(root)


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


class NotSubmitted(RuntimeError):
    """The reboot client certainly did not start."""


def reboot():
    """Hold the admission locks and worker until shutdown or a proven non-launch."""
    # Shared with the existing Guardian. Never remove its marker, or a
    # replacement, even if this operation fails before launch.
    try:
        payload = json.dumps({'boot': boot_id()}).encode('ascii')
        marker = SHUTDOWN.open('xb', buffering=0)
    except FileExistsError:
        # A different request may already be in flight. Preserve its fence.
        raise
    except (OSError, ValueError):
        # No reboot client could have started and we own no marker.
        raise NotSubmitted from None
    with marker:
        try:
            if marker.write(payload) != len(payload):
                raise OSError("Shutdown marker not written")
            os.fsync(marker.fileno())
            # Only failure to start the client establishes non-submission.
            proc = subprocess.Popen([CTL, '--no-block', 'reboot'],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        except OSError:
            if not os.path.samestat(os.fstat(marker.fileno()), SHUTDOWN.lstat()):
                raise
            SHUTDOWN.unlink()
            raise NotSubmitted from None
    # From this point even a non-zero exit or timeout can mean the reboot
    # reached systemd. Keep the hold and never submit a second request.
    with proc:
        try:
            code = proc.wait(timeout=7)
        except subprocess.TimeoutExpired:
            proc.kill()
            raise
        if code:
            raise RuntimeError('Unknown restart result')
    for _ in range(30):
        if command(CTL, 'show', '--property=SystemState', '--value') == 'stopping':
            return
        time.sleep(0.25)
    raise RuntimeError('Shutdown not confirmed')


def evaluate(root, boot, now, name, fault, allow_reboot, ready, perform):
    """Count consecutive samples and independent driver faults, never missed pings."""
    path = root / "state"
    state = read(path)
    if not isinstance(state, dict):
        raise TypeError("Invalid state")
    if state and (
        not {"boot", "device", "last"} <= state.keys()
        or type(state.get("reset", False)) is not bool
        or not isinstance(state["last"], int)
        or state.get("reset")
        and "floor" not in state
    ):
        raise ValueError("Invalid recovery history")
    if state.get("rebooted"):
        return "Reboot already requested. Manual inspection required."
    if state.get("reset") and state.get("verified") is not True:
        return "Reset incomplete. Automatic reboot blocked."
    if state.get("reset") and (
        state["boot"] != boot
        or state["device"] != name
        or state.get("closed")
        or not 0 <= now - state["last"] <= 150
    ):
        # A different outage must never inherit permission to reboot.
        if not state.get("closed"):
            durable(path, {**state, "closed": True})
        return "Reset already attempted. Manual inspection required."
    if not name or now < 300:
        if state:
            durable(path, {})
        return "No confirmed fault."
    if state and (
        state["boot"] != boot
        or state["device"] != name
        or not 0 <= now - state["last"] <= 150
    ):
        state = {}
    if "last" in state and now - state["last"] < 45:
        return "Waiting for independent sample."
    state.update(boot=boot, device=name, last=now)
    state.setdefault("since", now)
    if fault > max(state.get("fault", 0), state.get("floor", 0)):
        state["fault"] = fault
        state["count"] = state.get("count", 0) + 1
    else:
        fault = 0
    durable(path, state)
    if not fault or state.get("count", 0) < 3 or now - state["since"] < 300:
        return "Observing disconnected Wi-Fi."
    action = "reboot" if state.get("reset") else "reset"
    if action == "reboot" and not allow_reboot:
        return "Reboot disabled."
    if not ready(action, name):
        return "Recovery deferred by safety checks."
    # Consume the attempt before any external effect, including a failed request.
    durable(
        path,
        {
            "boot": boot,
            "device": name,
            "reset": True,
            "last": now,
            "floor": now * 1_000_000,
            "rebooted": action == "reboot",
        },
    )
    perform(action, name)
    if action == "reset":
        # An interrupted attempt (including a failed final write) stays locked out.
        durable(
            path,
            {
                "boot": boot,
                "device": name,
                "reset": True,
                "verified": True,
                "last": now,
                "floor": max(now, int(time.monotonic())) * 1_000_000,
            },
        )
    return (
        "Driver reset requested." if action == "reset" else "Orderly reboot requested."
    )


def main():
    if (
        os.geteuid()
        or ROOT.resolve(strict=True) != ROOT
        or ROOT.stat().st_uid
        or ROOT.stat().st_mode & 0o077
    ):
        raise PermissionError("Unsafe state directory")
    with exclusive([ROOT / "lock"]):
        if os.environ.get("GUARDIAN_DRIVER_RESET") != "yes":
            return
        if os.path.lexists(ROOT / "pending"):
            with admission():
                if safe("restore"):
                    restore(ROOT)
            return
        if "--restore-only" in sys.argv:
            return
        boot = boot_id()
        now = int(time.monotonic())
        name = target() if disconnected() else ""
        fault = (
            latest_fault(
                command(
                    "/usr/bin/journalctl",
                    "-k",
                    "-b",
                    "-q",
                    "-n",
                    "100",
                    "-o",
                    "json",
                    "--output-fields=MESSAGE",
                    "--no-pager",
                ),
                now,
            )
            if name
            else 0
        )
        with contextlib.ExitStack() as stack:

            def ready(action, device):
                stack.enter_context(admission())
                return safe(action) and disconnected() and target() == device

            def perform(action, device):
                if action == "reset":
                    reset(ROOT, device)
                else:
                    reboot()

            print(
                evaluate(
                    ROOT,
                    boot,
                    now,
                    name,
                    fault,
                    os.environ.get("GUARDIAN_REBOOT") == "yes",
                    ready,
                    perform,
                ),
                flush=True,
            )


if __name__ == "__main__":
    try:
        main()
    except (
        RuntimeError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
    ):
        print(
            "Guardian radio recovery blocked. Check device state and safety locks.",
            flush=True,
        )
        raise SystemExit(1) from None

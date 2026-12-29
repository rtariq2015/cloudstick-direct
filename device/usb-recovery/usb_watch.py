"""Observe a single CloudStick DWC2 mass-storage gadget. Never write sysfs."""

import fcntl
import hashlib
import os
import re
import runpy
import secrets
import signal
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

SYS = Path("/sys")
IMAGE = Path("/piusb.img")
UNIT = "cloudstick-gadget.service"
RUN = Path("/run/cloudstick-usb-watch")
STAGE = Path("/opt/cloudstick-storage/CloudStick_Storage_Stage09.py")
FRAGMENT = Path("/etc/systemd/system") / UNIT
DROPIN = FRAGMENT.with_name(UNIT + ".d") / "desktop-pause.conf"
RADIO = DROPIN.with_name("90-radio.conf")
PINS = {
    RADIO: "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    STAGE: "e96ec08ca36af82c99caa0bb4c156fb8df851d6b6229366b6b08514a5d8e63ff",
    FRAGMENT: "951e10fd037ae5c8390175b12056394626e7cbbcdcb1be374e8b23569dfe8f90",
    DROPIN: "b135882847d06587aee1ea886bf177cedbced1c1eec05f74f57caedccc64fa36",
    Path(
        "/opt/cloudstick/desktop_mode.py"
    ): "8b32ee432fd654cfe5f1a00d9e996524b9a2b4f315d9d6725d248ddb8c8484ff",
}
PERIOD = 0.5
QUIET = 3.0
ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError)


def need(condition):
    if not condition:
        raise RuntimeError("USB safety check did not pass")


@dataclass(frozen=True)
class Reading:
    controller: str
    instance: int
    state: str
    loaded: bool
    suspended: bool
    frame: int

    @property
    def stalled(self):
        return self.state == "configured" and self.suspended

    @property
    def status(self):
        if self.state == "not attached":
            return "detached" if self.loaded else "detached-ejected"
        if self.stalled:
            return "suspended-media-loaded" if self.loaded else "suspended-ejected"
        if self.state == "configured":
            return "configured" if self.loaded else "ejected"
        return "transition"


def read_port():
    (port,) = (SYS / "class/udc").iterdir()
    dev = (port / "device").resolve(strict=True)
    need(re.fullmatch(r"[a-f0-9]+\.usb", dev.name) and dev.name == port.name)
    need(port.resolve(strict=True).is_relative_to(dev))
    need((dev / "driver").resolve(strict=True).name == "dwc2")
    need((port / "function").read_text().strip() == "g_mass_storage")
    params = SYS / "module/g_mass_storage/parameters"
    for key, expected in [("file", str(IMAGE)), ("removable", "Y"), ("ro", "N")]:
        need((params / key).read_text().strip() == expected)
    (lun,) = dev.glob("gadget*/lun*")
    need(lun.name == "lun0" and lun.resolve(strict=True).is_relative_to(dev))
    need((lun / "ro").read_text().strip() == "0")
    state = (port / "state").read_text().strip()
    media = (lun / "file").read_text().rstrip("\n")
    need(media in ("", str(IMAGE)))
    raw = (SYS / "kernel/debug/usb" / dev.name / "state").read_text()
    match = re.search(r"\bDSTS=0x([0-9a-fA-F]{8})\b", raw)
    need(match)
    value = int(match[1], 16)
    need(not value & 8)
    return Reading(
        dev.name,
        lun.stat().st_ino,
        state,
        bool(media),
        bool(value & 1),
        (value >> 8) & 0x3FFF,
    )


class Monitor:
    """Require a loaded -> ejected transition and consecutive quiet samples."""

    def __init__(self):
        self.previous = None
        self.last = self.since = 0
        self.armed = False

    def observe(self, reading, now):
        prior = self.previous
        if (
            not prior
            or not 0 < now - self.last <= 2 * PERIOD
            or (prior.controller, prior.instance)
            != (reading.controller, reading.instance)
        ):
            self.armed = False
            prior = None
        if reading.loaded or reading.state != "configured":
            self.armed = False
        elif prior and prior.loaded and prior.state == "configured":
            self.armed = True
        if prior != reading or not reading.stalled:
            self.since = now
        self.previous, self.last = reading, now
        return self.armed and reading.stalled and now - self.since >= QUIET


def run(*argv, timeout=20):
    return subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
        cwd="/",
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
    ).stdout.strip()


def trusted(path):
    for entry in (path, *path.parents):
        s = entry.lstat()
        need(s.st_uid == 0 and not s.st_mode & 0o022)
        if entry == path:
            need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1)
        else:
            need(stat.S_ISDIR(s.st_mode))


def check_unit():
    for path, digest in PINS.items():
        trusted(path)
        need(hashlib.sha256(path.read_bytes()).hexdigest() == digest)
    props = run(
        "/usr/bin/systemctl",
        "show",
        UNIT,
        "--property=ActiveState,SubState,LoadState,FragmentPath,DropInPaths,NeedDaemonReload",
    )
    need(
        dict(row.split("=", 1) for row in props.splitlines())
        == {
            "ActiveState": "active",
            "SubState": "exited",
            "LoadState": "loaded",
            "FragmentPath": str(FRAGMENT),
            "DropInPaths": f"{RADIO} {DROPIN}",
            "NeedDaemonReload": "no",
        }
    )
    need(not os.path.lexists("/var/lib/cloudstick-desktop/paused"))
    need(
        run(
            "/usr/bin/systemctl",
            "show",
            "cloudstick.service",
            "--property=ActiveState",
            "--value",
        )
        == "inactive"
    )
    cfg = SYS / "kernel/config/usb_gadget"
    if cfg.exists():
        for gadget in cfg.iterdir():
            need(not (gadget / "UDC").read_text().strip())


def check_mount():
    trusted(IMAGE)
    source, fs, options = run(
        "/usr/bin/findmnt",
        "-rn",
        "-M",
        "/mnt/cloudstick_ro",
        "-o",
        "SOURCE,FSTYPE,OPTIONS",
    ).split()
    need(re.fullmatch(r"/dev/loop[0-9]+", source) and fs == "vfat")
    need("ro" in options.split(",") and "rw" not in options.split(","))
    need(run("/usr/sbin/losetup", "-n", "-O", "BACK-FILE", source) == str(IMAGE))
    s = IMAGE.stat()
    return s.st_dev, s.st_ino, s.st_size


class CaptureBusy(BlockingIOError):
    """A scan owns the handoff. No gadget operation was submitted."""


@contextmanager
def capture_lock():
    try:
        handle = (RUN / "handoff").open()
    except FileNotFoundError:
        # A missing release ticket never authorizes a worker scan.
        yield
    else:
        with handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise CaptureBusy from exc
            yield


@contextmanager
def admission():
    # Share the installed coordinator's transaction, installation and refresh locks.
    check_unit()
    stage = runpy.run_path(str(STAGE))
    with stage["shared_operation"](), capture_lock():
        storage, _ = stage["load_deps"]()
        with storage.existing_locks() as recheck:
            identity = check_mount()
            check_unit()
            recheck()
            yield
            recheck()
            check_unit()
            need(check_mount() == identity)


def wait_for_terminal_unit():
    # A missing systemctl response cannot establish that PID 1 finished its job.
    # Keep all locks even if a status query fails. Never resubmit the change.
    warned = False
    while True:
        try:
            result = run(
                "/usr/bin/systemctl",
                "show",
                "--all",
                UNIT,
                "--property=Job,ActiveState,SubState",
            )
            fields = dict(line.split("=", 1) for line in result.splitlines())
            if fields.get("Job") == "" and (
                fields.get("ActiveState"),
                fields.get("SubState"),
            ) in {("active", "exited"), ("inactive", "dead"), ("failed", "failed")}:
                return
        except ERRORS:
            pass
        if not warned:
            try:
                print(
                    "Awaiting USB job completion with storage locked",
                    file=sys.stderr,
                    flush=True,
                )
            except OSError:
                pass
            warned = True
        time.sleep(1)


def restart_gadget():
    # systemctl waits for PID 1. Terminating the client would leave its job live.
    # Defer ordinary service stop and terminal hangup until the job has settled.
    old = signal.pthread_sigmask(
        signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT}
    )
    try:
        try:
            run(
                "/usr/bin/systemctl",
                "--job-mode=fail",
                "try-restart",
                UNIT,
                timeout=None,
            )
        finally:
            wait_for_terminal_unit()
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def recover(reading, *, confirmed=False, capture=None):
    need(reading.stalled and (not reading.loaded or confirmed))
    with admission():
        if capture is not None:
            need(capture.ready() and (RUN / "handoff").read_text() == capture.ticket)
        need(read_port() == reading)
        # Never stop the host, force-remove a module or touch the filesystem.
        restart_gadget()
        for _ in range(10):
            current = read_port()
            if (
                current.controller == reading.controller
                and current.loaded
                and current.state == "not attached"
            ):
                return
            time.sleep(0.2)
        raise RuntimeError("USB detach not verified")


def manual():
    need(sys.stdin.isatty() and sys.stdout.isatty())
    first = read_port()
    need(first.stalled)
    print(
        "Only proceed after safe ejection, with the USB data port empty and separate power connected."
    )
    need(
        input("Type EJECTED AND UNPLUGGED to restart only CloudStick USB: ")
        == "EJECTED AND UNPLUGGED"
    )
    for _ in range(7):
        time.sleep(PERIOD)
        need(read_port() == first)
    recover(first, confirmed=True)
    print("USB gadget restored. Controller detached and storage reloaded.")


def report(status):
    tmp = RUN / "status.new"
    tmp.write_text(status + "\n")
    tmp.replace(RUN / "status")
    print(status, flush=True)


CAPTURE = Path("/run/cloudstick-backup")
BACKUP_UNIT = Path("/etc/systemd/system/cloudstick-filen-usb.service")


class CaptureWindow:
    """Delay automatic reload until the backup worker has frozen this release."""

    def __init__(self):
        self.unit = self.ticket = None

    def observe(self, reading):
        if reading.loaded:
            if self.ticket:
                (RUN / "handoff").unlink(missing_ok=True)
            self.unit = self.ticket = None
            return
        if self.unit != reading.instance:
            ticket = str(reading.instance) + "-" + secrets.token_hex(16)
            tmp = RUN / "handoff.new"
            tmp.write_text(ticket)
            tmp.replace(RUN / "handoff")
            self.unit, self.ticket = reading.instance, ticket

    def ready(self):
        # Read only a name and never follow a path supplied by the worker.
        try:
            CAPTURE.lstat()
        except FileNotFoundError:
            try:
                BACKUP_UNIT.lstat()
            except FileNotFoundError:
                return True
            return False
        try:
            return self.ticket is not None and os.readlink(CAPTURE / "captured") == self.ticket
        except OSError:
            return False


class RecoveryWatch:
    """Only an explicit pre-restart capture conflict permits another attempt."""

    def __init__(self):
        self.monitor = Monitor()
        self.capture = CaptureWindow()
        self.retry = None
        self.unconfirmed = False

    def observe(self, reading, now):
        self.capture.observe(reading)
        due = self.monitor.observe(reading, now)
        if reading.loaded:
            self.retry = None
            self.unconfirmed = False
        if self.unconfirmed:
            return "recovery-unconfirmed"
        if self.retry is not None:
            # Any evidence gap, changed identity or new bus activity expires
            # this opportunity. Never carry it over to another ejection.
            if not due or self.retry[0] != (reading, self.capture.ticket):
                self.unconfirmed = True
                return "recovery-unconfirmed"
            if now < self.retry[1]:
                return "recovery-waiting"
        if not due or not self.capture.ready():
            return reading.status if self.retry is None else "recovery-waiting"
        try:
            recover(reading, capture=self.capture)
        except CaptureBusy:
            if self.retry is None:
                self.retry = ((reading, self.capture.ticket), now + QUIET)
                return "recovery-waiting"
        except ERRORS:
            # Even a timeout can mean PID 1 accepted the job. Do not replay.
            pass
        else:
            self.monitor = Monitor()
            self.retry = None
            return "recovered"
        self.unconfirmed = True
        return "recovery-unconfirmed"


def watch():
    watcher, previous = RecoveryWatch(), None
    while True:
        try:
            status = watcher.observe(read_port(), time.monotonic())
        except ERRORS:
            # A missing sample cancels automatic recovery for this ejection.
            held = watcher.unconfirmed or watcher.retry is not None
            watcher = RecoveryWatch()
            watcher.unconfirmed = held
            status = "recovery-unconfirmed" if held else "unknown"
        if status != previous:
            report(status)
            previous = status
        time.sleep(PERIOD)


if __name__ == "__main__":
    need(os.geteuid() == 0 and sys.flags.isolated)
    if sys.argv[1:] == ["--watch"]:
        watch()
    elif sys.argv[1:] == ["--confirm-unplugged"]:
        try:
            manual()
        except (*ERRORS, EOFError):
            sys.exit(
                "Recovery blocked or unconfirmed. Check USB status before any further action."
            )
    else:
        sys.exit("Choose --watch or --confirm-unplugged")

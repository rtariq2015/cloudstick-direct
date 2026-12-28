"""One-use isolated native Pi runner for an authenticated prepared card."""
import base64
import contextlib
import hashlib
import json
import os
import platform
import re
import runpy
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BOOTSTRAP_PATH = Path("/usr/lib/cloudstick-sd-bootstrap")
FIXED_FILES = {"sd_firstboot.py", "sd_install.py", "sd_target.py", "sd_provision.py", "sd_network.py"}
ENVIRONMENT = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8"}
STATUS_STAGES = ("packages", "commissioning", "account-runtime", "completed")


def preimport_trust(base):
    """Only stdlib executes until every bootstrap file and ancestor is trusted."""
    for path in (*reversed(base.parents), base):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError("Unsafe bootstrap ancestry")
    if set(os.listdir(base)) != FIXED_FILES | {"admission.json"}:
        raise RuntimeError("Unexpected bootstrap inventory")
    def read(name):
        fd = os.open(base / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_gid != 0
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o644
                    or info.st_size > 1024*1024):
                raise RuntimeError("Unsafe bootstrap file")
            return stream.read(1024*1024 + 1)
    admission = json.loads(read("admission.json"))
    if (set(admission) != {"schema", "files"} or admission["schema"] != 1
            or set(admission["files"]) != FIXED_FILES):
        raise RuntimeError("Invalid protected bootstrap admission")
    for name, record in admission["files"].items():
        if record != {"mode": 0o644, "sha256": hashlib.sha256(read(name)).hexdigest()}:
            raise RuntimeError("Bootstrap bytes changed")
    return admission


if __name__ == "__main__":
    try:
        if (sys.argv[1:] not in ([], ["--recover-setup"]) or os.geteuid() != 0 or not sys.flags.isolated
                or Path(__file__).absolute() != BOOTSTRAP_PATH / "sd_firstboot.py"):
            raise RuntimeError("Isolated installed bootstrap required")
        preimport_trust(BOOTSTRAP_PATH)
        os.environ.clear()
        os.environ.update(ENVIRONMENT)
    except (OSError, ValueError, RuntimeError):
        raise SystemExit(1) from None
    sys.path.insert(0, str(BOOTSTRAP_PATH))

from sd_target import Tree, canonical, collect_metadata, digest, require
from sd_install import (APP, capacity_bytes, STATE, BOOTSTRAP, PACKAGE_PATH, FRESH_RELEASE, pinned_release,
                        UNIT_PATH, LINK_PATH, FIRSTBOOT_STATUS, APT_SOURCES, apt_trust, dpkg_trust,
                        native_package_guard, native_trigger_inventory, native_fresh_readiness, inert_installer, bootstrap_inventory,
                        bootstrap_bytes, journal, os_mount_bindings, sha, validate_plan,
                        verify_artifact, verify_enable_link)
from sd_install import USB_FILES, USB_LIB, USB_UNIT, USB_WATCH, check_usb_destinations
from sd_install import ARCHIVE_CAP, helper_artifact, helper_product, Product, package_records, CANDIDATE3_FILES

UNIT = b"""[Unit]
Description=CloudStick prepared card one-use native provisioning
After=local-fs.target NetworkManager.service
ConditionPathExists=/var/lib/cloudstick-sd-install/OFFLINE_PREPARED.json
ConditionPathExists=|!/var/lib/cloudstick-sd-install/FIRSTBOOT_CLAIMED.json
ConditionPathExists=|/var/lib/cs-direct-firstboot-status/ssh-pending
ConditionPathExists=|/var/lib/cs-direct-firstboot-status/guardian-pending

[Service]
Type=exec
User=root
UMask=0077
ExecStart=/usr/bin/python3 -I -B /usr/lib/cloudstick-sd-bootstrap/sd_firstboot.py
ExecStopPost=/usr/bin/python3 -I -B /usr/lib/cloudstick-sd-bootstrap/sd_firstboot.py --recover-setup
TimeoutStopSec=660
Restart=no
RuntimeMaxSec=5500
StandardOutput=null
StandardError=null

[Install]
WantedBy=multi-user.target
"""


class BootstrapProduct:
    """Internal bootstrap inventory; never a caller-selected product module."""
    def __init__(self, root):
        self.root = root
        self.admission = bootstrap_inventory(root.read(BOOTSTRAP + "/admission.json")[0])

    def read(self, name):
        if name == "setup/sd-bootstrap-admission.json":
            return canonical(self.admission)
        require(name.startswith("setup/") and name[6:] in self.admission["files"])
        raw, info = self.root.read(BOOTSTRAP + "/" + name[6:])
        require(sha(raw) == self.admission["files"][name[6:]]["sha256"]
                and stat.S_IMODE(info.st_mode) == 0o644 and info.st_gid == 0)
        return raw


def claim_once(root, plan_digest):
    root.new(STATE + "/FIRSTBOOT_CLAIMED.json", canonical({"plan_digest": plan_digest,
             "state": "FIRSTBOOT_CLAIMED", "automatic_retry": False}), 0o400)


def portable_binding(target, metadata):
    """Reconcile stable on-card filesystem identity with the current Pi root.

    Root device numbers, paths and mount ids necessarily change at transfer.
    Reader serial/WWN/transport are laptop write-admission evidence only.
    Paired UUIDs, PARTUUIDs, geometry and protected content receipts are not
    physical anti-cloning proof. No card CID is collected or claimed here.
    """
    nodes = {}

    def walk(items, parent=None):
        for item in items:
            require(item["name"] not in nodes, "Ambiguous Pi topology")
            nodes[item["name"]] = (item, parent)
            walk(item.get("children", []), item["name"])
    walk(metadata["blockdevices"])
    require(len({n["maj:min"] for n, _ in nodes.values()}) == len(nodes), "Ambiguous Pi devices")
    roots = [m for m in metadata["mountinfo"] if m["target"] == "/"]
    boots = [m for m in metadata["mountinfo"] if m["target"] == "/boot/firmware"]
    require(len(roots) == len(boots) == 1 and roots[0]["fsroot"] == boots[0]["fsroot"] == "/")
    chosen = []
    for key, mount in (("root", roots[0]), ("boot", boots[0])):
        found = [(n, parent) for n, parent in nodes.values() if n["maj:min"] == mount["dev"]]
        require(len(found) == 1 and found[0][1] is not None)
        part, parent = found[0]
        old = target["binding"][key]["partition"]
        require(all(part.get(k) == old.get(k) for k in ("uuid", "partuuid", "size", "start", "fstype"))
                and str(part.get("partn")) == str(old.get("partn")) and part["type"] == "part"
                and part.get("pkname") == parent and part.get("ro") in (False, 0)
                and mount["source"] == part["name"] and "rw" in mount["options"]
                and mount["fstype"] == old["fstype"])
        chosen.append(parent)
    require(chosen[0] == chosen[1])
    disk, parent = nodes[chosen[0]]
    old = target["binding"]["disk"]
    require(parent is None and disk["type"] == "disk" and disk["size"] == old["size"]
            and disk.get("pkname") is None and disk.get("ro") in (False, 0)
            and disk.get("log-sec") == old.get("log-sec") == 512
            and disk.get("tran") == "mmc", "Booted root is not the paired Pi MMC card")
    oldroot, oldboot = (target["binding"][k]["partition"] for k in ("root", "boot"))
    require(oldroot["uuid"] != oldboot["uuid"] and oldroot["partuuid"] != oldboot["partuuid"]
            and str(oldroot["partn"]) == "2" and str(oldboot["partn"]) == "1")
    require(len([1 for _, p in nodes.values() if p == chosen[0]]) == 2)
    for m in metadata["mountinfo"]:
        require(not (m["target"] == "/piusb.img" or m["target"].startswith("/piusb.img/") or
                     m["target"].startswith("/boot/firmware/") or
                     m["dev"] == roots[0]["dev"] and m["target"] != "/" or
                     m["dev"] == boots[0]["dev"] and m["target"] != "/boot/firmware"),
                "Unexpected target mount alias")


def verify_saved(root, boot, product, plan, receipt):
    verify_staging(root, boot, product, plan, receipt)
    require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"])
    require(native_trigger_inventory(root) == plan["snapshot"]["trigger_trust"], "Triggers/apt state changed")


def verify_staging(root, boot, product, plan, receipt):
    """Authenticate the staged request without inspecting transient dpkg state."""
    validate_plan(plan, product)
    require(receipt == {"schema": 2, "phase": "prepared-offline", "plan_digest": plan["digest"],
            "target_id": plan["target"]["id"], "product_digest": plan["product_digest"],
            "release": plan["release"], "offline_prepared": True, "boot_verified": False,
            "commissioned": False, "account_cloud_pending": True}, "Receipt mismatch")
    for name in ("plan.json", "receipt.json"):
        _, info = root.read(STATE + "/" + name)
        require(stat.S_IMODE(info.st_mode) == 0o400)
    require(sha(boot.read("config.txt")[0]) == plan["snapshot"]["boot_proposed"])
    require(sha(boot.read("config.txt.cloudstick-original")[0]) == plan["snapshot"]["boot"])
    require(sha(root.read(PACKAGE_PATH, plan["release"]["size"])[0]) == plan["release"]["sha256"])
    require(root.read(UNIT_PATH)[0] == UNIT)
    verify_enable_link(root)
    require(os_mount_bindings(root, boot, plan["target"]) ==
            {k: plan["snapshot"][k] for k in ("cmdline", "fstab")})
    require(apt_trust(root) == plan["snapshot"]["apt_trust"])
    for name in ("passwd", "group"):
        require(sha(root.read("etc/" + name)[0]) == plan["snapshot"][name], "OS accounts changed")
    parent, _ = root.parent(STATE + "/unused")
    try:
        expected = {"plan.json", "receipt.json", "candidate3.deb", "CLAIMED.json", "OFFLINE_PREPARED.json"}
        if plan['schema'] == 3:
            expected.update({'manager-runtime.deb', 'manager-admission.json'})
            raw, info = root.read(STATE + '/manager-admission.json')
            require(stat.S_IMODE(info.st_mode) == 0o400 and sha(raw) == plan['helper']['admission_sha256'])
            artifact, info = root.read(STATE + '/manager-runtime.deb', ARCHIVE_CAP)
            require(stat.S_IMODE(info.st_mode) == 0o400
                    and sha(artifact) == plan['helper']['release']['sha256'])
        require(set(os.listdir(parent)) == expected, "Unexpected staging artifact")
    finally:
        os.close(parent)
    require(json.loads(root.read(STATE + "/CLAIMED.json")[0]) ==
            {"state": "CLAIMED", "plan_digest": plan["digest"]}, "Staging claim mismatch")
    prepared = json.loads(root.read(STATE + "/OFFLINE_PREPARED.json")[0])
    require(prepared == {"state": "OFFLINE_PREPARED", "receipt_digest": digest(receipt)})
    root.absent(STATE + "/REVIEW_REQUIRED.json")
    root.absent(STATE + "/FIRSTBOOT_REVIEW_REQUIRED.json")


class PackageBusy(TimeoutError):
    """A bounded package wait expired before any installation attempt."""


def package_busy(root):
    """Probe Debian's POSIX locks without creating, truncating or unlinking files."""
    import fcntl

    parent, _ = root.parent("var/lib/dpkg/status")
    try:
        for name in ("lock-frontend", "lock"):
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            except FileNotFoundError:
                continue
            try:
                info = os.fstat(fd)
                require(stat.S_ISREG(info.st_mode) and info.st_uid == root.owner
                        and info.st_nlink == 1 and not info.st_mode & 0o022, "Unsafe package lock")
                try:
                    fcntl.lockf(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except (BlockingIOError, PermissionError):
                    return True
            finally:
                os.close(fd)
    finally:
        os.close(parent)
    return False


def wait_for_packages(root, report=None, seconds=180):
    deadline = time.monotonic() + seconds
    waiting = False
    while package_busy(root):
        if not waiting and report:
            report(True)
        waiting = True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise PackageBusy("System package manager still busy")
        time.sleep(min(2, remaining))
    if waiting and time.monotonic() >= deadline:
        raise PackageBusy("System package manager still busy")
    if waiting and report:
        report(False)
    root.check()


def package_ready(root, plan):
    """Only the selected, pinned inventory may supply native modules."""
    pinned_release(plan['release'])
    root.check()
    native_detached()
    require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"])
    reuse = inert_installer(root)
    require(reuse == plan["snapshot"]["inert_installer"], "Candidate3 state changed")
    if reuse is not None:
        require(plan['release'] != FRESH_RELEASE, 'Existing installation protected')
        return "REUSED_VERIFIED_CANDIDATE3"
    require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"])
    require(apt_trust(root) == plan["snapshot"]["apt_trust"])
    require(native_trigger_inventory(root) == plan["snapshot"]["trigger_trust"], "Triggers/apt state changed")
    verify_artifact("/" + PACKAGE_PATH, plan["release"])
    root.check()
    require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"])
    subprocess.run(["/usr/bin/dpkg", "--install", "/" + PACKAGE_PATH],
                   env=ENVIRONMENT, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    require(inert_installer(root, installed_release=plan['release']) is not None,
            "Native package postcondition failed")
    native_package_guard(root)
    if plan['release'] == FRESH_RELEASE:
        return "INSTALLED_VERIFIED_FRESH_CORE"
    return "INSTALLED_VERIFIED_CANDIDATE3"


def required_dependencies(plan, root):
    """Bounded existing-package completion; never install the product .deb.

    The OS package manager verifies signed existing OS sources. Tailscale uses
    the existing pinned repository/download verifier in private temporary state.
    No system repository is added. No account connection is requested.
    """
    from dependencies import inspect_dependencies
    from executor import dependency_commands
    from privileged_helper import ENVIRONMENT
    from tailscale_package import retrieve_package
    from tailscale_install import installation_command, verify_package, existing_installation
    require(apt_trust(root) == plan["snapshot"]["apt_trust"])
    require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"], "dpkg configuration changed")
    report = inspect_dependencies()
    require(set(report["missing_packages"]) <= set(plan["snapshot"]["missing_packages"]),
            "Dependency requirements changed")
    expected_triggers = native_trigger_inventory(root)
    def dependency_guard():
        root.check()
        require(native_trigger_inventory(root) == expected_triggers, "Triggers/apt state changed")
        require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"], "dpkg configuration changed")
        require(apt_trust(root) == plan["snapshot"]["apt_trust"], "Package sources changed")
        if report["tailscale_setup_required"]:
            require(not existing_installation(), "Existing Tailscale state protected")
    dependency_guard()
    root.mkdir(STATE + "/apt-sources", 0o700)
    for name in APT_SOURCES:
        root.new(STATE + "/apt-sources/" + Path(name).name, root.read(name)[0], 0o600)
    root.new(STATE + "/apt.conf", (
        'Dir::Etc::parts "-";\nDir::Etc::main "/dev/null";\n'
        'Dir::Etc::sourcelist "-";\n'
        f'Dir::Etc::sourceparts "/{STATE}/apt-sources";\n'
        'APT::Get::AllowUnauthenticated "false";\n'
        'Acquire::AllowInsecureRepositories "false";\n'
        'Acquire::AllowDowngradeToInsecureRepositories "false";\n').encode(), 0o600)
    environment = {**ENVIRONMENT, "APT_CONFIG": "/" + STATE + "/apt.conf"}
    for argv in dependency_commands(report["debian_packages"]):
        dependency_guard()
        # Disable permissive apt overrides; no arbitrary plan command is used.
        subprocess.run(argv[:1] + ["-o", "APT::Get::AllowUnauthenticated=false",
                       "-o", "Acquire::AllowInsecureRepositories=false",
                       "-o", "Acquire::AllowDowngradeToInsecureRepositories=false"] + argv[1:],
                       env=environment, check=True, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800)
        native_package_guard(root)
        expected_triggers = native_trigger_inventory(root)
    if report["tailscale_setup_required"]:
        dependency_guard()
        with tempfile.TemporaryDirectory(prefix="cloudstick-sd-ts-") as td:
            result = retrieve_package(td)
            verify_package(result)
            dependency_guard()
            subprocess.run(installation_command(result), env=environment, check=True,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=1800)
    require(not inspect_dependencies()["missing_packages"], "Required package configuration incomplete")


def prepare_filen(plan, root):
    """Pinned native client + inactive localBackup service; zero account actions."""
    if not plan["settings"]["enable_filen"]:
        return "NOT_SELECTED"
    from filen_download import download_verified
    from filen_install import verify_binary
    from filen_profile import DIRECTORIES
    from filen_service import render_service
    root.absent("opt/cloudstick-filen")
    root.absent("home/pi/cloudstick-filen")
    root.absent("etc/systemd/system/cloudstick-filen-usb.service")
    with tempfile.TemporaryDirectory(prefix="cloudstick-sd-filen-") as td:
        binary = download_verified(td)
        verify_binary(binary)
        root.new("opt/cloudstick-filen/filen", binary.read_bytes(), 0o755)
    profile = "home/pi/cloudstick-filen"
    root.mkdir(profile, 0o700)
    for name in DIRECTORIES:
        root.mkdir(profile + "/" + name, 0o700)
    # Hold every descriptor before handing ownership to pi. No root write ever
    # follows user-owned profile ancestors after this ownership handoff.
    fds = []
    try:
        for name in (profile, *(profile + "/" + n for n in DIRECTORIES)):
            parent, _ = root.parent(name + "/unused")
            fds.append(parent)
        for fd in reversed(fds):
            root.check()
            os.fchown(fd, 1000, 1000)
            os.fsync(fd)
    finally:
        for fd in fds:
            os.close(fd)
    # Match the accepted native authentication/activation flow exactly. The
    # system unit is installed/enabled only by the later explicit activation.
    root.new("opt/cloudstick-filen/cloudstick-filen-usb.service",
             render_service(plan["settings"]["filen_destination"]).encode(), 0o600)
    return "CLIENT_AND_INACTIVE_SERVICE_PREPARED_ACCOUNT_SIGNIN_PENDING"


def verify_image_metadata(info, receipt, plan, actual_fat, root_device):
    capacity = capacity_bytes(plan.get("settings", {}))
    """Pure image postcondition shared with synthetic metadata tests."""
    require(info.st_dev == root_device
            and stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
            and not info.st_mode & 0o077 and info.st_size == capacity
            and info.st_ino == receipt["image"]["inode"]
            and receipt["image"]["size"] == capacity)
    require(actual_fat == receipt["image"]["fat"] == plan["image_identity"])


def open_bound_image(root, receipt):
    root.check()
    fd = os.open("piusb.img", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                 dir_fd=root.fd)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_dev == root.identity[0]
                and info.st_nlink == 1 and info.st_ino == receipt["image"]["inode"],
                "Image filesystem or inode mismatch")
        recheck_image(root, fd)
        return fd
    except BaseException:
        os.close(fd)
        raise


def recheck_image(root, fd):
    root.check()
    current = os.stat("piusb.img", dir_fd=root.fd, follow_symlinks=False)
    held = os.fstat(fd)
    require(stat.S_ISREG(current.st_mode) and current.st_nlink == held.st_nlink == 1
            and (current.st_dev, current.st_ino) == (held.st_dev, held.st_ino)
            and current.st_dev == root.identity[0], "Image path changed")


def bound_fat_identity(core, root, fd):
    """Reuse the accepted FAT parser against the held file, never a reopened path."""
    class HeldImage:
        def lstat(self):
            return os.fstat(fd)

        def open(self, mode):
            require(mode == "rb")
            stream = os.fdopen(os.dup(fd), "rb")
            stream.seek(0)
            return stream

    recheck_image(root, fd)
    value = core["fat_identity"](HeldImage())
    recheck_image(root, fd)
    return value


def native_detached():
    require(not Path("/sys/module/g_mass_storage").exists(), "Existing mass storage loaded")
    for path in Path("/sys/class/udc").glob("*/state"):
        require(path.read_text().strip() == "not attached", "USB is attached")
    for path in Path("/sys/kernel/config/usb_gadget").glob("*/UDC"):
        require(not path.read_text().strip(), "Another USB gadget is bound")


def unit_control(root, *, timeout=30):
    def control(*args):
        root.check()
        env = ENVIRONMENT
        # Debian also ships /etc/init.d/ssh. Its update-rc.d helper calls
        # daemon-reload independently, even with systemctl --no-reload.
        # Manage just the pinned native SSH unit and leave SysV links alone.
        if len(args) >= 2 and args[-1] == "ssh.service" and args[-2] in ("enable", "disable", "is-enabled"):
            env = {**ENVIRONMENT, "SYSTEMCTL_SKIP_SYSV": "1"}
        return subprocess.run(
            ["/usr/bin/systemctl", *args], env=env, check=True,
            stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
        ).stdout.decode().strip()

    return control


class SetupSyncPending(OSError):
    """Completion is visible but unconfirmed. Keep both recovery records."""


class SSHCleanupPending(OSError):
    """Setup committed. Only removal of the SSH transaction files remains."""


GUARDIAN_PENDING = FIRSTBOOT_STATUS + '/guardian-pending'
GUARDIAN_INTENT = b'fresh-disabled\n'
GUARDIAN_TIMER = 'cloudstick-guardian.timer'
GUARDIAN_ENABLED = STATE + '/GUARDIAN_TIMER_ENABLED.json'


def check_guardian(control, *, initial):
    """Only a new, unmodified installation may claim a disabled timer."""
    service = "cloudstick-guardian.service"
    prefix = "/etc/systemd/system/"
    overrides = " ".join(prefix + service + ".d/" + name for name in
                         ("90-radio.conf", "recovery.conf", "wifi-timeout.conf"))
    for unit, drops in ((service, overrides), (GUARDIAN_TIMER, "")):
        fields = control("show", "--all", "--property=FragmentPath,DropInPaths,LoadState,"
                         "ActiveState,UnitFileState", unit)
        values = dict(line.split("=", 1) for line in fields.splitlines())
        active = values.pop("ActiveState", None)
        state = values.pop("UnitFileState", None)
        require(values == {"FragmentPath": prefix + unit, "DropInPaths": drops, "LoadState": "loaded"},
                "Unexpected Guardian unit")
        if unit == service:
            require(state == "static" and (active == "inactive" or
                    (not initial and active in ("activating", "active"))), "Unexpected Guardian service")
    require((state == "disabled" and active == "inactive") or
            (not initial and state == "enabled" and active in ("inactive", "active")),
            "Unexpected Guardian timer")
    return state, active


def reconcile_guardian(root):
    """Finish only our one-time activation, never start Guardian before commit."""
    try:
        intent, _ = root.read(GUARDIAN_PENDING, 64)
    except FileNotFoundError:
        return
    require(intent == GUARDIAN_INTENT, "Unknown Guardian transaction")
    root.read(STATE + "/FIRSTBOOT_CLAIMED.json")
    if committed_ssh(root):
        try:
            enabled, _ = root.read(GUARDIAN_ENABLED, 128)
        except FileNotFoundError:
            control = unit_control(root)
            state, active = check_guardian(control, initial=False)
            if state == "disabled":
                # Do not reload aliases of an already running SSH server.
                control("--no-reload", "enable", GUARDIAN_TIMER)
            require(control("is-enabled", GUARDIAN_TIMER) == "enabled", "Guardian timer not enabled")
            if active == "inactive":
                control("start", GUARDIAN_TIMER)
            require(control("is-active", GUARDIAN_TIMER) == "active", "Guardian timer not active")
            journal(root, "GUARDIAN_TIMER_ENABLED")
        else:
            # Only finish removing the transaction after a recorded success.
            # A later user choice to disable the timer must survive recovery.
            require(enabled == canonical({"state": "GUARDIAN_TIMER_ENABLED"}))
    remove_owned(root, GUARDIAN_PENDING, (GUARDIAN_INTENT,))


@contextlib.contextmanager
def guardian_startup(root, plan):
    if plan['schema'] != 3 or plan['release'] != FRESH_RELEASE:
        yield
        return
    check_guardian(unit_control(root), initial=True)
    root.absent(GUARDIAN_ENABLED)
    root.new(GUARDIAN_PENDING, GUARDIAN_INTENT, 0o600)
    try:
        yield
    except SetupSyncPending:
        # Leave the timer off. Only the recovery path may confirm this write.
        raise
    except SSHRecoveryRequired:
        # Preserve the original warning if cleaning the intent also fails.
        with contextlib.suppress(OSError, RuntimeError, ValueError):
            reconcile_guardian(root)
        raise
    except BaseException:
        reconcile_guardian(root)
        raise
    else:
        # A final marker, even with SSH cleanup still pending, commits setup.
        # A killed process leaves the same work to the stop hook or next boot.
        reconcile_guardian(root)


SSH_FRAGMENT = 'usr/lib/systemd/system/ssh.service'
SSH_SHA256 = '1e3c11483cc51a6c7aa3ab92affa43a313cab65e9721a64ce7720404cf6de1c8'


# The rollback owner must outlive the process that requested the start.
# The prepared-card unit never re-enters provisioning after its exclusive claim.
SSH_PENDING = FIRSTBOOT_STATUS + '/ssh-pending'
SSH_REQUEST = STATE + '/SSH_START_REQUESTED.json'
SSH_GUARD = 'etc/systemd/system/ssh.service.d/72-cloudstick-setup.conf'
SSH_RULE = b"""[Unit]
ConditionPathExists=|!/var/lib/cs-direct-firstboot-status/ssh-pending
ConditionPathIsDirectory=|/var/lib/cs-direct-firstboot-status/setup-complete
ConditionPathExists=|/run/cloudstick-ssh-activation
"""


def begin_ssh(root, running):
    # Every persistent change is preceded by a durable record of original state.
    # The one-boot permission disappears with /run even on abrupt power loss.
    root.absent(SSH_GUARD)
    root.absent(SSH_REQUEST)
    root.new(SSH_PENDING, b'running-disabled\n' if running else b'stopped-disabled\n', 0o600)
    volatile = Tree(Path(root.path) / 'run', root.check, owner=root.owner)
    try:
        volatile.new('cloudstick-ssh-activation', b'first-install\n', 0o600)
    finally:
        volatile.close()
    root.new(SSH_GUARD, SSH_RULE, 0o644)


def remove_owned(root, name, expected):
    raw, info = root.read(name, 512)
    require(raw in expected, 'Unexpected setup transaction record')
    parent, leaf = root.parent(name)
    try:
        root.check()
        current = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        require(os.path.samestat(info, current) and current.st_nlink == 1)
        os.unlink(leaf, dir_fd=parent)
        os.fsync(parent)
    finally:
        os.close(parent)


def end_ssh(root):
    # Cleanup may itself have been interrupted between the two removals.
    try:
        remove_owned(root, SSH_GUARD, (SSH_RULE,))
    except FileNotFoundError:
        root.absent(SSH_GUARD)
    remove_owned(root, SSH_PENDING, (b'running-disabled\n', b'stopped-disabled\n'))


def committed_ssh(root):
    parent, leaf = root.parent(FIRSTBOOT_STATUS + '/setup-complete')
    try:
        try:
            info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return False
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == root.owner and not info.st_mode & 0o022)
        # The writer could have stopped after mkdir or failed to sync it.
        # Neither SSH cleanup nor Guardian may rely on visibility alone.
        root.check()
        os.fsync(parent)
        return True
    finally:
        os.close(parent)


def recover_ssh(root):
    """ExecStopPost and boot cleanup. Never run package, account or storage setup."""
    try:
        raw, _ = root.read(SSH_PENDING, 64)
    except FileNotFoundError:
        return
    require(raw in (b'running-disabled\n', b'stopped-disabled\n'))
    root.read(STATE + '/FIRSTBOOT_CLAIMED.json')
    if committed_ssh(root):
        end_ssh(root)
        return
    try:
        request = root.read(SSH_REQUEST, 128)[0]
    except FileNotFoundError:
        attempted = False
    else:
        require(request == canonical({'state': 'SSH_START_REQUESTED'}) and raw == b'stopped-disabled\n')
        attempted = True
    control = unit_control(root, timeout=120)
    # Only an admitted stock service may be touched. A pre-existing server
    # never gets a stop job, even when the client dies during enable.
    values = ssh_unit_state(control)
    require(values.get('LoadState') == 'loaded', 'SSH service unavailable during recovery')
    # Adding our guard without reloading an existing server can flag the
    # manager view as stale. Never use that view to start or stop a service.
    if raw == b'running-disabled\n' and values.get('NeedDaemonReload') == 'yes':
        restore_running_ssh(root, control, values)
    else:
        require(stock_ssh(root, values), 'SSH service changed before recovery')
        restore_ssh(root, control, attempted)
    end_ssh(root)


def reconcile_only():
    root = Tree('/', lambda: preimport_trust(BOOTSTRAP_PATH), owner=0)
    try:
        if any(Path('/' + path).exists() for path in (SSH_PENDING, GUARDIAN_PENDING)):
            require(root.read(UNIT_PATH)[0] == UNIT)
            try:
                recover_ssh(root)
            finally:
                reconcile_guardian(root)
    finally:
        root.close()


def stock_ssh(root, values):
    return values.get('NeedDaemonReload') == 'no' and stock_ssh_files(root, values)


def stock_ssh_files(root, values):
    if (values.get('FragmentPath') != '/' + SSH_FRAGMENT
            or values.get('DropInPaths') not in ('', '/' + SSH_GUARD)):
        return False
    try:
        if values['DropInPaths'] and root.read(SSH_GUARD, 512)[0] != SSH_RULE:
            return False
        raw, _ = root.read(SSH_FRAGMENT, 16384)
    except (OSError, ValueError, RuntimeError):
        return False
    return hashlib.sha256(raw).hexdigest() == SSH_SHA256


def check_pending_ssh_files(root, control):
    """Check the on-disk unit search path independently of the stale cache."""
    paths = set(control('show', '--property=UnitPath', '--value').split())
    require({'/etc/systemd/system', '/run/systemd/system', '/usr/lib/systemd/system'} <= paths,
            'Unknown SSH unit search path')
    # A newly added override need not appear in the loaded DropInPaths.
    # Admit only our condition, the pinned fragment and the normal sshd alias.
    for directory in paths:
        require(directory.startswith('/') and '..' not in Path(directory).parts)
        base = Path(root.path) / directory[1:]
        for name in ('ssh.service', 'sshd.service'):
            path = base / name
            if path == Path(root.path) / SSH_FRAGMENT:
                continue
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            require(path == Path(root.path) / 'etc/systemd/system/sshd.service'
                    and stat.S_ISLNK(info.st_mode) and info.st_uid == root.owner
                    and os.readlink(path) == '/' + SSH_FRAGMENT, 'Unexpected SSH alias or unit')
        for name in ('service.d', 'ssh.service.d', 'sshd.service.d'):
            dropin = base / name
            try:
                info = dropin.lstat()
            except FileNotFoundError:
                continue
            require(stat.S_ISDIR(info.st_mode) and info.st_uid == root.owner and not info.st_mode & 0o022)
            for item in dropin.iterdir():
                if item.name.endswith('.conf'):
                    require(item == Path(root.path) / SSH_GUARD, 'Unexpected SSH override')


def restore_running_ssh(root, control, values):
    """Undo only next-boot enablement without reloading a running SSH alias."""
    require(values.get('ActiveState') == 'active' and values.get('Job') in ('', '0')
            and values.get('UnitFileState') in ('enabled', 'disabled')
            and int(values.get('MainPID', '0')) > 1
            and stock_ssh_files(root, values), 'Unrecognized SSH service during recovery')
    # Without a reload the manager may not have seen our condition yet.
    # Require the exact file on disk even when the cached list is empty.
    require(root.read(SSH_GUARD, 512)[0] == SSH_RULE, 'Unexpected SSH condition')
    check_pending_ssh_files(root, control)
    require(ssh_unit_state(control) == values, 'SSH service changed during recovery')
    control('--no-reload', 'disable', 'ssh.service')
    current = ssh_unit_state(control)
    require(current.get('UnitFileState') == 'disabled'
            and current.get('ActiveState') == 'active' and current.get('Job') in ('', '0')
            and current.get('MainPID') == values['MainPID']
            and current.get('LoadState') == 'loaded' and stock_ssh_files(root, current),
            'SSH startup rollback not confirmed')
    root.absent('etc/systemd/system/multi-user.target.wants/ssh.service')
    root.absent('etc/systemd/system/sshd.service')


def require_ssh_port_free():
    # An inactive unit can still have a live listener after an alias reload.
    check = subprocess.run(
        ['/usr/bin/ss', '-H', '-lnt', 'sport = :22'], env=ENVIRONMENT, check=True,
        stdin=subprocess.DEVNULL, capture_output=True, timeout=12,
    )
    require(not check.stdout.strip(), 'SSH port is in use while the service reports inactive')


class SSHRecoveryRequired(RuntimeError):
    """An SSH setting could not be safely restored and verified."""

def ssh_unit_state(control):
    fields = control('show', '--all', '--property=LoadState,ActiveState,UnitFileState,'
                     'FragmentPath,DropInPaths,NeedDaemonReload,Job,MainPID', 'ssh.service')
    return dict(line.split('=', 1) for line in fields.splitlines())

def restore_ssh(root, control, attempted):
    service = 'ssh.service'
    if not attempted:
        # Never stop or reload a pre-existing server or an unrelated listener.
        control('--no-reload', 'disable', service)
        return
    # A start can already be queued when the client reports a timeout.
    # Cancel it by stopping the same stock unit before changing its aliases.
    current = ssh_unit_state(control)
    require(current.get('LoadState') == 'loaded' and stock_ssh(root, current),
            'SSH unit changed during setup')
    try:
        control('stop', service)
    finally:
        control('disable', service)
    current = ssh_unit_state(control)
    require(current.get('ActiveState') == 'inactive' and current.get('Job') in ('', '0')
            and current.get('UnitFileState') == 'disabled'
            and current.get('LoadState') == 'loaded' and stock_ssh(root, current),
            'SSH rollback not confirmed')
    require_ssh_port_free()


@contextlib.contextmanager
def ssh_startup(root, plan, paired):
    """Apply the desktop default once. Never replace keys or change sshd policy."""
    if not paired or plan['schema'] != 3 or plan['release'] != FRESH_RELEASE:
        yield
        return
    # Debian synchronizes SSH with SysV startup links on both enable and rollback.
    control = unit_control(root, timeout=120)
    service = 'ssh.service'
    values = ssh_unit_state(control)
    active = values.get('ActiveState')
    if (values.get('LoadState') != 'loaded' or active not in ('active', 'inactive')
            or values.get('Job') not in ('', '0') or values.get('UnitFileState') != 'disabled'
            or values.get('DropInPaths') or not stock_ssh(root, values)
            or Path('/etc/ssh/sshd_not_to_be_run').exists()):
        # Preserve masked, preconfigured or unavailable services.
        yield
        return
    running = active == 'active'
    if not running:
        require_ssh_port_free()
    # Enabling ssh installs the sshd.service alias. Reloading it can lose
    # the running unit on Debian (bug 1142978). Preserve the live process.
    options = ('--no-reload',) if running else ()
    attempted = False
    begin_ssh(root, running)
    try:
        control(*options, 'enable', service)
        require(control('is-enabled', service) == 'enabled', 'SSH startup not enabled')
        if not running:
            # Enabling can reload unit metadata. Reconfirm identity and absence
            # of an existing start job before taking ownership of this start.
            check = ssh_unit_state(control)
            require(check.get('LoadState') == 'loaded' and check.get('ActiveState') == 'inactive'
                    and check.get('UnitFileState') == 'enabled' and check.get('Job') in ('', '0')
                    and stock_ssh(root, check), 'SSH state changed before start')
            require_ssh_port_free()
            journal(root, 'SSH_START_REQUESTED')
            attempted = True
            control('start', service)
        require(control('is-active', service) == 'active', 'SSH startup not confirmed')
        journal(root, 'SSH_STARTUP_ENABLED')
        yield
    except SetupSyncPending:
        # The marker may have reached disk. Do not guess which SSH state won.
        raise
    except BaseException:
        try:
            restore_ssh(root, control, attempted)
            end_ssh(root)
        except Exception as rollback:
            with contextlib.suppress(OSError, RuntimeError):
                journal(root, 'SSH_ROLLBACK_UNCONFIRMED')
            raise SSHRecoveryRequired('Check SSH on the local console') from rollback
        raise
    else:
        # The final marker commits the installation. An interrupted cleanup
        # is resumed by the service without rolling back the committed setting.
        try:
            end_ssh(root)
        except Exception as error:
            raise SSHCleanupPending('SSH cleanup needs recovery') from error


def install_usb_watch(root, installed):
    """Only called for a new card with an authenticated helper and commissioned gadget."""
    check_usb_destinations(root)
    # Product.read checks both files against the selected helper admission before writing.
    files = {dest: installed.read(name) for name, dest in USB_FILES.items()}
    root.mkdir(USB_LIB)
    for dest, data in files.items():
        root.new(dest, data, 0o644)

    control = unit_control(root)
    control("daemon-reload")
    properties = control("show", "--all", "--property=FragmentPath,DropInPaths,LoadState,ActiveState", USB_WATCH)
    require(dict(line.split("=", 1) for line in properties.splitlines()) == {
        "FragmentPath": "/" + USB_UNIT, "DropInPaths": "",
        "LoadState": "loaded", "ActiveState": "inactive",
    }, "Unexpected USB monitor unit")
    control("enable", USB_WATCH)
    try:
        require(control("is-enabled", USB_WATCH) == "enabled", "USB monitor not enabled")
        control("start", USB_WATCH)
        # The unit condition skips hosts without a USB device controller class.
        if Path("/sys/class/udc").is_dir():
            require(control("is-active", USB_WATCH) == "active", "USB monitor not active")
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        control("disable", "--now", USB_WATCH)
        raise


def install_account_runtime(root, plan):
    """Native inert Debian upgrade; never changes original deployed payloads."""
    if plan['schema'] != 3:
        return None
    raw = verify_account_package(root, plan)
    journal(root, 'ACCOUNT_RUNTIME_CLAIMED', release_sha256=plan['helper']['release']['sha256'])
    return apply_account_package(root, plan, raw)


def verify_account_package(root, plan):
    spec = plan['helper']
    raw, info = root.read(STATE + '/manager-admission.json')
    require(stat.S_IMODE(info.st_mode) == 0o400 and sha(raw) == spec['admission_sha256'])
    expected = helper_product(raw, spec['release'])
    helper_artifact('/' + STATE + '/manager-runtime.deb', spec['release'], expected)
    root.check()
    native_package_guard(root)
    from sd_install import fresh_inventory
    package_records(root, fresh_inventory() if plan['release'] == FRESH_RELEASE else CANDIDATE3_FILES)
    return raw


def apply_account_package(root, plan, raw):
    spec = plan['helper']
    subprocess.run(['/usr/bin/dpkg', '--install', '/' + STATE + '/manager-runtime.deb'],
                   env=ENVIRONMENT, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    installed = Product(Tree(str(APP), lambda: None, owner=0))
    try:
        require(installed.admission_bytes == raw, 'Installed account runtime differs')
        files = {'usr/lib/cloudstick-installer/' + n for n in installed.files}
        files.add('usr/lib/cloudstick-installer/setup/sd-admission.json')
        package_records(root, files | set(installed.external_files))
    finally:
        installed.close()
    result = subprocess.run(['/usr/bin/dpkg-query', '-W', '-f=${Status}\\t${Version}', 'cloudstick-installer'],
                            env=ENVIRONMENT, check=True, capture_output=True, timeout=30)
    require(result.stdout.decode().strip() == 'install ok installed\t' + spec['release']['version'],
            'Account runtime package status differs')
    native_package_guard(root)
    journal(root, 'ACCOUNT_RUNTIME_VERIFIED', version=spec['release']['version'])
    if plan['release'] == FRESH_RELEASE:
        installed = Product(Tree(str(APP), lambda: None, owner=0))
        try:
            require(installed.admission_bytes == raw, 'USB monitor admission differs')
            install_usb_watch(root, installed)
        finally:
            installed.close()
        journal(root, 'USB_MONITOR_ENABLED')
    return spec['release']['version']


def write_completion_receipt(root, plan, runtime):
    """Nonsecret root-protected receipt; never a substitute for functional tests."""
    if plan['schema'] != 3:
        return
    require(runtime == plan['helper']['release']['version'])
    value = {'schema':1, 'state':'LOCAL_COMMISSIONED', 'core_sha256':plan['release']['sha256'],
             'account_runtime_version':runtime, 'functional_tests':'pending'}
    root.new('var/lib/cloudstick-public-status/installation.json', canonical(value), 0o644)


def finish_setup(root, plan, runtime, status):
    # Never infer success from a receipt or a status rename alone.
    marker = FIRSTBOOT_STATUS + '/setup-complete'
    if plan['schema'] == 3:
        root.absent(marker)
    write_completion_receipt(root, plan, runtime)
    status.publish("completed")
    if plan['schema'] != 3:
        return
    parent, leaf = root.parent(marker)
    try:
        root.check()
        # Commit after both records are durable. No rollback after publication.
        # Loss of this empty directory on power failure blocks account setup.
        os.mkdir(leaf, 0o755, dir_fd=parent)
        try:
            os.fsync(parent)
        except OSError as error:
            raise SetupSyncPending("Setup write needs confirmation") from error
    finally:
        with contextlib.suppress(OSError):
            os.close(parent)


class FirstbootStatus:
    """Publish only a phase and boot identity, after the exclusive native claim."""

    def __init__(self, root):
        self.root = root
        self.boot_id = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        require(re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", self.boot_id),
                "Invalid boot identity")
        root.mkdir(FIRSTBOOT_STATUS, 0o755)
        self.previous = None
        self.phase = None

    def publish(self, phase, *, reason=None):
        require(self.phase not in ("completed", "recovery-required"),
                "Final first-boot status cannot be replaced")
        if phase != "recovery-required":
            next_stage = 0 if self.phase is None else STATUS_STAGES.index(self.phase) + 1
            require(next_stage < len(STATUS_STAGES) and phase == STATUS_STAGES[next_stage],
                    "Unexpected first-boot progress phase")
        self._save(phase, reason=reason)

    def waiting(self, busy):
        require(self.phase in ("packages", "account-runtime"))
        self._save(self.phase, busy=busy)

    def _save(self, phase, *, busy=False, reason=None):
        name = FIRSTBOOT_STATUS + "/status.json"
        data = {"schema": 1, "phase": phase, "boot": self.boot_id}
        if busy:
            data["waiting_packages"] = True
        if reason:
            require(phase == "recovery-required" and reason in ("package-busy", "package-error", "ssh-error", "ssh-unconfirmed"))
            data["reason"] = reason
        raw = canonical(data)
        if self.previous is None:
            self.root.absent(name)
        else:
            require(self.root.read(name, 512)[0] == self.previous, "First-boot status changed")
        self.root.new(name + ".pending", raw, 0o644)
        parent, leaf = self.root.parent(name)
        try:
            self.root.check()
            os.replace(leaf + ".pending", leaf, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            os.close(parent)
        require(self.root.read(name, 512)[0] == raw, "First-boot status did not persist")
        self.previous = raw
        self.phase = phase


def publish_pairing(root, boot):
    """Carry only the OS-generated host public key on personally held boot media."""
    try:
        raw, _ = root.read("etc/ssh/ssh_host_ed25519_key.pub", 512)
    except FileNotFoundError:
        return False
    match = re.fullmatch(rb"ssh-ed25519 ([A-Za-z0-9+/]{68})(?: [ -~]+)?\n?", raw)
    if not match:
        return False
    payload = base64.b64decode(match[1], validate=True)
    if not payload.startswith(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20") or len(payload) != 51:
        return False
    boot.new("CloudStick-pairing.pub", b"ssh-ed25519 " + match[1] + b"\n")
    return True


def preclaim_progress(root, phase):
    """Volatile hints only. Never populate the protected completion namespace."""
    root.check()
    directory = Path(root.path) / "run"
    info = directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == root.owner and not info.st_mode & 0o022)
    raw = canonical({"schema": 1, "phase": phase,
                     "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip()})
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
        tmp.write(raw)
        tmp.flush()
        os.fchmod(tmp.fileno(), 0o644)
    try:
        os.replace(tmp.name, directory / "cloudstick-startup.json")
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def recovery_reason(error, step):
    if isinstance(error, SSHRecoveryRequired):
        return "ssh-unconfirmed"
    if isinstance(error, PackageBusy):
        return "package-busy"
    if step == "ssh":
        return "ssh-error"
    if step == "packages" and isinstance(error, subprocess.SubprocessError):
        return "package-error"
    return None


def run():
    require(os.geteuid() == 0 and sys.flags.isolated and platform.machine() == "aarch64"
            and Path(__file__).absolute() == BOOTSTRAP_PATH / "sd_firstboot.py")
    preimport_trust(BOOTSTRAP_PATH)
    require(Path("/proc/device-tree/model").read_bytes().rstrip(b"\0").decode().startswith("Raspberry Pi Zero 2 W"))
    root = Tree("/", lambda: None, owner=0)
    boot = Tree("/boot/firmware", lambda: None, fat=True)
    try:
        product = BootstrapProduct(root)
        plan = json.loads(root.read(STATE + "/plan.json")[0])
        receipt = json.loads(root.read(STATE + "/receipt.json")[0])
        def recheck():
            portable_binding(plan["target"], collect_metadata())
            preimport_trust(BOOTSTRAP_PATH)
        root.recheck = boot.recheck = recheck

        def validate_ready():
            recheck()
            verify_saved(root, boot, product, plan, receipt)
            boot.absent("CloudStick-pairing.pub")
            root.absent("piusb.img")
            root.absent("var/lib/cloudstick-provision")
            root.absent("var/lib/cs-direct-installer-state")
            require(inert_installer(root) == plan["snapshot"]["inert_installer"])
            osinfo = dict(line.split("=", 1) for line in root.os_release().decode().splitlines() if "=" in line)
            require(osinfo.get("VERSION_ID", "").strip('"') == "13"
                    and osinfo.get("ID", "").strip('"') in ("debian", "raspbian"))
            native_detached()
            boot.absent("config.txt.cloudstick-new")
            native_fresh_readiness(root, plan)
            require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"])

        recheck()
        verify_staging(root, boot, product, plan, receipt)
        native_detached()
        if plan["release"] == FRESH_RELEASE:
            from sd_network import wait_online
            preclaim_progress(root, "connecting")
            if not wait_online():
                preclaim_progress(root, "offline")
                require(False, "Internet pending. Connect and restart to resume setup.")

        def progress(busy):
            preclaim_progress(root, "waiting-packages" if busy else "checking")

        progress(False)
        try:
            wait_for_packages(root, progress)
            validate_ready()
            if package_busy(root):
                raise PackageBusy("Package manager became busy during validation")
            claim_once(root, plan["digest"])
        except PackageBusy:
            preclaim_progress(root, "updater-timeout")
            raise
        except (OSError, RuntimeError, ValueError):
            preclaim_progress(root, "check")
            raise
        status = None
        step = None
        try:
            status = FirstbootStatus(root)
            status.publish("packages")
            wait_for_packages(root, status.waiting)
            step = "packages"
            package_state = package_ready(root, plan)
            step = None
            journal(root, "NATIVE_PACKAGE_READY", package_state=package_state)
            # Re-check the entire selected package before importing sibling code.
            require(inert_installer(root, installed_release=plan['release']) is not None)
            sys.path.extend([str(APP / "setup"), str(APP / "agent")])
            p = runpy.run_path(str(APP / "provision.py"))
            osinfo = p["read_os"]()
            require(osinfo.get("VERSION_ID", "").strip('"') == "13"
                    and osinfo.get("ID", "").strip('"') in ("debian", "raspbian"))
            p["detached"](allow_no_udc=True)
            require(not Path("/sys/module/g_mass_storage").exists())
            from sd_provision import provision_prepared
            status.publish("commissioning")
            filen = provision_prepared(p, root, plan,
                                      lambda: required_dependencies(plan, root),
                                      lambda: prepare_filen(plan, root))
            status.publish("account-runtime")
            wait_for_packages(root, status.waiting)
            step = "packages"
            runtime = install_account_runtime(root, plan)
            step = None
            with guardian_startup(root, plan):
                journal(root, "COMMISSIONED", plan_digest=plan["digest"], account_cloud_pending=True)
                paired = publish_pairing(root, boot)
                step = "ssh"
                with ssh_startup(root, plan, paired):
                    step = None
                    finish_setup(root, plan, runtime, status)
            return {"status": "SD_LOCAL_COMMISSIONED", "boot_verified": True,
                    "commissioned": True, "account_cloud_pending": True,
                    "package_state": package_state, "filen": filen, "account_runtime": runtime}
        except BaseException as error:
            with contextlib.suppress(OSError, RuntimeError):
                journal(root, "FIRSTBOOT_REVIEW_REQUIRED", plan_digest=plan["digest"])
            if status is not None:
                with contextlib.suppress(OSError, RuntimeError, ValueError):
                    status.publish("recovery-required", reason=recovery_reason(error, step))
            return {"status": "SD_REVIEW_REQUIRED", "automatic_retry": False,
                    "commissioned": None, "account_cloud_pending": True}
    finally:
        root.close()
        boot.close()


if __name__ == "__main__":
    try:
        os.umask(0o077)
        if sys.argv[1:] or Path('/' + STATE + '/FIRSTBOOT_CLAIMED.json').exists():
            reconcile_only()
            raise SystemExit(0)
        result = run()
        raise SystemExit(0 if result["status"] == "SD_LOCAL_COMMISSIONED" else 1)
    except (OSError, RuntimeError, ValueError, KeyboardInterrupt):
        raise SystemExit(1) from None

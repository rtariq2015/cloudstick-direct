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
from pathlib import Path

BOOTSTRAP_PATH = Path("/usr/lib/cloudstick-sd-bootstrap")
FIXED_FILES = {"sd_firstboot.py", "sd_install.py", "sd_target.py", "sd_provision.py"}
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
        if (len(sys.argv) != 1 or os.geteuid() != 0 or not sys.flags.isolated
                or Path(__file__).absolute() != BOOTSTRAP_PATH / "sd_firstboot.py"):
            raise RuntimeError("Isolated installed bootstrap required")
        preimport_trust(BOOTSTRAP_PATH)
        os.environ.clear()
        os.environ.update(ENVIRONMENT)
    except (OSError, ValueError, RuntimeError):
        raise SystemExit(1) from None
    sys.path.insert(0, str(BOOTSTRAP_PATH))

from sd_target import Tree, canonical, collect_metadata, digest, require
from sd_install import (APP, CAPACITY, STATE, BOOTSTRAP, PACKAGE_PATH, FRESH_RELEASE, pinned_release,
                        UNIT_PATH, LINK_PATH, FIRSTBOOT_STATUS, APT_SOURCES, apt_trust, dpkg_trust,
                        native_package_guard, native_trigger_inventory, native_fresh_readiness, inert_installer, bootstrap_inventory,
                        bootstrap_bytes, journal, os_mount_bindings, sha, validate_plan,
                        verify_artifact, verify_enable_link)
from sd_install import ARCHIVE_CAP, helper_artifact, helper_product, Product, package_records, CANDIDATE3_FILES

UNIT = b"""[Unit]
Description=CloudStick prepared card one-use native provisioning
After=local-fs.target network-online.target
Wants=network-online.target
ConditionPathExists=/var/lib/cloudstick-sd-install/OFFLINE_PREPARED.json
ConditionPathExists=!/var/lib/cloudstick-sd-install/FIRSTBOOT_CLAIMED.json

[Service]
Type=oneshot
User=root
UMask=0077
ExecStart=/usr/bin/python3 -I -B /usr/lib/cloudstick-sd-bootstrap/sd_firstboot.py
Restart=no
TimeoutStartSec=3600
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
    require(native_package_guard(root) == plan["snapshot"]["dpkg_trust"])
    require(native_trigger_inventory(root) == plan["snapshot"]["trigger_trust"], "Triggers/apt state changed")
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
    """Pure image postcondition shared with synthetic metadata tests."""
    require(info.st_dev == root_device
            and stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
            and not info.st_mode & 0o077 and info.st_size == CAPACITY
            and info.st_ino == receipt["image"]["inode"]
            and receipt["image"]["size"] == CAPACITY)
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


def install_account_runtime(root, plan):
    """Native inert Debian upgrade; never changes original deployed payloads."""
    if plan['schema'] != 3:
        return None
    spec = plan['helper']
    raw, info = root.read(STATE + '/manager-admission.json')
    require(stat.S_IMODE(info.st_mode) == 0o400 and sha(raw) == spec['admission_sha256'])
    expected = helper_product(raw, spec['release'])
    helper_artifact('/' + STATE + '/manager-runtime.deb', spec['release'], expected)
    root.check()
    native_package_guard(root)
    package_records(root, CANDIDATE3_FILES)
    journal(root, 'ACCOUNT_RUNTIME_CLAIMED', release_sha256=spec['release']['sha256'])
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
    return spec['release']['version']


def write_completion_receipt(root, plan, runtime):
    """Nonsecret root-protected receipt; never a substitute for functional tests."""
    if plan['schema'] != 3:
        return
    require(runtime == plan['helper']['release']['version'])
    value = {'schema':1, 'state':'LOCAL_COMMISSIONED', 'core_sha256':plan['release']['sha256'],
             'account_runtime_version':runtime, 'functional_tests':'pending'}
    root.new('var/lib/cloudstick-public-status/installation.json', canonical(value), 0o644)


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

    def publish(self, phase):
        require(self.phase not in ("completed", "recovery-required"),
                "Final first-boot status cannot be replaced")
        if phase != "recovery-required":
            next_stage = 0 if self.phase is None else STATUS_STAGES.index(self.phase) + 1
            require(next_stage < len(STATUS_STAGES) and phase == STATUS_STAGES[next_stage],
                    "Unexpected first-boot progress phase")
        name = FIRSTBOOT_STATUS + "/status.json"
        raw = canonical({"schema": 1, "phase": phase, "boot": self.boot_id})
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
        claim_once(root, plan["digest"])
        status = None
        try:
            status = FirstbootStatus(root)
            status.publish("packages")
            package_state = package_ready(root, plan)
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
            runtime = install_account_runtime(root, plan)
            journal(root, "COMMISSIONED", plan_digest=plan["digest"], account_cloud_pending=True)
            publish_pairing(root, boot)
            write_completion_receipt(root, plan, runtime)
            status.publish("completed")
            return {"status": "SD_LOCAL_COMMISSIONED", "boot_verified": True,
                    "commissioned": True, "account_cloud_pending": True,
                    "package_state": package_state, "filen": filen, "account_runtime": runtime}
        except BaseException:
            with contextlib.suppress(OSError, RuntimeError):
                journal(root, "FIRSTBOOT_REVIEW_REQUIRED", plan_digest=plan["digest"])
            if status is not None:
                with contextlib.suppress(OSError, RuntimeError, ValueError):
                    status.publish("recovery-required")
            return {"status": "SD_REVIEW_REQUIRED", "automatic_retry": False,
                    "commissioned": None, "account_cloud_pending": True}
    finally:
        root.close()
        boot.close()


if __name__ == "__main__":
    try:
        os.umask(0o077)
        result = run()
        raise SystemExit(0 if result["status"] == "SD_LOCAL_COMMISSIONED" else 1)
    except (OSError, RuntimeError, ValueError, KeyboardInterrupt):
        raise SystemExit(1) from None

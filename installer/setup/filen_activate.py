#!/usr/bin/env python3
"""Protected native Filen installation and authentication."""

import json
import os
import pwd
import re
import runpy
import stat
import subprocess
import sys
import tempfile

from pathlib import Path

from engine import inspect_host
from recovery import load_checkpoint

from privileged_helper import (
    verify_trusted_tree,
    require_completed_local_installation,
)

from filen_download import download_verified
from filen_deploy import deploy_binary
from filen_install import verify_binary

from filen_service import (
    render_service,
    validate_destination,
)

TRUSTED_ROOT = Path("/usr/lib/cloudstick-installer")
INSTALL_DIR = Path("/opt/cloudstick-filen")

CHECKPOINT = Path(
    "/var/lib/cs-direct-installer-state"
)

PROFILE_ROOT = Path(
    "/home/pi/cloudstick-filen"
)

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/root",
    "LANG": "C.UTF-8",
}


class FilenActivationBlocked(RuntimeError):
    pass


class UsbAttached(FilenActivationBlocked):
    """The protected disconnection check did not pass."""


class UsbSourceUnavailable(FilenActivationBlocked):
    """The protected read-only source was not confirmed."""


def check_root_directory(path):
    info = path.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != 0
        or info.st_mode & 0o022
    ):
        raise FilenActivationBlocked(
            "Unsafe system directory: " + str(path)
        )


def require_ssh_console():
    """Admit only interactive OpenSSH ancestry for explicit Filen account setup.

    Host-key verification is the connecting client's responsibility. Environment
    variables are not evidence: sudo and the helper deliberately clear them.
    No credentials or process command lines are inspected here.
    """
    if not sys.stdin.isatty() or not re.fullmatch(
        r"/dev/pts/[0-9]+", os.ttyname(sys.stdin.fileno())
    ):
        raise FilenActivationBlocked("Interactive SSH terminal required")

    pid = os.getpid()
    seen = set()
    for _ in range(64):
        if pid <= 1 or pid in seen:
            break
        seen.add(pid)
        parent = Path(f"/proc/{pid}")
        executable = os.readlink(parent / "exe")
        if executable in (
            "/usr/sbin/sshd",
            "/usr/lib/openssh/sshd-session",
            "/usr/lib/openssh/sshd-auth",
        ):
            info = (parent / "exe").stat()
            if (
                stat.S_ISREG(info.st_mode)
                and info.st_uid == 0
                and not info.st_mode & 0o022
            ):
                return
            raise FilenActivationBlocked("Untrusted SSH server executable")
        fields = (parent / "status").read_text().splitlines()
        pid = int(next(line.split(":", 1)[1].strip()
                       for line in fields if line.startswith("PPid:")))
    raise FilenActivationBlocked("OpenSSH session ancestry required")


def require_local_desktop():
    """Require the active, physical pi desktop, not an SSH or remote session."""
    if os.geteuid() != 0 or not sys.flags.isolated:
        raise FilenActivationBlocked("Administrator authorization required")
    result = subprocess.run(
        ["/usr/bin/loginctl", "show-session", "self", "-p", "Active", "-p", "Remote",
         "-p", "User", "-p", "Seat", "-p", "Type"],
        env={"PATH": "/usr/bin:/bin", "LANG": "C"}, stdin=subprocess.DEVNULL,
        capture_output=True, check=True, text=True, timeout=8)
    fields = dict(row.split("=", 1) for row in result.stdout.splitlines())
    if (fields.pop("Type", "") not in ("wayland", "x11") or
            fields != {"Active": "yes", "Remote": "no", "User": "1000", "Seat": "seat0"}):
        raise FilenActivationBlocked("Use the active local Pi desktop")


def verify_local_installation(*, ssh_account_setup=False, desktop_account_setup=False):
    for directory in (
        Path("/"),
        Path("/var"),
        Path("/var/lib"),
        CHECKPOINT,
    ):
        check_root_directory(directory)

    require_completed_local_installation(
        CHECKPOINT,
        load_checkpoint,
    )

    host = inspect_host()

    for name in (
        "Supported Raspberry Pi",
        "Supported operating system",
        "Required Pi account",
        "Systemd available",
    ):
        if host["checks"].get(name) is not True:
            raise FilenActivationBlocked(
                "Requirement failed: " + name
            )

    provision = runpy.run_path(
        str(TRUSTED_ROOT / "provision.py")
    )

    marker = provision["ROOT"] / provision["MARKER"]

    check_root_directory(marker)

    state = marker / "state.json"

    info = state.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != 0
        or info.st_mode & 0o077
        or info.st_nlink != 1
        or info.st_size > 1048576
    ):
        raise FilenActivationBlocked(
            "Unsafe local commissioning record"
        )

    record = json.loads(state.read_text())

    if record.get("state") != "LOCAL_COMMISSIONED":
        raise FilenActivationBlocked(
            "Local commissioning not completed"
        )

    if ssh_account_setup:
        require_ssh_console()
    elif desktop_account_setup:
        require_local_desktop()
    else:
        provision["physical_console"]()
    verify_backup_storage(provision)


def verify_backup_storage(provision):
    try:
        provision["detached"]()
    except (RuntimeError, OSError) as exc:
        raise UsbAttached("USB disconnection not confirmed") from exc
    try:
        verify_usb_source()
    except (FilenActivationBlocked, OSError, subprocess.SubprocessError) as exc:
        raise UsbSourceUnavailable("USB source not confirmed") from exc


def verify_usb_source():
    fields = subprocess.run(
        [
            "/usr/bin/findmnt",
            "-rn",
            "-M",
            "/mnt/cloudstick_ro",
            "-o",
            "SOURCE,FSTYPE,OPTIONS",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
        env=ENVIRONMENT,
    ).stdout.strip().split()

    if (
        len(fields) != 3
        or fields[1] != "vfat"
        or "ro" not in fields[2].split(",")
        or "rw" in fields[2].split(",")
    ):
        raise FilenActivationBlocked(
            "Read-only USB mount not verified"
        )

    backing = subprocess.run(
        [
            "/usr/sbin/losetup",
            "-n",
            "-O",
            "BACK-FILE",
            fields[0],
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
        env=ENVIRONMENT,
    ).stdout.strip()

    if backing != "/piusb.img":
        raise FilenActivationBlocked(
            "Unexpected USB backing image"
        )


def run_as_pi(code, timeout=600, *, result_fd=None):
    account = pwd.getpwnam("pi")

    if (
        account.pw_uid != 1000
        or account.pw_gid != 1000
        or account.pw_dir != "/home/pi"
    ):
        raise FilenActivationBlocked(
            "Unexpected Pi user account"
        )

    subprocess.run(
        [
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            (
                "import sys; "
                "sys.path.insert(0, "
                "'/usr/lib/cloudstick-installer/setup'); "
                + code
            ),
        ],
        stdout=result_fd,
        user=1000,
        group=1000,
        extra_groups=[],
        umask=0o077,
        cwd="/",
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": "/home/pi",
            "LANG": "C.UTF-8",
        },
        check=True,
        timeout=timeout,
    )


def create_native_profile():
    run_as_pi(
        "from filen_profile import create_profile; "
        "create_profile("
        "'/home/pi/cloudstick-filen', "
        "allow_pi_home=True)"
    )


def authenticate_native_profile():
    run_as_pi(
        "import os, subprocess; "
        "from pathlib import Path; "
        "from filen_auth import "
        "authentication_command, "
        "authentication_environment, "
        "verification_command, "
        "verify_auth_file; "
        "from filen_service import AUTH; "
        "assert not os.path.lexists(AUTH); "
        "subprocess.run("
        "authentication_command(), "
        "env=authentication_environment(), "
        "check=True, timeout=480); "
        "verify_auth_file(Path(AUTH), 1000); "
        "subprocess.run("
        "verification_command(), "
        "env=authentication_environment(), "
        "stdout=subprocess.DEVNULL, "
        "check=True, timeout=60)"
    )


def require_fresh_filen():
    protected = (
        INSTALL_DIR,
        PROFILE_ROOT,
        Path(
            "/etc/systemd/system/"
            "cloudstick-filen-usb.service"
        ),
    )

    for path in protected:
        if os.path.lexists(path):
            raise FilenActivationBlocked(
                "Existing Filen state protected: "
                + str(path)
            )


def install_filen(destination):
    destination = validate_destination(destination)

    if os.geteuid() != 0:
        raise FilenActivationBlocked(
            "Administrator privileges required"
        )

    if not sys.flags.isolated:
        raise FilenActivationBlocked(
            "Isolated Python execution required"
        )

    if Path(__file__).resolve().parent != (
        TRUSTED_ROOT / "setup"
    ):
        raise FilenActivationBlocked(
            "Trusted installer required"
        )

    verify_trusted_tree()

    verify_local_installation()

    check_root_directory(Path("/opt"))
    require_fresh_filen()

    print("Native Filen installation")
    print("Source: /mnt/cloudstick_ro")
    print("Destination:", destination)
    print("Backup will remain disabled.")
    print(
        "Authentication exports a persistent private "
        "Filen credential file."
    )

    if input(
        "Type INSTALL-NATIVE-FILEN: "
    ).strip() != "INSTALL-NATIVE-FILEN":
        raise FilenActivationBlocked(
            "Installation not authorized"
        )

    verify_local_installation()
    require_fresh_filen()

    with tempfile.TemporaryDirectory(
        prefix="cloudstick-filen-install-"
    ) as td:

        source = download_verified(Path(td))

        INSTALL_DIR.mkdir(mode=0o755)

        binary = deploy_binary(
            source,
            INSTALL_DIR,
        )

        verify_binary(binary)

    print("PASS: Native Filen executable installed")

    create_native_profile()

    print("PASS: Private Pi profile created")

    staged_unit = (
        INSTALL_DIR / "cloudstick-filen-usb.service"
    )

    fd = os.open(
        staged_unit,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "w") as handle:
        handle.write(render_service(destination))
        handle.flush()
        os.fsync(handle.fileno())

    print("PASS: Backup service staged")

    print(
        "Filen credentials are entered directly "
        "into its native authentication program."
    )

    if input(
        "Type AUTHENTICATE-FILEN: "
    ).strip() != "AUTHENTICATE-FILEN":
        print("Authentication deferred")
        return

    authenticate_native_profile()

    print("PASS: Authentication command completed")
    print("PASS: Private credential file verified")
    print("PASS: Native identity check completed")
    print("Backup service remains disabled")
    print("No automatic upload authorized")


def resume_filen_authentication(*, via_ssh=False):
    from filen_service import AUTH, BINARY

    if os.geteuid() != 0:
        raise FilenActivationBlocked(
            "Administrator privileges required"
        )

    if not sys.flags.isolated:
        raise FilenActivationBlocked(
            "Isolated Python execution required"
        )

    if Path(__file__).resolve().parent != (
        TRUSTED_ROOT / "setup"
    ):
        raise FilenActivationBlocked(
            "Trusted installer required"
        )

    verify_trusted_tree()
    verify_local_installation(ssh_account_setup=via_ssh)

    for directory in (
        Path("/opt"),
        INSTALL_DIR,
    ):
        check_root_directory(directory)

    binary = Path(BINARY)
    info = binary.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != 0
        or info.st_mode & 0o022
        or info.st_nlink != 1
    ):
        raise FilenActivationBlocked(
            "Unsafe installed executable"
        )

    verify_binary(binary)

    staged = (
        INSTALL_DIR / "cloudstick-filen-usb.service"
    )

    info = staged.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != 0
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_nlink != 1
    ):
        raise FilenActivationBlocked(
            "Unsafe staged service"
        )

    if os.path.lexists(
        "/etc/systemd/system/cloudstick-filen-usb.service"
    ):
        raise FilenActivationBlocked(
            "Installed service requires separate review"
        )

    if os.path.lexists(AUTH):
        raise FilenActivationBlocked(
            "Existing credentials protected. "
            "Do not overwrite authentication."
        )

    print("Continue native Filen authentication")
    print("Existing synchronization history preserved")
    print("Backup remains disabled")

    confirmation = "yes" if via_ssh else "AUTHENTICATE-FILEN"
    prompt = ("Sign this Pi into Filen? Type yes: " if via_ssh
              else "Type AUTHENTICATE-FILEN: ")
    if input(prompt).strip() != confirmation:
        raise FilenActivationBlocked("Authentication not authorized")

    verify_local_installation(ssh_account_setup=via_ssh)
    verify_binary(binary)

    # Inspect user-owned profile directories only
    # while running under the unprivileged Pi account.
    run_as_pi(
        "from pathlib import Path; "
        "from filen_profile import "
        "check_private_directory, DIRECTORIES; "
        "root = Path('/home/pi/cloudstick-filen'); "
        "check_private_directory(root); "
        "[check_private_directory(root / name) "
        "for name in DIRECTORIES]"
    )

    authenticate_native_profile()

    print("PASS: Native authentication completed")
    print("Backup service remains disabled")
    print("No file upload authorized")


UNIT = "cloudstick-filen-usb.service"
UNIT_PATH = Path("/etc/systemd/system") / UNIT


def system_command(*arguments, timeout=90):
    return subprocess.run(
        list(arguments),
        cwd="/",
        env=ENVIRONMENT,
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    ).stdout.strip()


def verified_service_configuration():
    import re

    check_root_directory(Path("/opt"))
    check_root_directory(INSTALL_DIR)

    binary = INSTALL_DIR / "filen"
    info = binary.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != 0
        or info.st_mode & 0o022
        or info.st_nlink != 1
        or not info.st_mode & 0o111
    ):
        raise FilenActivationBlocked(
            "Unsafe Filen executable"
        )

    verify_binary(binary)

    staged = INSTALL_DIR / UNIT
    info = staged.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != 0
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_nlink != 1
        or info.st_size > 16384
    ):
        raise FilenActivationBlocked(
            "Unsafe staged service"
        )

    content = staged.read_text()

    matches = re.findall(
        r"/setup/protected/worker\.py "
        r"(/[A-Za-z0-9_/-]+)",
        content,
    )

    if len(matches) != 1:
        raise FilenActivationBlocked(
            "Unexpected backup configuration"
        )

    destination = validate_destination(matches[0])

    if content != render_service(destination):
        raise FilenActivationBlocked(
            "Service configuration was modified"
        )

    return destination, content


def verify_native_authentication():
    run_as_pi(
        "import subprocess; "
        "from pathlib import Path; "
        "from filen_auth import "
        "verify_auth_file, "
        "verification_command, "
        "authentication_environment; "
        "from filen_service import AUTH; "
        "verify_auth_file(Path(AUTH), 1000); "
        "subprocess.run("
        "verification_command(), "
        "env=authentication_environment(), "
        "stdout=subprocess.DEVNULL, "
        "check=True, timeout=60)"
    )


def require_service_absent():
    if os.path.lexists(UNIT_PATH):
        raise FilenActivationBlocked(
            "Existing backup service protected"
        )

    state = system_command(
        "/usr/bin/systemctl",
        "show",
        UNIT,
        "--property=LoadState",
        "--value",
    )

    if state != "not-found":
        raise FilenActivationBlocked(
            "Existing systemd service detected"
        )


def activate_filen_backup(*, via_ssh=False, graphical_review=None, desktop=False):
    if desktop and (via_ssh or graphical_review is None):
        raise FilenActivationBlocked("Explicit desktop review required")
    if os.geteuid() != 0:
        raise FilenActivationBlocked(
            "Administrator privileges required"
        )

    if not sys.flags.isolated:
        raise FilenActivationBlocked(
            "Isolated Python execution required"
        )

    if Path(__file__).resolve().parent != (
        TRUSTED_ROOT / "setup"
    ):
        raise FilenActivationBlocked(
            "Trusted installer required"
        )

    verify_trusted_tree()
    if desktop:
        verify_local_installation(desktop_account_setup=True)
    else:
        verify_local_installation(ssh_account_setup=via_ssh)

    for directory in (
        Path("/"),
        Path("/etc"),
        Path("/etc/systemd"),
        Path("/etc/systemd/system"),
    ):
        check_root_directory(directory)

    require_service_absent()

    destination, content = (
        verified_service_configuration()
    )

    verify_native_authentication()

    print("Native Filen automatic backup")
    print("Source: /mnt/cloudstick_ro")
    print("Destination:", destination)
    print("Mode: Local Backup")
    print("Continuous backup: enabled")
    print("Minimum quiet period: 300 seconds (5 minutes)")
    print("Scan target: 30 seconds between transfers")
    print("Safely eject CloudStick after copying. Keep the cable connected. Only CloudStick should write to this Filen folder.")
    print("Development qualification only.")
    print("Use synthetic test files only.")
    print("Live mount-loss recovery is not qualified.")

    confirmation = "yes" if via_ssh else "ENABLE-FILEN-TEST-BACKUP"
    prompt = ("Enable uploads to the destination above? Type yes: " if via_ssh
              else "Type ENABLE-FILEN-TEST-BACKUP: ")
    if graphical_review is not None and (via_ssh or desktop):
        graphical_review(destination)
        consent = confirmation
    else:
        consent = input(prompt).strip()

    if consent != confirmation:
        raise FilenActivationBlocked(
            "Backup activation not authorized"
        )

    if desktop:
        verify_local_installation(desktop_account_setup=True)
    else:
        verify_local_installation(ssh_account_setup=via_ssh)
    require_service_absent()

    if verified_service_configuration() != (
        destination, content
    ):
        raise FilenActivationBlocked(
            "Backup configuration changed"
        )

    system_command(
        "/usr/bin/systemd-analyze",
        "verify",
        str(INSTALL_DIR / UNIT),
    )

    fd = os.open(
        UNIT_PATH,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW,
        0o644,
    )

    with os.fdopen(fd, "w") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())

    directory_fd = os.open(
        UNIT_PATH.parent,
        os.O_RDONLY
        | os.O_DIRECTORY
        | os.O_NOFOLLOW,
    )

    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    try:
        system_command(
            "/usr/bin/systemctl",
            "daemon-reload",
        )

        verify_usb_source()

        system_command(
            "/usr/bin/systemctl",
            "enable",
            "--now",
            UNIT,
        )

        state = system_command(
            "/usr/bin/systemctl",
            "is-active",
            UNIT,
        )

        if state != "active":
            raise FilenActivationBlocked(
                "Backup service not active"
            )

        enabled = system_command(
            "/usr/bin/systemctl",
            "is-enabled",
            UNIT,
        )

        if enabled != "enabled":
            raise FilenActivationBlocked(
                "Automatic startup not verified"
            )

    except BaseException:
        for operation in ("stop", "disable"):
            try:
                system_command(
                    "/usr/bin/systemctl",
                    operation,
                    UNIT,
                )
            except Exception:
                print(
                    "WARNING: Manual service review required",
                    file=sys.stderr,
                )

        raise

    print("PASS: Native Filen service active")
    print("PASS: Automatic startup enabled")
    print("Cloud file transfer verification still required")
    print("Website integration is not required")

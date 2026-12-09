#!/usr/bin/env python3
"""Protected native Filen installation and authentication."""

import json
import os
import pwd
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


def verify_local_installation():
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

    provision["physical_console"]()
    provision["detached"]()

    verify_usb_source()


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


def run_as_pi(code, timeout=600):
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


def resume_filen_authentication():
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
    verify_local_installation()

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

    if input(
        "Type AUTHENTICATE-FILEN: "
    ).strip() != "AUTHENTICATE-FILEN":
        raise FilenActivationBlocked(
            "Authentication not authorized"
        )

    verify_local_installation()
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

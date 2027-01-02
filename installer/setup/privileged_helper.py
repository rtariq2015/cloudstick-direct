#!/usr/bin/python3
"""Restricted local-console provisioning entry point.

Development candidate. Requires installation into
the protected system application directory.
"""

import argparse
import fcntl
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

TRUSTED_ROOT = Path("/usr/lib/cloudstick-installer")
HELPER = TRUSTED_ROOT / "setup/privileged_helper.py"

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/root",
    "LANG": "C.UTF-8",
}


class InstallationBlocked(RuntimeError):
    pass


def check_metadata(info, directory=False):
    expected = (
        stat.S_ISDIR if directory else stat.S_ISREG
    )

    if not expected(info.st_mode):
        raise InstallationBlocked(
            "Unexpected trusted file type"
        )

    if info.st_uid != 0:
        raise InstallationBlocked(
            "Trusted component is not root-owned"
        )

    if info.st_mode & 0o022:
        raise InstallationBlocked(
            "Trusted component is writable by others"
        )


def verify_trusted_tree():
    if Path(__file__).absolute() != HELPER:
        raise InstallationBlocked(
            "Execution from development workspace blocked"
        )

    for path in (
        Path("/"),
        Path("/usr"),
        Path("/usr/lib"),
        TRUSTED_ROOT,
    ):
        check_metadata(
            path.lstat(), directory=True
        )

    def traversal_error(error):
        raise InstallationBlocked(
            "Trusted directory inspection failed"
        ) from error

    for directory, dirs, files in os.walk(
        TRUSTED_ROOT,
        followlinks=False,
        onerror=traversal_error,
    ):
        parent = Path(directory)

        for name in dirs:
            check_metadata(
                (parent / name).lstat(),
                directory=True,
            )

        for name in files:
            check_metadata(
                (parent / name).lstat()
            )


def build_command(operation, folder=None):
    command = [
        "/usr/bin/python3",
        "-I",
        "-B",
        str(TRUSTED_ROOT / "provision.py"),
    ]

    if operation == "prepare-device":
        if not isinstance(folder, str):
            raise InstallationBlocked(
                "Shared folder required"
            )

        if not re.fullmatch(
            r"[A-Za-z0-9_-]{1,64}", folder
        ):
            raise InstallationBlocked(
                "Invalid shared folder"
            )

        reserved = {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }

        if folder.upper() in reserved:
            raise InstallationBlocked(
                "Reserved shared folder name"
            )

        command.extend([
            "prepare",
            "--shared-folder",
            folder,
        ])

    elif operation == "commission-device":
        if folder is not None:
            raise InstallationBlocked(
                "Prepared configuration cannot change"
            )

        command.append("commission")

    else:
        raise InstallationBlocked(
            "Unsupported privileged operation"
        )

    return command


RECOVERY_PATHS = (
    Path("/var/lib/cs-direct-installer-state"),
    Path("/var/lib/cloudstick-installer-state"),
)


def check_recovery_state():
    for path in RECOVERY_PATHS:
        if os.path.lexists(path):
            raise InstallationBlocked(
                "Previous installation state detected. "
                "Local recovery review required."
            )


CARD_PATHS = (
    Path('/var/lib/cloudstick-sd-install'),
    Path('/usr/lib/cloudstick-sd-bootstrap'),
    Path('/etc/systemd/system/cloudstick-sd-finalize.service'),
    Path('/var/lib/cs-direct-firstboot-status'),
    Path('/var/lib/cloudstick-public-status/installation.json'),
)


def require_card_completion():
    """Keep non-card installs on their existing local commissioning checks."""

    def command(args):
        return subprocess.run(args, env=ENVIRONMENT, stdin=subprocess.DEVNULL,
                              capture_output=True, check=True, text=True, timeout=10).stdout.strip()

    try:
        for path in CARD_PATHS:
            try:
                path.lstat()
            except FileNotFoundError:
                continue
            break
        else:
            return
        # The SSH entry runs as an isolated script after verify_trusted_tree.
        # Python -I does not add the script's directory to the import path.
        sys.path.insert(0, str(HELPER.parent))
        try:
            from card_completion import first_boot_status, installation_receipt
        finally:
            sys.path.pop(0)
        version = command(['/usr/bin/dpkg-query', '-W', '-f=${Version}', 'cloudstick-installer'])
        if not re.fullmatch(r'[0-9][A-Za-z0-9.+:~-]{0,63}', version):
            raise InstallationBlocked("Cannot confirm installed version")
        receipt = installation_receipt(version)
        if first_boot_status(receipt, command) == 'locally-installed':
            return
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise InstallationBlocked("Cannot verify prepared card") from error
    raise InstallationBlocked("Prepared card setup incomplete. Keep the card for recovery.")


def require_completed_local_installation(
    directory,
    load_record,
):
    record = load_record(directory)

    if not isinstance(record, dict):
        raise InstallationBlocked(
            "Completed local installation required"
        )

    if (
        record.get("stage") != "commission"
        or record.get("state") != "COMPLETED"
    ):
        raise InstallationBlocked(
            "Local installation is incomplete. "
            "Recovery review required."
        )

    require_card_completion()
    return record


def execute(operation, folder=None, tailscale_mode=None, *, desktop=False):
    if os.geteuid() != 0:
        raise InstallationBlocked(
            "Administrator authorization required"
        )

    if not sys.flags.isolated:
        raise InstallationBlocked(
            "Isolated Python execution required"
        )

    verify_trusted_tree()

    if tailscale_mode is not None and (
        operation not in ("install-local", "install-core")
        or tailscale_mode not in ("local", "connect")
    ):
        raise InstallationBlocked("Invalid Tailscale selection")

    if not sys.stdin.isatty():
        raise InstallationBlocked(
            "Interactive local console required"
        )

    if desktop:
        if (operation not in ("guide-filen", "guide-private", "guide-website", "guide-name") or folder is not None
                or os.environ.get("PKEXEC_UID") != "1000"):
            raise InstallationBlocked("Only approved local desktop actions are available")
        commands = [["/usr/bin/python3", "-I", "-B", "-c",
                     "import sys; sys.path.insert(0, '/usr/lib/cloudstick-installer/setup'); "
                     "from account_setup import desktop_guide; desktop_guide(sys.argv[1])", operation]]
    elif operation == "install-dependencies":
        if folder is not None:
            raise InstallationBlocked(
                "Dependency installation takes no folder"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from package_install import install_packages; "
            "install_packages()",
        ]]

    elif operation == "configure-usb-boot":
        if folder is not None:
            raise InstallationBlocked(
                "Boot configuration takes no folder"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from boot_install import configure_boot; "
            "configure_boot()",
        ]]

    elif operation == "install-tailscale":
        if folder is not None:
            raise InstallationBlocked(
                "Tailscale installation takes no folder"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from tailscale_install import install_tailscale; "
            "install_tailscale()",
        ]]

    elif operation in ("boot-desktop", "boot-headless"):
        if folder is not None:
            raise InstallationBlocked("Boot mode takes no folder")
        commands = [[
            "/usr/bin/python3", "-I", "-B", "-c",
            "import sys; sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from boot_mode import configure; configure(sys.argv[1])",
            operation.removeprefix("boot-"),
        ]]

    elif operation in ("authenticate-tailscale-ssh", "authenticate-tailscale-gui-ssh", "guide-filen", "guide-check", "guide-sample", "guide-private", "guide-website", "prepare-filen-folder-ssh"):
        if folder is not None:
            raise InstallationBlocked("Account setup takes no caller destination")
        function = {
            "authenticate-tailscale-ssh": "connect_tailscale",
            "authenticate-tailscale-gui-ssh": "connect_tailscale_graphically",
            "guide-filen": "guided_filen",
            "guide-check": "check_cloud",
            "guide-sample": "check_sample",
            "guide-private": "guided_private",
            "guide-website": "guided_website",
            "prepare-filen-folder-ssh": "prepare_filen_folder",
        }[operation]
        commands = [["/usr/bin/python3", "-I", "-B", "-c",
                     "import sys; sys.path.insert(0, '/usr/lib/cloudstick-installer/setup'); "
                     "from account_setup import " + function + "; " + function + "()"]]

    elif operation in ("activate-funnel", "activate-funnel-ssh", "activate-funnel-gui-ssh"):
        if folder is not None:
            raise InstallationBlocked(
                "Funnel activation takes no destination"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from tailscale_activate import activate_funnel; "
            + {
                "activate-funnel": "activate_funnel()",
                "activate-funnel-ssh": "activate_funnel(via_ssh=True)",
                "activate-funnel-gui-ssh": "activate_funnel(via_ssh=True, graphical=True)",
            }[operation],
        ]]

    elif operation in ("activate-filen", "activate-filen-ssh"):
        if folder is not None:
            raise InstallationBlocked(
                "Activation takes no destination"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from filen_activate import "
            "activate_filen_backup; "
            + ("activate_filen_backup(via_ssh=True)"
               if operation == "activate-filen-ssh"
               else "activate_filen_backup()"),
        ]]

    elif operation in ("authenticate-filen", "authenticate-filen-ssh"):
        if folder is not None:
            raise InstallationBlocked(
                "Authentication takes no destination"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from filen_activate import "
            "resume_filen_authentication; "
            + ("resume_filen_authentication(via_ssh=True)"
               if operation == "authenticate-filen-ssh"
               else "resume_filen_authentication()"),
        ]]

    elif operation == "configure-filen":
        if (
            not isinstance(folder, str)
            or not re.fullmatch(
                r"/[A-Za-z0-9_-]{1,64}"
                r"(?:/[A-Za-z0-9_-]{1,64}){0,7}",
                folder,
            )
        ):
            raise InstallationBlocked(
                "Invalid Filen destination"
            )

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from filen_activate import install_filen; "
            "install_filen(sys.argv[1])",
            folder,
        ]]

    elif operation in ("install-local", "install-core"):
        # Validate the folder using the existing
        # restricted preparation command.
        build_command("prepare-device", folder)

        commands = [[
            "/usr/bin/python3",
            "-I",
            "-B",
            "-c",
            "import sys; "
            "sys.path.insert(0, "
            "'/usr/lib/cloudstick-installer/setup'); "
            "from local_install import install_local; "
            + ("install_local(sys.argv[1])" if tailscale_mode is None
               else "install_local(sys.argv[1], sys.argv[2])"),
            folder,
        ]]
        if tailscale_mode is not None:
            commands[0].append(tailscale_mode)

    else:
        commands = [build_command(operation, folder)]

    check_metadata(
        Path("/run").lstat(),
        directory=True,
    )

    fd = os.open(
        "/run/cloudstick-installer.lock",
        os.O_RDWR
        | os.O_CREAT
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
        0o600,
    )

    try:
        info = os.fstat(fd)

        check_metadata(info)

        if (
            stat.S_IMODE(info.st_mode) != 0o600
            or info.st_nlink != 1
        ):
            raise InstallationBlocked(
                "Unsafe installation lock"
            )

        try:
            fcntl.flock(
                fd,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError as error:
            raise InstallationBlocked(
                "Another installation is running"
            ) from error

        # Preserve the original provisioner's interactive
        # authorization and physical-console checks.
        if desktop or operation in (
            "configure-filen",
            "authenticate-filen",
            "authenticate-filen-ssh",
            "activate-filen",
            "activate-filen-ssh",
            "activate-funnel", "activate-funnel-ssh", "activate-funnel-gui-ssh", "authenticate-tailscale-ssh", "authenticate-tailscale-gui-ssh", "guide-filen", "guide-check", "guide-sample", "guide-private", "guide-website", "prepare-filen-folder-ssh",
            "boot-desktop",
            "boot-headless",
        ):
            require_card_completion()
            if os.path.lexists(RECOVERY_PATHS[1]):
                raise InstallationBlocked(
                    "Historical recovery state requires review"
                )
        else:
            check_recovery_state()

        for command in commands:
            subprocess.run(
                command,
                cwd="/",
                env=ENVIRONMENT,
                check=True,
                pass_fds=(fd,),
            )

    finally:
        os.close(fd)


def self_test():
    command = build_command(
        "prepare-device", "QA"
    )

    assert command[-3:] == [
        "prepare", "--shared-folder", "QA"
    ]

    print("PASS: Restricted preparation command")

    command = build_command("commission-device")

    assert command[-1] == "commission"

    print("PASS: Restricted commissioning command")

    invalid = (
        ("bash", None),
        ("prepare-device", "../QA"),
        ("prepare-device", "CON"),
        ("prepare-device", None),
        ("commission-device", "QA"),
        ("configure-filen", None),
        ("configure-tailscale", None),
    )

    for operation, folder in invalid:
        try:
            build_command(operation, folder)
        except InstallationBlocked:
            continue

        raise RuntimeError(
            "Unsafe operation accepted"
        )

    print("PASS: Unapproved operations rejected")

    if os.geteuid() != 0:
        try:
            execute("prepare-device", "QA")
        except InstallationBlocked:
            print("PASS: Unprivileged execution blocked")
        else:
            raise RuntimeError(
                "Unauthorized execution accepted"
            )

    print("SUCCESS: Privileged helper unit tests")
    print("No installation operations performed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "operation",
        choices=(
            "self-test",
            "prepare-device",
            "commission-device",
            "install-core",
            "install-dependencies",
            "install-tailscale",
            "configure-usb-boot",
            "install-local",
            "configure-filen",
            "authenticate-filen",
            "authenticate-filen-ssh",
            "activate-filen",
            "activate-filen-ssh",
            "activate-funnel", "activate-funnel-ssh", "activate-funnel-gui-ssh", "authenticate-tailscale-ssh", "authenticate-tailscale-gui-ssh", "guide-filen", "guide-check", "guide-sample", "guide-private", "guide-website", "prepare-filen-folder-ssh",
            "boot-desktop",
            "boot-headless",
        ),
    )

    parser.add_argument(
        "--shared-folder",
        default=None,
    )

    parser.add_argument("--tailscale-mode", choices=("local", "connect"))

    args = parser.parse_args()

    if args.operation == "self-test":
        self_test()
    else:
        execute(
            args.operation,
            args.shared_folder,
            args.tailscale_mode,
        )


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print("STOP:", error, file=sys.stderr)
        sys.exit(1)

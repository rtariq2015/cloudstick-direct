#!/usr/bin/env python3
"""Integrated local installation candidate."""

import os
import sys
import stat
import subprocess
from pathlib import Path

from engine import inspect_host
from tailscale_activate import select_website_origin
from boot_readiness import inspect_boot_readiness
from recovery import (
    save_checkpoint,
    load_checkpoint,
)
from dependencies import inspect_dependencies
from executor import check_authorization
from privileged_helper import verify_trusted_tree
from provision_bridge import build_command
from package_install import install_packages
from tailscale_install import (
    install_tailscale,
    existing_installation,
)

TRUSTED_ROOT = Path("/usr/lib/cloudstick-installer")

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/root",
    "LANG": "C.UTF-8",
}


class LocalInstallBlocked(RuntimeError):
    pass


def run_sequence(
    folder,
    dependency_step,
    tailscale_step,
    prepare_step,
    commission_step,
):
    dependency_step()
    tailscale_step()
    prepare_step(folder)
    commission_step()


def installation_stages(
    folder, dependency_step, tailscale_step,
    prepare_step, commission_step,
):
    # Tailscale client availability is currently a core prerequisite
    # of the recovered provisioner, even when public access is disabled.
    # Do not confuse client installation with account login or Funnel.
    build_command("prepare", folder=folder)
    return (
        ("dependencies", dependency_step),
        ("tailscale", tailscale_step),
        ("prepare", lambda: prepare_step(folder)),
        ("commission", commission_step),
    )


def run_checkpointed_sequence(
    directory,
    folder,
    dependency_step,
    tailscale_step,
    prepare_step,
    commission_step,
    *, postconditions=None,
):
    if load_checkpoint(directory) is not None:
        raise LocalInstallBlocked(
            "Previous installation checkpoint exists. "
            "Review required before continuing."
        )

    stages = installation_stages(
        folder, dependency_step, tailscale_step,
        prepare_step, commission_step,
    )

    if postconditions is not None and (
        set(postconditions) != {name for name, _ in stages}
        or not all(callable(check) for check in postconditions.values())
    ):
        raise LocalInstallBlocked("Complete postcondition map required")

    for stage, operation in stages:
        save_checkpoint(
            directory, stage, "IN_PROGRESS"
        )

        try:
            operation()
            if postconditions is not None:
                postconditions[stage]()
        except BaseException:
            save_checkpoint(
                directory, stage, "FAILED"
            )
            raise

        save_checkpoint(
            directory, stage, "COMPLETED"
        )


def require_boot_readiness():
    result = inspect_boot_readiness()

    if result.get("ready") is not True:
        raise LocalInstallBlocked(
            "USB boot readiness failed: "
            + result.get("state", "UNKNOWN")
        )


def verify_core_readiness():
    require_boot_readiness()
    report = inspect_host()

    if not report["eligible_for_prepare"]:
        raise LocalInstallBlocked(
            "Core installation preflight not satisfied"
        )


def install_missing_tailscale():
    if existing_installation():
        if not Path("/usr/bin/tailscale").is_file():
            raise LocalInstallBlocked(
                "Incomplete Tailscale installation"
            )

        print("Existing Tailscale installation preserved")
        return

    install_tailscale()


def prepare_local(folder, tailscale_mode=None):
    verify_core_readiness()

    origin = (
        select_website_origin() if tailscale_mode is None
        else select_website_origin(tailscale_mode)
    )

    verify_core_readiness()

    subprocess.run(
        build_command(
            "prepare",
            folder=folder,
            origin=origin,
        ),
        cwd="/",
        env=ENVIRONMENT,
        check=True,
    )


def commission_local():
    subprocess.run(
        build_command("commission"),
        cwd="/",
        env=ENVIRONMENT,
        check=True,
    )


def install_local(folder, tailscale_mode=None):
    import runpy

    if os.geteuid() != 0:
        raise LocalInstallBlocked(
            "Administrator authorization required"
        )

    if not sys.flags.isolated:
        raise LocalInstallBlocked(
            "Isolated Python execution required"
        )

    if Path(__file__).resolve().parent != (
        TRUSTED_ROOT / "setup"
    ):
        raise LocalInstallBlocked(
            "Trusted package location required"
        )

    if tailscale_mode not in (None, "local", "connect"):
        raise LocalInstallBlocked("Invalid Tailscale selection")

    # Validate before making any system changes.
    build_command("prepare", folder=folder)

    provision = runpy.run_path(
        str(TRUSTED_ROOT / "provision.py")
    )

    report = inspect_host()
    check_authorization(report, True)

    if not report["checks"]["USB boot configuration"]:
        raise LocalInstallBlocked(
            "USB boot configuration must be completed first"
        )

    require_boot_readiness()

    provision["physical_console"]()
    provision["detached"](allow_no_udc=True)

    if Path("/sys/module/g_mass_storage").exists():
        raise LocalInstallBlocked(
            "Existing USB gadget detected"
        )

    print("Local installation candidate")
    print("USB capacity: 16 GiB")
    print("Shared folder:", folder)
    print("Cloud account activation is not included")

    consent = input(
        "Type INSTALL-LOCAL-CLOUDSTICK: "
    ).strip()

    if consent != "INSTALL-LOCAL-CLOUDSTICK":
        raise LocalInstallBlocked(
            "Installation not authorized"
        )

    report = inspect_host()
    check_authorization(report, True)

    if not report["checks"]["USB boot configuration"]:
        raise LocalInstallBlocked(
            "USB boot configuration changed"
        )

    provision["detached"](allow_no_udc=True)

    checkpoint = Path(
        "/var/lib/cs-direct-installer-state"
    )

    parent = checkpoint.parent

    for path in (
        Path("/"),
        Path("/var"),
        parent,
    ):
        info = path.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0
            or info.st_mode & 0o022
        ):
            raise LocalInstallBlocked(
                "Unsafe recovery directory parent"
            )

    if os.path.lexists(checkpoint):
        raise LocalInstallBlocked(
            "Previous installation state exists. "
            "Local review required."
        )

    checkpoint.mkdir(mode=0o700)

    fd = os.open(
        parent,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        os.fsync(fd)
    finally:
        os.close(fd)

    from local_postconditions import (
        verify_dependencies, verify_tailscale_client, verify_provisioned,
    )

    run_checkpointed_sequence(
        checkpoint,
        folder,
        install_packages,
        install_missing_tailscale,
        lambda selected_folder: prepare_local(
            selected_folder, tailscale_mode
        ),
        commission_local,
        postconditions={
            "dependencies": verify_dependencies,
            "tailscale": verify_tailscale_client,
            "prepare": lambda: verify_provisioned("PREPARED", folder, tailscale_mode),
            "commission": lambda: verify_provisioned(
                "LOCAL_COMMISSIONED", folder, tailscale_mode
            ),
        },
    )

    print("Local installation sequence completed")
    print("Physical qualification remains required")


def self_test():
    calls = []

    run_sequence(
        "QA",
        lambda: calls.append("dependencies"),
        lambda: calls.append("tailscale"),
        lambda folder: calls.append(("prepare", folder)),
        lambda: calls.append("commission"),
    )

    expected = [
        "dependencies",
        "tailscale",
        ("prepare", "QA"),
        "commission",
    ]

    if calls != expected:
        raise RuntimeError("Incorrect installation sequence")

    print("PASS: Integrated installation order")

    for failure in range(4):
        calls = []

        def step(index):
            calls.append(index)

            if index == failure:
                raise LocalInstallBlocked(
                    "Synthetic installation failure"
                )

        try:
            run_sequence(
                "QA",
                lambda: step(0),
                lambda: step(1),
                lambda folder: step(2),
                lambda: step(3),
            )
        except LocalInstallBlocked:
            pass
        else:
            raise RuntimeError("Failure was not propagated")

        if calls != list(range(failure + 1)):
            raise RuntimeError(
                "Installation continued after failure"
            )

    print("PASS: Safe stopping at every installation stage")
    print("SUCCESS: Integrated local installation tests")
    print("No actual installation performed")


if __name__ == "__main__":
    if sys.argv[1:] != ["self-test"]:
        raise SystemExit(
            "Only development self-testing is enabled"
        )

    self_test()

"""Protected local boot-target selection, not desktop package installation.

Never reboot, isolate a target, stop services, remove software or change
network settings. Existing physical-console and commissioning checks apply.
"""
import os
import sys
import subprocess
from pathlib import Path

TARGETS = {"desktop": "graphical.target", "headless": "multi-user.target"}
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8"}


class ModeBlocked(RuntimeError):
    pass


def systemctl(*args):
    return subprocess.run(
        ["/usr/bin/systemctl", *args], check=True, text=True,
        capture_output=True, stdin=subprocess.DEVNULL, timeout=30, env=ENV,
    ).stdout.strip()


def assess(mode):
    if mode not in TARGETS:
        raise ModeBlocked("Invalid boot mode")
    current = systemctl("get-default")
    if current not in TARGETS.values():
        raise ModeBlocked("Existing boot target requires review")
    target = TARGETS[mode]
    if mode == "desktop":
        if systemctl("show", "--property=LoadState", "--value",
                     "display-manager.service") != "loaded":
            raise ModeBlocked("Desktop unavailable; separate package setup required")
    return current, target


def configure(mode):
    if os.geteuid() != 0 or not sys.flags.isolated:
        raise ModeBlocked("Protected administrator console required")
    if Path(__file__).resolve().parent != Path("/usr/lib/cloudstick-installer/setup"):
        raise ModeBlocked("Trusted installed package required")
    from privileged_helper import verify_trusted_tree
    from filen_activate import verify_local_installation
    verify_trusted_tree()
    verify_local_installation()
    before, target = assess(mode)
    if before == target:
        print("Requested boot target already configured")
        return
    print("Current boot target:", before)
    print("Requested boot target:", target)
    print("No desktop packages will be removed. No reboot will occur.")
    if input("Type SET-CLOUDSTICK-BOOT-MODE: ").strip() != "SET-CLOUDSTICK-BOOT-MODE":
        raise ModeBlocked("Boot mode change not approved")
    verify_local_installation()
    if assess(mode) != (before, target):
        raise ModeBlocked("Boot environment changed; review required")
    systemctl("set-default", target)
    if systemctl("get-default") != target:
        raise ModeBlocked("Boot target verification failed; review required")
    print("Boot target verified. Changes take effect at the next manual reboot.")

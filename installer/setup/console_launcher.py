#!/usr/bin/env python3
"""Restricted graphical terminal launcher."""

import re
import shlex
import subprocess
from pathlib import Path

from privileged_helper import HELPER, build_command
from filen_service import validate_destination


class ConsoleLaunchBlocked(RuntimeError):
    pass


TERMINALS = (
    "/usr/bin/lxterminal",
    "/usr/bin/xfce4-terminal",
    "/usr/bin/gnome-terminal",
    "/usr/bin/xterm",
)


def validate_command(command):
    arguments = shlex.split(command)

    prefix = [
        "sudo",
        "/usr/bin/python3",
        "-I",
        "-B",
        str(HELPER),
    ]

    if arguments[:5] != prefix:
        raise ConsoleLaunchBlocked(
            "Unexpected administrator command"
        )

    remaining = arguments[5:]

    if not remaining:
        raise ConsoleLaunchBlocked(
            "Installation operation required"
        )

    operation = remaining[0]

    if operation in (
        "configure-usb-boot",
        "authenticate-filen",
        "activate-filen",
        "activate-funnel",
        "boot-desktop",
        "boot-headless",
    ):
        if len(remaining) != 1:
            raise ConsoleLaunchBlocked(
                "Unexpected operation arguments"
            )

    elif operation in (
        "install-local",
        "configure-filen",
    ):
        if (
            len(remaining) not in ((3, 5) if operation == "install-local" else (3,))
            or remaining[1] != "--shared-folder"
        ):
            raise ConsoleLaunchBlocked(
                "Invalid installation arguments"
            )

        value = remaining[2]

        if operation == "install-local":
            build_command("prepare-device", value)
            if len(remaining) == 5 and (
                remaining[3] != "--tailscale-mode"
                or remaining[4] not in ("local", "connect")
            ):
                raise ConsoleLaunchBlocked("Invalid Tailscale mode")
        else:
            validate_destination(value)

    else:
        raise ConsoleLaunchBlocked(
            "Unsupported installation operation"
        )

    return ["/usr/bin/sudo", *arguments[1:]]


def terminal_command(terminal, arguments):
    if terminal not in TERMINALS:
        raise ConsoleLaunchBlocked(
            "Unsupported terminal application"
        )

    if terminal == "/usr/bin/gnome-terminal":
        return [terminal, "--", *arguments]

    if terminal == "/usr/bin/xfce4-terminal":
        return [
            terminal,
            "--hold",
            "--execute",
            *arguments,
        ]

    if terminal == "/usr/bin/lxterminal":
        return [
            terminal,
            "-e",
            shlex.join(arguments),
        ]

    return [
        terminal,
        "-hold",
        "-e",
        *arguments,
    ]


def launch_console(command):
    arguments = validate_command(command)

    if not HELPER.is_file():
        raise ConsoleLaunchBlocked(
            "Installed CloudStick package required"
        )

    for terminal in TERMINALS:
        if Path(terminal).is_file():
            return subprocess.Popen(
                terminal_command(
                    terminal, arguments
                ),
                shell=False,
                close_fds=True,
                start_new_session=True,
            )

    raise ConsoleLaunchBlocked(
        "Supported terminal application unavailable"
    )

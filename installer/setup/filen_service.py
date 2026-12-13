#!/usr/bin/env python3
"""Native Filen systemd service configuration generator."""

import argparse
from filen_destination import DESTINATION
import tempfile
import subprocess
from pathlib import Path

SOURCE = "/mnt/cloudstick_ro"
BINARY = "/opt/cloudstick-filen/filen"
PROFILE = "/home/pi/cloudstick-filen/usb-backup"
AUTH = "/home/pi/cloudstick-filen/config/filen-cli-auth-config.txt"


class InvalidDestination(ValueError):
    """An invalid saved destination blocks account and service operations."""


def validate_destination(destination):
    if not isinstance(destination, str):
        raise InvalidDestination("Invalid cloud destination")

    if not DESTINATION.fullmatch(destination):
        raise InvalidDestination("Use up to eight folders with 1–64 letters, digits, hyphens or underscores each")

    return destination


def render_service(destination):
    destination = validate_destination(destination)

    return f"""[Unit]
Description=CloudStick native Filen USB backup
After=network-online.target cloudstick-direct-refresh.service
Wants=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=3

[Service]
Type=simple
User=pi
Group=pi
WorkingDirectory={PROFILE}/home
ExecStartPre=/usr/bin/mountpoint -q {SOURCE}
ExecStartPre=/usr/bin/findmnt -rn -M {SOURCE} -t vfat -O ro
ExecStartPre=/usr/bin/test -r {AUTH}
ExecStart=/usr/bin/env -i HOME={PROFILE}/home XDG_CONFIG_HOME={PROFILE}/config XDG_CACHE_HOME={PROFILE}/cache XDG_DATA_HOME={PROFILE}/data {BINARY} --skip-update --no-log-file --no-input --config-dir {PROFILE}/config --auth-config-path {AUTH} --concurrency 1 --memory-budget-bytes 4194304 --connect-timeout-secs 15 --requests-per-sec 1 --quiet sync --continuous --debounce-ms 60000 --safety-net-secs 300 {SOURCE}:localBackup:{destination}
Restart=always
RestartSec=15
KillSignal=SIGINT
KillMode=control-group
TimeoutStopSec=20
NoNewPrivileges=true
UMask=0077
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
"""


def self_test():
    service = render_service(
        "/CloudStick-02-Backup"
    )

    assert "User=pi\n" in service
    assert "Group=pi\n" in service
    print("PASS: Backup runs as unprivileged user")

    assert (
        "/mnt/cloudstick_ro:localBackup:"
        "/CloudStick-02-Backup"
    ) in service

    print("PASS: Native one-way backup mode")

    assert "--continuous" in service
    assert "--debounce-ms 60000" in service
    assert "--safety-net-secs 300" in service

    print("PASS: Continuous backup configuration")

    assert "-t vfat -O ro" in service
    assert "ExecStartPre=/usr/bin/mountpoint" in service

    print("PASS: Read-only USB mount checks")

    assert "--concurrency 1" in service
    assert "--memory-budget-bytes 4194304" in service

    print("PASS: Low-resource configuration")

    assert "Restart=always" in service
    assert "RestartSec=15" in service
    assert "StartLimitIntervalSec=300" in service
    assert "StartLimitBurst=3" in service
    assert "StartLimitIntervalSec=0" not in service

    print("PASS: Automatic service restart")

    assert "--auth-config-path " + AUTH in service
    assert "--no-input" in service

    print("PASS: Separate authentication file reference")

    invalid = (
        "",
        "/",
        "relative",
        "/../backup",
        "/backup:twoWay",
        "/backup\nUser=root",
        "/backup%20",
        "/backup;command",
        "/backup with spaces",
    )

    for destination in invalid:
        try:
            render_service(destination)
        except ValueError:
            continue
        raise RuntimeError("Unsafe destination accepted")

    print("PASS: All nine unsafe destinations rejected")

    other = render_service("/CloudStick-03-Backup")

    assert other != service
    assert "/CloudStick-03-Backup" in other

    print("PASS: Separate cloud destination per device")

    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "cloudstick-filen-usb.service"
        path.write_text(service)
        assert path.read_text() == service

    print("PASS: Service configuration generated")
    print("SUCCESS: Filen service configuration tests")
    print("No system service installed or started")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=("self-test", "preview"),
    )
    parser.add_argument(
        "--destination",
        default="/CloudStick-02-Backup",
    )

    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        print(render_service(args.destination))


if __name__ == "__main__":
    main()

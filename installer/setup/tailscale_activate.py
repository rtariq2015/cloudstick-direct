#!/usr/bin/env python3
"""Native Tailscale login and website origin selection."""

import json
import subprocess

from tailscale_setup import (
    BINARY,
    summarize_status,
)

from provision_bridge import origin_value

ENVIRONMENT = {
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
    "HOME": "/root",
    "LANG": "C.UTF-8",
}


class TailscaleActivationBlocked(RuntimeError):
    pass


def read_status():
    result = subprocess.run(
        [BINARY, "status", "--json", "--peers=false"],
        capture_output=True,
        text=True,
        timeout=15,
        env=ENVIRONMENT,
    )

    if result.returncode not in (0, 1):
        raise TailscaleActivationBlocked(
            "Tailscale status unavailable"
        )

    data = json.loads(result.stdout)

    if not isinstance(data, dict):
        raise TailscaleActivationBlocked(
            "Unexpected Tailscale status"
        )

    return data


def require_empty_routes():
    for feature in ("serve", "funnel"):
        result = subprocess.run(
            [BINARY, feature, "status", "--json"],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
            env=ENVIRONMENT,
        )

        content = result.stdout.strip()

        if content and json.loads(content) not in (
            None, {}
        ):
            raise TailscaleActivationBlocked(
                "Existing Tailscale routes protected"
            )


def verified_origin(data):
    status = summarize_status(data)

    if not status["origin_available"]:
        raise TailscaleActivationBlocked(
            "Connected Tailscale hostname required"
        )

    hostname = data["Self"]["DNSName"]
    hostname = hostname.rstrip(".").lower()

    return origin_value("https://" + hostname)


def login_command():
    return [
        BINARY,
        "up",
        "--accept-dns=false",
        "--accept-routes=false",
        "--ssh=false",
        "--timeout=5m",
    ]


def select_website_origin():
    print()
    print("Optional Tailscale remote access preparation")
    print("No public website exposure will be enabled.")

    answer = input(
        "Type CONNECT-TAILSCALE to connect, "
        "or press Enter for local-only installation: "
    ).strip()

    if not answer:
        print("Local-only website selected")
        return None

    if answer != "CONNECT-TAILSCALE":
        raise TailscaleActivationBlocked(
            "Unrecognized authorization"
        )

    data = read_status()

    require_empty_routes()

    report = summarize_status(data)

    if report["connected"]:
        origin = verified_origin(data)

        print("Existing Tailscale connection preserved")
        print("Website origin:", origin)

        return origin

    if data.get("BackendState") != "NeedsLogin":
        raise TailscaleActivationBlocked(
            "Existing Tailscale state requires review"
        )

    print("Complete authentication using Tailscale's")
    print("official browser login instructions.")
    print("Do not share authentication URLs or keys.")

    subprocess.run(
        login_command(),
        cwd="/",
        env=ENVIRONMENT,
        check=True,
        timeout=330,
    )

    require_empty_routes()

    origin = verified_origin(read_status())

    print("PASS: Tailscale account connected")
    print("Website origin:", origin)
    print("Public Funnel remains disabled")

    return origin

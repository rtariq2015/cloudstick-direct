#!/usr/bin/env python3
"""Read-only native Tailscale integration."""

import argparse
import json
import re
import subprocess
from pathlib import Path

BINARY = "/usr/bin/tailscale"


def summarize_status(data):
    if not isinstance(data, dict):
        raise ValueError("Invalid Tailscale status")

    state = data.get("BackendState", "Unknown")
    own = data.get("Self") or {}

    if not isinstance(own, dict):
        raise ValueError("Invalid device status")

    hostname = own.get("DNSName") or ""

    if not isinstance(hostname, str):
        raise ValueError("Invalid hostname")

    hostname = hostname.rstrip(".").lower()

    valid = bool(re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"\.ts\.net",
        hostname,
    ))

    connected = (
        state == "Running"
        and own.get("Online") is True
    )

    return {
        "connected": connected,
        "valid_dns_name": valid,
        "origin_available": connected and valid,
        "login_required": state == "NeedsLogin",
        "remote_access_verified": False,
        "changes_performed": False,
    }


def run_json(*arguments):
    result = subprocess.run(
        [BINARY, *arguments],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )

    if result.returncode != 0:
        status_query = bool(
            arguments and arguments[0] == "status"
        )

        if not (
            status_query and result.returncode == 1
        ):
            raise subprocess.CalledProcessError(
                result.returncode,
                result.args,
            )

        data = json.loads(result.stdout)

        if (
            not isinstance(data, dict)
            or data.get("BackendState")
            not in ("NeedsLogin", "Stopped")
        ):
            raise ValueError(
                "Unexpected Tailscale failure status"
            )

        return data

    if not result.stdout.strip():
        return None

    return json.loads(result.stdout)


def inspect_tailscale():
    if not Path(BINARY).is_file():
        return {
            "installed": False,
            "changes_performed": False,
        }

    report = {
        "installed": True,
        "status_available": False,
        "existing_serve_config": None,
        "existing_funnel_config": None,
        "changes_performed": False,
    }

    try:
        data = run_json(
            "status", "--json", "--peers=false"
        )

        report.update(summarize_status(data))
        report["status_available"] = True

    except (
        OSError,
        ValueError,
        subprocess.SubprocessError,
    ):
        return report

    for feature in ("serve", "funnel"):
        try:
            config = run_json(
                feature, "status", "--json"
            )

            if config is not None and not isinstance(
                config, dict
            ):
                raise ValueError("Unexpected route configuration")

            report[
                f"existing_{feature}_config"
            ] = bool(config)

        except (
            OSError,
            ValueError,
            subprocess.SubprocessError,
        ):
            pass

    return report


def self_test():
    fixture = {
        "BackendState": "Running",
        "Self": {
            "DNSName": "cloudstick-test.example.ts.net.",
            "Online": True,
        },
    }

    result = summarize_status(fixture)

    assert result["connected"]
    assert result["valid_dns_name"]
    assert result["origin_available"]

    print("PASS: Connected device recognized")

    assert not result["remote_access_verified"]

    print("PASS: Login not confused with website availability")

    result = summarize_status({
        "BackendState": "NeedsLogin",
        "Self": None,
    })

    assert result["login_required"]
    assert not result["connected"]

    print("PASS: Authentication requirement detected")

    result = summarize_status({
        "BackendState": "Stopped",
        "Self": fixture["Self"],
    })

    assert not result["origin_available"]

    print("PASS: Stopped device not marked ready")

    for hostname in (
        "example.com",
        "http://example.ts.net",
        "cloudstick.example.ts.net/path",
        "cloudstick.example.ts.net;command",
        "",
    ):
        result = summarize_status({
            "BackendState": "Running",
            "Self": {
                "DNSName": hostname,
                "Online": True,
            },
        })

        assert not result["valid_dns_name"]

    print("PASS: Invalid endpoint names rejected")

    result = summarize_status({
        "BackendState": "Running",
        "Self": {
            "DNSName": "cloudstick.example.ts.net",
            "Online": False,
        },
    })

    assert not result["origin_available"]

    print("PASS: Offline device detected")
    print("SUCCESS: Tailscale integration tests")
    print("No network configuration changed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("self-test", "inspect"),
    )

    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        print(json.dumps(
            inspect_tailscale(),
            indent=2,
        ))


if __name__ == "__main__":
    main()

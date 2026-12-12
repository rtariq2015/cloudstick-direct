#!/usr/bin/env python3
"""Read-only local SSH service discovery.

Discovery results are untrusted candidates.
No automatic SSH connection or installation.
"""

import ipaddress
import re
import subprocess
from dataclasses import dataclass

from ssh_connection import Device, ConnectionBlocked


AVAHI = "/usr/bin/avahi-browse"
MAX_CANDIDATES = 64
MAX_OUTPUT = 131072


@dataclass(frozen=True)
class Candidate:
    hostname: str
    address: str
    port: int
    verified: bool = False


def parse_discovery(output):
    if not isinstance(output, str):
        raise ValueError("Invalid discovery response")

    if len(output) > MAX_OUTPUT:
        raise ValueError("Discovery response too large")

    candidates = {}

    for line in output.splitlines():
        fields = line.split(";")

        if len(fields) < 9:
            continue

        if fields[0] != "=":
            continue

        if fields[2] != "IPv4":
            continue

        if fields[4] != "_ssh._tcp":
            continue

        if fields[5] != "local":
            continue

        hostname = fields[6].rstrip(".").lower()

        if not hostname.endswith(".local"):
            continue

        try:
            address = ipaddress.IPv4Address(
                fields[7]
            )

            if (
                address.is_loopback
                or address.is_multicast
                or address.is_unspecified
                or address.is_reserved
                or address.is_global
            ):
                continue

            if not re.fullmatch(
                r"[0-9]{1,5}", fields[8]
            ):
                continue

            port = int(fields[8])

            Device(hostname, port=port)

        except (
            ValueError,
            ConnectionBlocked,
        ):
            continue

        candidate = Candidate(
            hostname=hostname,
            address=str(address),
            port=port,
        )

        key = (
            candidate.hostname,
            candidate.address,
            candidate.port,
        )

        if key not in candidates:
            if len(candidates) >= MAX_CANDIDATES:
                raise ValueError(
                    "Too many discovery candidates"
                )

            candidates[key] = candidate

    return sorted(
        candidates.values(),
        key=lambda item: (
            item.hostname,
            item.address,
            item.port,
        ),
    )


def discover():
    try:
        result = subprocess.run(
            [
                AVAHI,
                "--resolve",
                "--parsable",
                "--terminate",
                "_ssh._tcp",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            shell=False,
            check=False,
        )

    except FileNotFoundError:
        return {
            "status": "DISCOVERY_TOOL_MISSING",
            "candidates": [],
        }

    except subprocess.TimeoutExpired:
        return {
            "status": "DISCOVERY_TIMEOUT",
            "candidates": [],
        }

    except OSError:
        return {
            "status": "DISCOVERY_ERROR",
            "candidates": [],
        }

    if result.returncode != 0:
        return {
            "status": "DISCOVERY_UNAVAILABLE",
            "candidates": [],
        }

    try:
        candidates = parse_discovery(
            result.stdout
        )
    except ValueError:
        return {
            "status": "INVALID_DISCOVERY_RESPONSE",
            "candidates": [],
        }

    return {
        "status": "COMPLETED",
        "candidates": candidates,
    }


def select_candidate(candidate, username="pi"):
    if not isinstance(candidate, Candidate):
        raise ValueError("Invalid candidate")

    # Returns a connection target only.
    # SSH host-key verification remains mandatory.
    return Device(
        host=candidate.hostname,
        username=username,
        port=candidate.port,
    )

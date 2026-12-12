"""Bounded, single-purpose events for the graphical Tailscale sign-in."""

import json
import re

PREFIX = b"CS-ACCOUNT-1 "
LINE_LIMIT = 512
CHALLENGE = re.compile(r"[0-9a-f]{32}")
BROWSER = re.compile(r"https://login\.tailscale\.com/a/[A-Za-z0-9]{8,128}")
ORIGIN = r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ts\.net"
CODES = {
    "administrator": CHALLENGE,
    "confirm-connect": CHALLENGE,
    "confirm-public": re.compile(CHALLENGE.pattern + " " + ORIGIN),
    "browser": BROWSER,
    "helper-finished": re.compile(r"preserved|connected|public-configured"),
}


def unique_fields(pairs):
    value = {}
    for key, field in pairs:
        if key in value:
            raise ValueError("Duplicate account event field")
        value[key] = field
    return value


def event(code, value):
    if not isinstance(code, str) or code not in CODES or not isinstance(value, str):
        raise ValueError("Invalid account event")
    if len(value) > 320 or not CODES[code].fullmatch(value):
        raise ValueError("Invalid account event value")
    return PREFIX + json.dumps({"code": code, "value": value}).encode("ascii") + b"\n"


def parse(line):
    if len(line) > LINE_LIMIT or not line.startswith(PREFIX):
        raise ValueError("Invalid account event framing")
    data = json.loads(line[len(PREFIX):], object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or set(data) != {"code", "value"}:
        raise ValueError("Invalid account event fields")
    event(data["code"], data["value"])
    return data["code"], data["value"]

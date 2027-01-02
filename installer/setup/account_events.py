"""Bounded, single-purpose events for the graphical account flows."""

import json
import re

from filen_destination import DESTINATION, DESTINATION_LIMIT

PREFIX = b"CS-ACCOUNT-1 "
# Include JSON, prefix, CRLF from a terminal and room for the longest saved path.
LINE_LIMIT = DESTINATION_LIMIT + 96
CHALLENGE = re.compile(r"[0-9a-f]{32}")
BROWSER = re.compile(r"https://login\.tailscale\.com/a/[A-Za-z0-9]{8,128}")
ORIGIN = r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+ts\.net"
# A one-time provider permission link must never be accepted as a published address.
FUNNEL_PERMISSION = re.compile(r"https://login\.tailscale\.com/f/funnel\?node=[A-Za-z0-9_-]{1,128}")
NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
SITE = re.compile(rf"https://({NAME.pattern})(\.{NAME.pattern}\.ts\.net)")


def named_origin(origin, name):
    match = SITE.fullmatch(origin)
    if not match or not NAME.fullmatch(name) or name.isdigit():
        raise ValueError("Use a single website name")
    return "https://" + name + match[2]


CODES = {
    "choose-name": re.compile(CHALLENGE.pattern + " (private|public) " + SITE.pattern),
    "approve-name": re.compile(CHALLENGE.pattern + " " + SITE.pattern),
    "name-saved": SITE,
    "name-step": re.compile("changing|checking|restoring"),
    "name-error": re.compile("unavailable|review|restored|offline|status"),
    "website-permission": FUNNEL_PERMISSION,
    "website-step": re.compile(r"preparing|opening|dns|https|verifying"),
    "website-error": re.compile(r"approval|dns|https|local|protected|review|route|unknown|offline"),
    "filen-email": CHALLENGE, "filen-password": CHALLENGE, "filen-mfa": CHALLENGE,
    "filen-login": re.compile(CHALLENGE.pattern + " (new|expired)"),
    "filen-identity": re.compile(r"[^@\s\x00-\x1f]{1,128}@[^@\s\x00-\x1f]{1,128}"),
    "filen-option": re.compile(r"[A-Za-z0-9_-]{1,64}"),
    "filen-folder": CHALLENGE, "filen-existing": CHALLENGE,
    "filen-destination": DESTINATION,
    "filen-review": re.compile(CHALLENGE.pattern + " (enable|pause|resume|pause-expired|pause-offline|pause-repair|restart)"),
    "sample-token": CHALLENGE,
    "backup-state": re.compile("running|paused|absent|starting|failed|failed-disabled|stopped"),
    "backup-result": re.compile("cloud|sample|missing|waiting|mismatch|new|expired|network|folder"),
    "filen-paused": re.compile("checked"),
    "filen-running": re.compile("checked"),
    "filen-result": re.compile("running|paused"),
    "account-error": re.compile("prompt|rejected|network|timeout|input|profile|folder|destination|guard|usb-detach|usb-source|version|attempt|starting|service|changed|unknown|pending|expired|offline"),
    "private-verified": re.compile("online"),
    "website-verified": re.compile(ORIGIN),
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
    if len(value) > DESTINATION_LIMIT or not CODES[code].fullmatch(value):
        raise ValueError("Invalid account event value")
    frame = PREFIX + json.dumps({"code": code, "value": value}).encode("ascii") + b"\n"
    if len(frame) + 1 > LINE_LIMIT:
        raise ValueError("Account event too large")
    return frame


def parse(line):
    if len(line) > LINE_LIMIT or not line.startswith(PREFIX):
        raise ValueError("Invalid account event framing")
    data = json.loads(line[len(PREFIX):], object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or set(data) != {"code", "value"}:
        raise ValueError("Invalid account event fields")
    event(data["code"], data["value"])
    return data["code"], data["value"]

def sample_file(token):
    if not CHALLENGE.fullmatch(token):
        raise ValueError('Invalid test identifier')
    return 'CloudStick-test-' + token + '.txt', 'CloudStick backup check ' + token + '\n'

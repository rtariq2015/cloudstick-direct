"""Local enrollment validation and a single Tk-independent UI job adapter.

Device operations remain in the existing registry, route and probe modules.
Workers put data on a queue; only the caller's Tk poll may deliver callbacks.
"""
import hmac
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

from connection_routes import validate_tailscale_address
from device_registry import (
    EnrollmentBlocked,
    fingerprint,
    validate_name,
    validate_public_key,
)
from ssh_connection import ConnectionBlocked, Device

LOCAL_ERRORS = (EnrollmentBlocked, ConnectionBlocked, OSError, sqlite3.Error, ValueError)


class FormError(ValueError):
    """A bounded, field-specific message safe to present without input echo."""


@dataclass(frozen=True)
class Enrollment:
    name: str
    device: Device
    public_key: str
    expected: str
    tailscale: str = ""


def connection_details(name, host, username="pi", port="22", tailscale=""):
    try:
        validate_name(name)
    except LOCAL_ERRORS:
        raise FormError("Name: use 1–64 letters, numbers, underscores or hyphens.") from None
    if not re.fullmatch(r"[0-9]{1,5}", str(port)) or not 1 <= int(port) <= 65535:
        raise FormError("SSH port: enter a number from 1 to 65535.")
    # Use the backend validators, separating fields for useful feedback.
    try:
        Device(host)
    except LOCAL_ERRORS:
        raise FormError("Address: enter a valid IPv4 address or hostname.") from None
    try:
        device = Device(host, username, int(port))
    except LOCAL_ERRORS:
        raise FormError("SSH username: use a valid lowercase system account name.") from None
    if tailscale:
        try:
            tailscale = validate_tailscale_address(tailscale)
        except LOCAL_ERRORS:
            raise FormError("Private address: use a 100.64.0.0/10 address or full MagicDNS name.") from None
        if tailscale == host:
            raise FormError("Private address: must differ from the local address.")
    return name, device, tailscale


def prepare_enrollment(name, host, username, port, tailscale, public_key, expected, acknowledged):
    name, device, tailscale = connection_details(name, host, username, port, tailscale)
    try:
        key = validate_public_key(public_key)
    except LOCAL_ERRORS:
        raise FormError("Public host key: enter an Ed25519 public host key without a comment.") from None
    if not acknowledged:
        raise FormError("Identity: confirm you checked the fingerprint through an independent trusted channel.")
    if (not isinstance(expected, str) or not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", expected)
            or not hmac.compare_digest(fingerprint(key), expected)):
        raise FormError("Expected fingerprint: does not match the public host key.")
    return Enrollment(name, device, key, expected, tailscale)


def save_enrollment(registry, routes, draft):
    """Two transactions; an optional route failure does not undo enrollment."""
    try:
        registry.enroll(draft.name, draft.device, draft.public_key, draft.expected)
    except LOCAL_ERRORS:
        return False, "Device was not saved. Check for a duplicate name, address or host key, or unavailable private storage."
    if draft.tailscale:
        try:
            routes.register_tailscale(draft.name, draft.tailscale)
        except LOCAL_ERRORS:
            return True, "Device registered. Private address was NOT saved. Select this device and retry Save private address separately."
    return True, "Device registered · not tested. " + ("Private address saved · unverified." if draft.tailscale else "No connection was made.")


def identity_context(registry, routes, name, mode):
    """Immutable local identity/address snapshot; never performs network access."""
    record = registry.get(name)
    return (name, mode, record["fingerprint"], record["host"], record["username"],
            record["port"], routes.get_tailscale(name))


MESSAGES = {
    "CONNECTED": "Connection test succeeded. This is a past test, not a live connection.",
    "AUTHENTICATION_REQUIRED": "SSH authentication failed, was cancelled or the prompt expired. Check the selected method and account. Password needs an authenticated local graphical display; key mode uses your existing login key. Authentication failure stops route fallback.",
    "HOST_IDENTITY_REJECTED": "Server identity was rejected. Stop and verify the host key through your trusted administrator or local console.",
    "CONNECTION_TIMEOUT": "Connection timed out. Check the selected address and network, then explicitly test again.",
    "CONNECTION_UNAVAILABLE": "Device could not be reached. Check the address and network.",
    "HOST_NOT_FOUND": "Hostname could not be found. Check the address or use a manual IP address.",
    "SSH_CLIENT_MISSING": "The existing SSH client is unavailable.",
    "SSH_CLIENT_ERROR": "The SSH client could not complete the check. Password sign-in requires an authenticated local graphical display; cancel or close stops the check.",
    "PRELIMINARY_COMPATIBLE": "Preliminary compatibility checks passed. This does not authorize installation.",
    "EXISTING_INSTALLATION_REVIEW": "An existing installation needs review. Installation is not authorized.",
    "INVENTORY_REVIEW_REQUIRED": "Some installation paths could not be checked. Review is required; installation is not authorized.",
    "COMPATIBILITY_REVIEW_REQUIRED": "Some compatibility checks need review. Installation is not authorized.",
    "MONITORING_COMPLETE": "Monitoring snapshot received. Services are shown on Overview.",
    "DIAGNOSTICS_COMPLETE": "Read-only diagnostic snapshot received. Functional tests remain separate.",
    "DISCOVERY_TOOL_MISSING": "The local network tool is unavailable. Add the device manually.",
    "DISCOVERY_TIMEOUT": "Discovery timed out. Try again or add the device manually.",
    "DISCOVERY_ERROR": "Local SSH discovery could not run. Enter an address manually.",
    "INVALID_DISCOVERY_RESPONSE": "Discovery returned unusable results. Add the device manually.",
    "DISCOVERY_NO_LOCAL_LINK": "No single private Wi-Fi or Ethernet connection is available for local discovery. Add the device manually.",
    "DISCOVERY_TAILSCALE_MISSING": "Tailscale is unavailable on this laptop. Add the device manually.",
    "DISCOVERY_TAILSCALE_UNAVAILABLE": "Tailscale device status is unavailable on this laptop. Check the Tailscale app or add the device manually.",
    "DISCOVERY_TAILSCALE_SIGN_IN": "Open Tailscale on this laptop and check its sign-in and connection, then try again.",
    "DISCOVERY_UNAVAILABLE": "Local network discovery is unavailable. Add the device manually.",
}


def message(report):
    return MESSAGES.get(report.get("status"), "The check could not complete safely. Check the connection details and existing SSH authentication; no changes were made.")


def receipt():
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


@dataclass
class Completion:
    token: object
    report: dict


class UIJobs:
    """One shared job slot, using the dashboard's queue and bounded backends."""
    def __init__(self, app):
        self.app = app
        self.pending = None

    def start(self, work, deliver, valid=lambda: True):
        app = self.app
        if app.closed or app.busy:
            return False
        token = object()
        self.pending = token, deliver, valid
        app.busy = True
        app.update_job_controls()

        def run():
            try:
                report = work()
            except Exception:  # noqa: BLE001 - sanitize all worker failures at the UI boundary
                report = {"status": "CHECK_UNAVAILABLE"}
            app.results.put(Completion(token, report))

        threading.Thread(target=run, daemon=True).start()
        return True

    def complete(self, completion):
        if self.pending is None or completion.token is not self.pending[0]:
            return
        _, deliver, valid = self.pending
        self.pending = None
        self.app.busy = False
        if not self.app.closed and valid():
            deliver(completion.report)
        if not self.app.closed:
            self.app.update_job_controls()

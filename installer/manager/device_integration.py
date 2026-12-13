"""Local enrollment validation and a single Tk-independent UI job adapter.

Device operations remain in the existing registry, route and probe modules.
Workers put data on a queue; only the caller's Tk poll may deliver callbacks.
"""
from functools import partial
import hmac
import os
import stat
import re
import sqlite3
import subprocess
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

from connection_routes import validate_tailscale_address
from device_registry import (
    EnrollmentBlocked,
    fingerprint,
    inspect_pinned,
    validate_name,
    validate_public_key,
)
from ssh_auth import PASSWORD, PasswordSession, ProbeOutputLimit, run_bounded_probe, selected_probe
from ssh_connection import ConnectionBlocked, Device, inspect_device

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


@dataclass(frozen=True)
class EnrollmentConnection:
    name: str
    device: Device
    tailscale: str

    @property
    def route(self):
        return "tailscale" if self.tailscale else "local"

    @property
    def endpoint(self):
        return Device(self.tailscale or self.device.host, self.device.username, self.device.port)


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


def enrollment_connection(name, host, username, port, tailscale):
    name = name.strip()
    private_only = not host.strip() and bool(tailscale.strip())
    if private_only:
        host = tailscale
        tailscale = ''
    _, device, private = connection_details(name or "CloudStick", host.strip().lower(),
                                             username.strip(), port.strip(), tailscale.strip())
    if private_only:
        try:
            private = validate_tailscale_address(device.host)
        except EnrollmentBlocked:
            raise FormError("Use a Tailscale address from your private network.") from None
    return EnrollmentConnection(name, device, private)


def confirmed_fingerprint(value):
    value = value.strip()
    if not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", value):
        raise FormError("Enter the full SHA256 fingerprint from your Pi.")
    return value


def read_enrollment_key(device):
    """Retrieve a candidate key from one address, without authenticating."""
    try:
        reply = run_bounded_probe(
            ["/usr/bin/ssh-keyscan", "-4", "-T", "4", "-p", str(device.port), "-t", "ed25519", device.host],
            timeout=6, output_limit=8192,
        )
        if reply.returncode != 0:
            return ""
        keys = set()
        for line in reply.stdout.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            fields = line.split()
            if len(fields) != 3:
                return ""
            keys.add(validate_public_key(" ".join(fields[1:])))
    except (EnrollmentBlocked, OSError, subprocess.TimeoutExpired, ProbeOutputLimit):
        return ""
    return next(iter(keys)) if len(keys) == 1 else ""


def check_enrollment(connection, expected, public_key, authentication, session):
    endpoint = connection.endpoint
    key = public_key or read_enrollment_key(endpoint)
    if not key:
        return {"status": "ENROLLMENT_KEY_UNAVAILABLE"}
    if not hmac.compare_digest(fingerprint(key), expected):
        return {"status": "HOST_IDENTITY_REJECTED"}
    report = inspect_pinned(endpoint, key, selected_probe(inspect_device, authentication, session))
    return dict(report, enrollment_key=key, connection_route=connection.route)


def finish_enrollment(registry, routes, connection, existing, expected, report):
    key = report["enrollment_key"]
    current = routes.find_enrollment(connection.device, connection.tailscale)
    if current != existing:
        raise EnrollmentBlocked("Saved device details changed during the connection.")
    if existing:
        record, saved_private = current
        name = record["name"]
        if connection.tailscale and not saved_private:
            routes.register_tailscale(name, connection.tailscale, expected_fingerprint=expected)
        return name

    name = connection.name
    if not name:
        hostname = report["identity"]["hostname"].split(".")[0]
        name = re.sub(r"[^A-Za-z0-9_-]", "-", hostname)[:64] or "CloudStick"
        if name in registry.names():
            name = name[:54] + "-" + re.sub(r"[^A-Za-z0-9]", "", expected[7:])[:8]
    registry.enroll(name, connection.device, key, expected, private_address=connection.tailscale,
                    private_only=connection.device.host == connection.tailscale)
    return name


def identity_context(registry, routes, name, mode):
    """Immutable local identity/address snapshot; never performs network access."""
    record = registry.get(name)
    return (name, mode, record["fingerprint"], record["host"], record["username"],
            record["port"], routes.get_tailscale(name))


class SessionRoute:
    """Resolve once before dispatch. Only a pinned read-only check can fall back."""
    def __init__(self, routes, name, mode, auth, theme):
        self.routes, self.name, self.mode, self.auth = routes, name, mode, auth
        self.context = identity_context(routes.registry, routes, name, mode)
        self.password = PasswordSession(theme) if auth == PASSWORD else None
        self.cancelled = threading.Event()

    def cancel(self):
        self.cancelled.set()
        if self.password:
            self.password.cancel()

    def current(self):
        try:
            return (not self.cancelled.is_set() and self.context ==
                    identity_context(self.routes.registry, self.routes, self.name, self.mode))
        except LOCAL_ERRORS:
            return False

    def resolve(self, agent=None):
        if not self.current():
            raise EnrollmentBlocked("Device changed")
        candidates = self.routes.candidates(self.name, self.mode)
        if len(candidates) == 1:
            return candidates[0][0]
        probe = partial(inspect_device, agent=agent[0]) if agent and not self.password else inspect_device
        report = self.routes.inspect(self.name, probe, mode=self.mode,
                                     authentication=self.auth, password_session=self.password)
        if (report.get("status") != "CONNECTED" or report.get("connected") is not True
                or report.get("connection_route") not in dict(candidates) or not self.current()):
            raise EnrollmentBlocked("Could not confirm a trusted connection")
        return report["connection_route"]


MESSAGES = {
    "TRANSFER_OUTCOME_UNKNOWN": "Package delivery could not be confirmed. Check the CloudStick before sending again.",
    "CONNECTED": "Connection test succeeded. This is a past test, not a live connection.",
    "AUTHENTICATION_REQUIRED": "SSH authentication failed, was cancelled or the prompt expired. Check the selected method and account. Password needs an authenticated local graphical display; key mode uses your existing login key. Authentication failure stops route fallback.",
    "HOST_IDENTITY_REJECTED": "Server identity was rejected. Stop and verify the host key through your trusted administrator or local console.",
    "CONNECTION_TIMEOUT": "Connection timed out. Check the selected address and network, then explicitly test again.",
    "CONNECTION_UNAVAILABLE": "Device could not be reached. Check the address and network.",
    "ENROLLMENT_KEY_UNAVAILABLE": "Could not read the device’s public key. Check the address or enter the key under Advanced.",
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

def trusted_pairing_file(path):
    """Fetch one user-selected public key from separately trusted physical media."""
    try:
        path = os.fspath(path)
        if not os.path.isabs(path) or not path.endswith('.pub'):
            raise ValueError
        fd = os.open(path, os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 1 <= info.st_size <= 512:
                raise ValueError
            data = stream.read(513)
            if len(data) != info.st_size:
                raise ValueError
        line = data.decode('ascii').removesuffix('\n')
        if not line.isprintable() or not line.startswith('ssh-ed25519 '):
            raise ValueError
        key = validate_public_key(' '.join(line.split()[:2]))
        return {'public_key': key, 'expected': fingerprint(key)}
    except LOCAL_ERRORS:
        return {}

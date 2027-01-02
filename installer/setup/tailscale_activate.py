#!/usr/bin/env python3
"""Native Tailscale login and website origin selection."""

import http.client
import ipaddress
import json
import os
import re
import select
import socket
import ssl
import subprocess
import sys
import time
from urllib.parse import urlsplit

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


def select_website_origin(mode=None):
    if mode not in (None, "local", "connect"):
        raise TailscaleActivationBlocked("Invalid Tailscale selection")
    if mode == "local":
        # Explicit local-only preference must not invoke account login.
        print("Local-only website selected")
        return None

    print()
    print("Optional Tailscale remote access preparation")
    print("No public website exposure will be enabled.")

    answer = input(
        "Type CONNECT-TAILSCALE to connect, "
        "or press Enter for local-only installation: "
    ).strip()

    if not answer:
        if mode == "connect":
            raise TailscaleActivationBlocked(
                "Requested Tailscale connection was not authorized"
            )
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


FUNNEL_TARGET = "http://127.0.0.1:8091"


def funnel_command():
    return [
        BINARY,
        "funnel",
        "--bg",
        "--https=443",
        FUNNEL_TARGET,
    ]


def funnel_stop_command():
    return funnel_command() + ["off"]


# Tailscale documents up to ten minutes for public DNS. Check immediately,
# then retry only transient failures, never a login bypass or a redirect.
PUBLIC_WAIT = 620
LOCAL_WAIT = 30


class WebsiteUnavailable(TailscaleActivationBlocked):
    def __init__(self, reason):
        super().__init__("Website check failed (" + reason + ")")
        self.reason = reason


def wait_for_website(origin, *, local=False, progress=None):
    end = time.monotonic() + (LOCAL_WAIT if local else PUBLIC_WAIT)
    last = None
    while True:
        try:
            verify_protected_website(origin)
            return
        except ssl.SSLCertVerificationError as exc:
            raise WebsiteUnavailable("protected") from exc
        except OSError as exc:
            reason = "local" if local else "dns" if isinstance(exc, socket.gaierror) else "https"
            left = end - time.monotonic()
            if left <= 0:
                raise WebsiteUnavailable(reason) from exc
            if progress and last != reason:
                progress(reason)
                last = reason
            time.sleep(min(left, 1 if local else 5))


def check_challenge(response):
    if response.status in (502, 503, 504):
        raise ConnectionError("Proxy not ready")
    if (response.status != 401 or response.getheader("Location") is not None
            or not re.fullmatch(r'Basic realm="CloudStick"(?:, charset="UTF-8")?',
                                response.getheader("WWW-Authenticate", ""), re.I)
            or response.getheader("Cache-Control", "").lower() != "no-store"
            or response.getheader("Content-Length") != "0"):
        raise WebsiteUnavailable("protected")


def public_addresses(host):
    # A private MagicDNS response would only prove that tailnet members have access.
    addresses = set()
    for row in socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM):
        address = ipaddress.ip_address(row[4][0])
        if address.is_global and not (address.is_multicast or address.is_reserved):
            addresses.add(str(address))
    if not addresses:
        raise socket.gaierror("No public website address yet")
    return sorted(addresses, key=lambda a: (":" in a, a))[:3]


def public_challenge(host, address, path, context):
    # Connect to the exact public result we checked. TLS still authenticates the hostname.
    with socket.create_connection((address, 443), timeout=6) as raw:
        with context.wrap_socket(raw, server_hostname=host) as stream:
            stream.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode("ascii"))
            with http.client.HTTPResponse(stream) as response:
                response.begin()
                check_challenge(response)


def verify_protected_website(origin):
    if origin == "http://127.0.0.1:8091":
        client = http.client.HTTPConnection("127.0.0.1", 8091, timeout=4)
        try:
            client.request("GET", "/")
            with client.getresponse() as response:
                check_challenge(response)
        finally:
            client.close()
        return

    host = urlsplit(origin_value(origin)).hostname
    if not host or not host.endswith(".ts.net"):
        raise WebsiteUnavailable("protected")
    context = ssl.create_default_context()
    for address in public_addresses(host):
        try:
            for path in ("/", "/?cs4=diagnostics", "/api/maintenance"):
                public_challenge(host, address, path, context)
            return
        except ssl.SSLCertVerificationError:
            raise
        except OSError:
            continue
    raise ConnectionError("Public website not ready")


def verify_funnel_route(origin, data):
    hostname = urlsplit(origin).hostname
    endpoint = hostname + ":443"

    if not isinstance(data, dict):
        raise TailscaleActivationBlocked(
            "Invalid Funnel configuration"
        )

    if any(value for key, value in data.items() if key not in ("TCP", "Web", "AllowFunnel")):
        raise TailscaleActivationBlocked("Other routes require review")
    tcp = data.get("TCP")
    web = data.get("Web")
    allowed = data.get("AllowFunnel")

    if tcp != {"443": {"HTTPS": True}}:
        raise TailscaleActivationBlocked(
            "Unexpected Funnel listener"
        )

    expected_web = {
        endpoint: {
            "Handlers": {
                "/": {
                    "Proxy": FUNNEL_TARGET
                }
            }
        }
    }

    if web != expected_web:
        raise TailscaleActivationBlocked(
            "Unexpected Funnel proxy destination"
        )

    if allowed != {endpoint: True}:
        raise TailscaleActivationBlocked(
            "Unexpected public exposure configuration"
        )


def require_matching_installed_origin(origin, record):
    if not isinstance(record, dict):
        raise TailscaleActivationBlocked(
            "Invalid installation record"
        )

    if record.get("state") != "LOCAL_COMMISSIONED":
        raise TailscaleActivationBlocked(
            "Local installation not completed"
        )

    if record.get("origin") != origin:
        raise TailscaleActivationBlocked(
            "Installed website origin does not match "
            "the connected Tailscale hostname"
        )


def load_installed_record():
    import stat
    from pathlib import Path

    directory = Path("/var/lib/cloudstick-provision")

    for path in (
        Path("/"),
        Path("/var"),
        Path("/var/lib"),
        directory,
    ):
        info = path.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0
            or info.st_mode & 0o022
        ):
            raise TailscaleActivationBlocked(
                "Unsafe installation record directory"
            )

    fd = os.open(
        directory / "state.json",
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "r") as handle:
        info = os.fstat(handle.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != 0
            or info.st_mode & 0o077
            or info.st_nlink != 1
            or info.st_size > 1048576
        ):
            raise TailscaleActivationBlocked(
                "Unsafe installation record"
            )

        record = json.load(handle)

    return record


def verify_installed_origin(origin):
    require_matching_installed_origin(origin, load_installed_record())


def current_route():
    result = subprocess.run([BINARY, "funnel", "status", "--json"], cwd="/",
                            capture_output=True, text=True, check=True, timeout=15, env=ENVIRONMENT)
    return json.loads(result.stdout.strip() or "null")


def remove_new_route(origin):
    # Never reset or replace unrelated Serve/Funnel configuration.
    route = current_route()
    if route not in (None, {}):
        verify_funnel_route(origin, route)
        if verified_origin(read_status()) != origin:
            raise WebsiteUnavailable("route")
        subprocess.run(funnel_stop_command(), cwd="/", env=ENVIRONMENT,
                       check=True, timeout=30, capture_output=True)
    require_empty_routes()


def start_desktop_funnel(notify):
    # Some new tailnets require the owner to enable Funnel in a browser.
    # Relay only the provider's narrowly validated approval URL to the Pi display.
    from account_events import FUNNEL_PERMISSION
    deadline = time.monotonic() + 300
    with subprocess.Popen(funnel_command(), cwd="/", env=ENVIRONMENT,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as process:
        pending = b""
        shown = False
        try:
            while True:
                left = deadline - time.monotonic()
                if left <= 0 or not select.select([process.stdout], [], [], left)[0]:
                    raise WebsiteUnavailable("approval")
                chunk = os.read(process.stdout.fileno(), 2048)
                pending += chunk
                if len(pending) > 8192:
                    raise WebsiteUnavailable("approval")
                lines = pending.split(b"\n")
                pending = lines.pop() if chunk else b""
                for line in lines:
                    for word in line.decode("ascii", "replace").split():
                        if not shown and FUNNEL_PERMISSION.fullmatch(word):
                            notify("website-permission", word)
                            shown = True
                if not chunk:
                    break
            if process.wait(timeout=max(1, deadline-time.monotonic())):
                raise WebsiteUnavailable("approval")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()


def publish_verified(origin, *, desktop, graphical, guided):
    from account_setup import emit_event, verify_remote_access

    def notify(code, value):
        if desktop:
            emit_event(code, value)

    def step(value):
        notify("website-step", value)

    # A change before launch is never ours to undo.
    step("opening")
    if verified_origin(read_status()) != origin:
        raise WebsiteUnavailable("route")
    require_empty_routes()
    try:
        if desktop:
            start_desktop_funnel(notify)
        else:
            subprocess.run(funnel_command(), cwd="/", env=ENVIRONMENT, check=True, timeout=300)
        verify_funnel_route(origin, current_route())
        step("https")
        wait_for_website(origin, progress=step)
        step("verifying")
        if verified_origin(read_status()) != origin:
            raise WebsiteUnavailable("route")
        verify_funnel_route(origin, current_route())
        if graphical:
            emit_event("helper-finished", "public-configured")
        if guided:
            # Keep the independent account readback inside the rollback boundary.
            verify_remote_access(public=True, expected_origin=origin)
    except BaseException as error:
        try:
            remove_new_route(origin)
        except Exception:
            if not graphical:
                print("WARNING: Public exposure state unknown. Manual local review required.", file=sys.stderr)
            notify("website-error", "unknown")
            raise TailscaleActivationBlocked("Public route status needs review") from error
        if not graphical:
            print("Funnel removal verified")
        notify("website-error", error.reason
               if isinstance(error, WebsiteUnavailable) else "route")
        raise


def activate_funnel(*, via_ssh=False, graphical=False, desktop=False, guided=False):
    from pathlib import Path

    from privileged_helper import verify_trusted_tree

    from filen_activate import (
        verify_local_installation,
        check_root_directory,
    )

    if os.geteuid() != 0:
        raise TailscaleActivationBlocked(
            "Administrator privileges required"
        )

    if not sys.flags.isolated:
        raise TailscaleActivationBlocked(
            "Isolated Python execution required"
        )

    if Path(__file__).resolve().parent != Path(
        "/usr/lib/cloudstick-installer/setup"
    ):
        raise TailscaleActivationBlocked(
            "Trusted installer required"
        )

    if (desktop and (via_ssh or not graphical or not guided)) or (graphical and not (via_ssh or desktop)):
        raise TailscaleActivationBlocked("Graphical setup requires a protected account operation")
    verify_trusted_tree()
    verify_local_installation(ssh_account_setup=via_ssh, desktop_account_setup=desktop)
    require_empty_routes()

    directory = Path("/var/lib/cs-direct-installer-state")
    check_root_directory(directory)
    marker = directory / "funnel-attempt"
    if os.path.lexists(marker):
        if desktop:
            from account_setup import emit_event
            emit_event("website-error", "review")
        raise TailscaleActivationBlocked("Previous public exposure attempt requires review")

    origin = verified_origin(read_status())
    prepare_address = False
    from website_name import check_pending
    check_pending()
    from website_origin import check_prior_change
    check_prior_change()
    if via_ssh or desktop:
        prepare_address = load_installed_record().get("origin") == "https://cloudstick.invalid"
    if not prepare_address:
        verify_installed_origin(origin)

    verify_protected_website(
        "http://127.0.0.1:8091"
    )

    print("Public HTTPS test access")
    print("Website:", origin)
    print("Forwarding:", FUNNEL_TARGET)
    print("Maintenance port 8092 is not forwarded.")
    print("Anyone on the internet can reach this URL.")
    print("Website authentication remains required.")
    print("Use synthetic test files only.")
    print("Funnel can persist after reboot.")
    if prepare_address:
        print("This also configures the website HTTPS address and restarts only the website.")
        print("Original website/guardian files and installation record are backed up for recovery.")

    if graphical:
        from account_setup import approve_connection
        approved = approve_connection(origin)
    else:
        approved = input("Type ENABLE-PUBLIC-TEST-WEBSITE: ").strip() == "ENABLE-PUBLIC-TEST-WEBSITE"
    if not approved:
        raise TailscaleActivationBlocked(
            "Public exposure not authorized"
        )

    verify_local_installation(ssh_account_setup=via_ssh, desktop_account_setup=desktop)
    require_empty_routes()
    if verified_origin(read_status()) != origin:
        raise TailscaleActivationBlocked("Tailscale hostname changed")
    if os.path.lexists(marker):
        raise TailscaleActivationBlocked("Previous public exposure attempt requires review")
    if desktop:
        from account_setup import emit_event
        emit_event("website-step", "preparing")
    if prepare_address:
        from website_origin import configure_origin
        try:
            configure_origin(origin)
        except WebsiteUnavailable as error:
            if desktop:
                emit_event("website-error", error.reason)
            raise
        verify_installed_origin(origin)

    if verified_origin(read_status()) != origin:
        raise TailscaleActivationBlocked(
            "Tailscale hostname changed"
        )

    verify_protected_website(
        "http://127.0.0.1:8091"
    )

    verify_installed_origin(origin)

    # This checkpoint is separate from local installation.
    # A failed activation must not permit blind retries.
    check_root_directory(directory)

    fd = os.open(
        marker,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "w") as handle:
        handle.write("PUBLIC_TEST_AUTHORIZED\n")
        handle.flush()
        os.fsync(handle.fileno())

    directory_fd = os.open(
        directory,
        os.O_RDONLY
        | os.O_DIRECTORY
        | os.O_NOFOLLOW,
    )

    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    publish_verified(origin, desktop=desktop, graphical=graphical, guided=guided)
    if graphical:
        return
    print("PASS: Expected HTTPS proxy configured")
    print("PASS: HTTP authentication challenge verified")
    print("Public test URL:", origin)
    print("External authenticated download testing remains required")
    print("Production exposure is not approved")

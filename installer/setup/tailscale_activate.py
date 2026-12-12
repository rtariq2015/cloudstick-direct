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


def verify_protected_website(origin):
    import urllib.request
    import urllib.error

    class NoRedirect(
        urllib.request.HTTPRedirectHandler
    ):
        def redirect_request(
            self, req, fp, code, msg, headers, newurl
        ):
            return None

    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirect(),
    )

    request = urllib.request.Request(
        origin + "/",
        method="GET",
    )

    try:
        with opener.open(request, timeout=15):
            raise TailscaleActivationBlocked(
                "Website accepted unauthenticated access"
            )

    except urllib.error.HTTPError as error:
        with error:
            if error.code != 401:
                raise TailscaleActivationBlocked(
                    "Expected HTTP 401 authentication challenge"
                )


def verify_funnel_route(origin, data):
    from urllib.parse import urlsplit

    hostname = urlsplit(origin).hostname
    endpoint = hostname + ":443"

    if not isinstance(data, dict):
        raise TailscaleActivationBlocked(
            "Invalid Funnel configuration"
        )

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
    import os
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


def activate_funnel(*, via_ssh=False, graphical=False):
    import os
    import sys
    import time
    import json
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

    if graphical and not via_ssh:
        raise TailscaleActivationBlocked("Graphical setup requires the protected SSH operation")
    verify_trusted_tree()
    verify_local_installation(ssh_account_setup=True) if via_ssh else verify_local_installation()
    require_empty_routes()

    directory = Path("/var/lib/cs-direct-installer-state")
    check_root_directory(directory)
    marker = directory / "funnel-attempt"
    if os.path.lexists(marker):
        raise TailscaleActivationBlocked("Previous public exposure attempt requires review")

    origin = verified_origin(read_status())
    prepare_address = False
    from website_origin import check_prior_change
    check_prior_change()
    if via_ssh:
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

    verify_local_installation(ssh_account_setup=True) if via_ssh else verify_local_installation()
    require_empty_routes()
    if verified_origin(read_status()) != origin:
        raise TailscaleActivationBlocked("Tailscale hostname changed")
    if os.path.lexists(marker):
        raise TailscaleActivationBlocked("Previous public exposure attempt requires review")
    if prepare_address:
        from website_origin import configure_origin
        configure_origin(origin)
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

    try:
        subprocess.run(
            funnel_command(),
            cwd="/",
            env=ENVIRONMENT,
            check=True,
            timeout=300,
        )

        result = subprocess.run(
            [
                BINARY,
                "funnel",
                "status",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
            env=ENVIRONMENT,
        )

        verify_funnel_route(
            origin,
            json.loads(result.stdout),
        )

        verified = False

        for attempt in range(3):
            try:
                verify_protected_website(origin)
                verified = True
                break

            except Exception:
                if attempt < 2:
                    time.sleep(5)

        if not verified:
            raise TailscaleActivationBlocked(
                "Public authentication challenge not verified"
            )

    except BaseException:
        try:
            subprocess.run(
                funnel_stop_command(),
                cwd="/",
                env=ENVIRONMENT,
                check=True,
                timeout=30,
            )

            require_empty_routes()

            print("Funnel removal verified")

        except Exception:
            print(
                "WARNING: Public exposure state unknown. "
                "Manual local review required.",
                file=sys.stderr,
            )

        raise

    if graphical:
        from account_setup import emit_event
        emit_event("helper-finished", "public-configured")
        return
    print("PASS: Expected HTTPS proxy configured")
    print("PASS: HTTP authentication challenge verified")
    print("Public test URL:", origin)
    print("External authenticated download testing remains required")
    print("Production exposure is not approved")

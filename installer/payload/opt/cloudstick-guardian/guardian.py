
#!/usr/bin/env python3

import os
import subprocess
import json
from pathlib import Path

TARGET = "http://127.0.0.1:8092"
PUBLIC = "https://cloudstick.invalid"

def run(*args, timeout=10):
    try:
        p = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""

def report(message):
    print(message, flush=True)

def main():
    # Match the exact enabled value reported by website diagnostics.
    flags = ("--apply",) if os.environ.get("GUARDIAN_RECOVERY") == "1" else ()
    rc, output = run(
        "/usr/bin/python3", "-I",
        "/opt/cloudstick-guardian/wifi_controller.py",
        *flags, timeout=150
    )

    report("Wi-Fi controller: " + output[:500])

    if rc:
        report("Wi-Fi controller unavailable")

    rc, local = run(
        "curl", "-sS", "-o", "/dev/null",
        "-w", "%{http_code}",
        "--max-time", "5", TARGET + "/"
    )

    if rc or local != "200":
        report("Local CloudStick website unavailable")
        return

    report("Local website: healthy")

    rc, clock = run(
        "timedatectl", "show",
        "-p", "NTPSynchronized", "--value"
    )

    if rc == 0 and clock == "yes":
        report("Clock: NTP synchronized")
    else:
        try:
            import time
            data = json.loads(
                Path("/var/lib/cloudstick-guardian/clock.json").read_text()
            )

            age = time.time() - float(data["checked_at"])
            offset = abs(float(data["offset_after_seconds"]))

            if (
                data["status"] == "https-checked"
                and 0 <= age <= 1200
                and offset <= 5
                and int(data["sources"]) >= 2
            ):
                report("Clock: HTTPS verified")
            else:
                report("Clock: verification unavailable or stale")

        except (OSError, ValueError, KeyError, TypeError):
            report("Clock: verification unavailable")

    rc, protected = run(
        "curl", "-sS", "-o", "/dev/null",
        "-w", "%{http_code}", "--max-time", "5",
        "http://127.0.0.1:8091/"
    )

    if rc or protected != "401":
        report("PUBLIC_AUTH_WARNING: Expected HTTP 401")
    else:
        report("PUBLIC_AUTH_OK: Authentication required")

    rc, service = run(
        "systemctl", "is-active", "tailscaled.service"
    )

    if rc or service != "active":
        report("TAILSCALE_OFFLINE: Service unavailable")
        return

    rc, raw = run("tailscale", "status", "--json")

    if rc:
        report("TAILSCALE_UNKNOWN: Status unavailable")
        return

    try:
        status = json.loads(raw)
        state = status.get("BackendState", "Unknown")
        online = status.get("Self", {}).get("Online")

        if state == "Running" and online is True:
            report("TAILSCALE_READY: Agent online")
        else:
            report("TAILSCALE_WARNING: " + str(state))

    except (ValueError, TypeError, AttributeError):
        report("TAILSCALE_UNKNOWN: Status unreadable")

    rc, config = run("tailscale", "funnel", "status")

    if rc:
        report("FUNNEL_UNKNOWN: Configuration unavailable")
    elif PUBLIC in config and "Funnel on" in config:
        report("FUNNEL_CONFIGURED: Public reachability not tested")
    else:
        report("FUNNEL_NOT_CONFIGURED")


# CLOUDSTICK_PUBLIC_PROBE_V2

def publish_public_probe():
    import os
    import time
    import tempfile

    started = time.monotonic()

    rc, code = run(
        "curl", "-sS", "-o", "/dev/null",
        "-w", "%{http_code}",
        "--max-time", "5", PUBLIC + "/",
        timeout=7
    )

    result = {
        "http_code": code,
        "ok": rc == 0 and code == "401",
        "response_ms": round(
            (time.monotonic() - started) * 1000
        ),
        "checked_monotonic": time.monotonic(),
        "boot_id": Path(
            "/proc/sys/kernel/random/boot_id"
        ).read_text().strip()
    }

    folder = Path("/var/lib/cloudstick-public-probe")

    fd, name = tempfile.mkstemp(dir=folder)

    try:
        with os.fdopen(fd, "w") as f:
            json.dump(result, f)
            f.flush()
            os.fsync(f.fileno())

        os.replace(name, folder / "status.json")

    finally:
        if os.path.exists(name):
            os.unlink(name)

    report("Public probe: " + json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    finally:
        publish_public_probe()

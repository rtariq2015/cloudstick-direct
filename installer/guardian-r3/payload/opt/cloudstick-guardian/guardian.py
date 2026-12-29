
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



def check_auth(run, report):
    rc, protected = run(
        "curl", "-sS", "-o", "/dev/null",
        "-w", "%{http_code}", "--max-time", "5",
        "http://127.0.0.1:8091/"
    )

    if rc == 28 or (rc == 0 and protected == "503"):
        report("PUBLIC_AUTH_BUSY: Password check inconclusive")
    elif rc or not protected or protected == "000":
        report("PUBLIC_AUTH_UNAVAILABLE: Password check inconclusive")
    elif protected != "401":
        report("PUBLIC_AUTH_WARNING: Expected HTTP 401")
    else:
        report("PUBLIC_AUTH_OK: Authentication required")

def check_units(run, report):
    for label, unit in (("Website", "cloudstick-direct-ui.service"),
                        ("Filen", "cloudstick-filen-usb.service"),
                        ("Tailscale", "tailscaled.service")):
        rc, output = run("/usr/bin/systemctl", "show", unit,
                         "--property=LoadState,ActiveState,SubState,Result,NRestarts", timeout=4)
        fields = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
        active = fields.get("ActiveState")
        if rc:
            message = "status unavailable"
        elif fields.get("LoadState") == "not-found":
            message = "not installed"
        elif fields.get("LoadState") != "loaded":
            message = "unit unavailable"
        elif active == "failed":
            message = ("restart limit reached, check service logs"
                       if fields.get("Result") == "start-limit-hit" else "failed, check service logs")
        elif active == "activating" and fields.get("SubState") == "auto-restart":
            message = "retry pending"
        elif active == "active" and fields.get("SubState") == "running":
            message = "running"
        elif active == "inactive":
            message = "inactive"
        else:
            message = "changing or unknown"
        count = fields.get("NRestarts", "")
        if (not rc and fields.get("LoadState") == "loaded" and active in ("active", "failed")
                and count.isdecimal() and len(count) <= 10 and int(count)):
            message += f" · {int(count)} automatic restart requests"
        report(label + " service: " + message)


def check_local(run, report, target):
    rc, code = run("curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
                   "--max-time", "5", target + "/")
    if rc == 0 and code == "200":
        report("Local website: healthy")
    elif rc == 0 and code == "503":
        report("Local website responding: storage or page temporarily unavailable")
    else:
        report("Local CloudStick website unavailable")


def main():
    check_units(run, report)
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

    check_local(run, report, TARGET)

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

    check_auth(run, report)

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

    skipped = PUBLIC == ("https://" + "cloudstick.invalid")
    code = elapsed = None
    ok = False
    if not skipped:
        started = time.monotonic()
        rc, code = run(
            "curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
            "--max-time", "5", PUBLIC + "/", timeout=7
        )
        elapsed = round((time.monotonic() - started) * 1000)
        ok = rc == 0 and code == "401"
    result = {
        "skipped": skipped,
        "http_code": code,
        "ok": ok,
        "response_ms": elapsed,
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

    if skipped:
        report("Public check skipped: no public address set")
    else:
        report("Public probe: " + json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    finally:
        publish_public_probe()

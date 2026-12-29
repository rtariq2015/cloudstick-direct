"""Read-only checks inserted into the existing Guardian timer job."""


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

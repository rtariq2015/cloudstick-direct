"""Offline projection of a validated Manager reading, safe for a read-only UI.

The caller supplies the collection time and verifies the source boot separately.
No raw identifiers, addresses, credentials, service logs or paths are returned.
"""
from datetime import UTC
from pathlib import Path
from uuid import UUID


def boot_id():
    try:
        return UUID(Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    except (OSError, ValueError):
        return None


def last_event():
    try:
        with Path("/run/cloudstick-usb-watch/status").open(encoding="ascii") as stream:
            value = stream.read(64).strip()
        return value if value in PORT_STATES else None
    except (OSError, UnicodeError):
        return None


PORT_STATES = frozenset({
    "configured", "detached", "detached-ejected", "ejected", "suspended-media-loaded",
    "suspended-ejected", "transition", "recovered", "recovery-waiting", "recovery-unconfirmed",
})


def snapshot(report, observed_at, *, same_boot, monitor_active, port=None):
    """Render one collection without carrying health across boots or probes."""
    if report.get("status") != "DIAGNOSTICS_COMPLETE":
        raise ValueError("Use validated Manager diagnostics")
    return project(report["system"]["services"], observed_at, same_boot=same_boot,
                   monitor_active=monitor_active, port=port, report=report)


def project(services, observed_at, *, same_boot, monitor_active, port, report=None, mount=None):
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        raise ValueError("A timezone is required")
    current = same_boot is True
    fields = {}

    def reading(name, source, value, missing):
        if not current:
            value, missing = None, "boot-unconfirmed"
        fields[name] = {"source": source, "value": value, "reason": missing if value is None else None}

    for key, unit in (("website", "cloudstick-direct-ui.service"),
                      ("guardian", "cloudstick-guardian.timer"),
                      ("filen_service", "cloudstick-filen-usb.service"),
                      ("tailscale_service", "tailscaled.service")):
        state = services.get(unit, "unknown")
        reading(key, "systemd", None if state == "unknown" else state, "service-unconfirmed")
    reading("usb_monitor", "systemd", monitor_active, "service-unconfirmed")
    for name, key, source, missing in (
        ("password_challenge_http", "website_http", "website", "no-response"),
        ("health_http", "health_http", "website", "no-response"),
    ):
        reading(name, source, report[key] if report else None, missing if report else "not-checked")
    reading("read_only_mount", "findmnt" if report else "mountinfo",
            report["readonly_usb"] if report else mount, "mount-unconfirmed")
    reading("usb_last_event", "usb-watch",
            port if monitor_active is True and port in PORT_STATES else None,
            "event-unavailable" if monitor_active is True else "monitor-unconfirmed")
    reading("filen_verified", "file-comparison", None, "comparison-required")
    return {"schema": 1, "observed_at": observed_at.astimezone(UTC).isoformat(), "fields": fields}

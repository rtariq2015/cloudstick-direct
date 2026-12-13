#!/usr/bin/env python3
"""Registered local and private Tailscale routes.

Read-only connection selection.
Does not configure Tailscale or change network settings.
"""

import ipaddress
import re

from contextlib import closing

from device_registry import (
    EnrollmentBlocked,
    validate_name,
)

from ssh_connection import Device


TAILSCALE_NETWORK = ipaddress.ip_network(
    "100.64.0.0/10"
)

MODES = frozenset({
    "automatic",
    "local",
    "tailscale",
})

TRANSIENT_ERRORS = frozenset({
    "CONNECTION_UNAVAILABLE",
    "CONNECTION_TIMEOUT",
    "HOST_NOT_FOUND",
})


def validate_tailscale_address(address):
    if not isinstance(address, str):
        raise EnrollmentBlocked(
            "Invalid Tailscale address"
        )

    try:
        ip = ipaddress.IPv4Address(address)

    except ValueError:
        ip = None

    if ip is not None:

        if ip not in TAILSCALE_NETWORK:
            raise EnrollmentBlocked(
                "Private Tailscale address required"
            )

        return str(ip)

    hostname = address.lower()

    if not re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"\."
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        r"\.ts\.net",
        hostname,
    ):
        raise EnrollmentBlocked(
            "Invalid Tailscale hostname"
        )

    return hostname


class ConnectionRoutes:

    def __init__(self, registry):
        self.registry = registry

        with closing(registry.connect()) as db:

            db.execute("""
                CREATE TABLE IF NOT EXISTS
                    private_routes (
                        name TEXT PRIMARY KEY,
                        address TEXT NOT NULL,
                        fingerprint TEXT NOT NULL
                    )
            """)

            db.commit()

    def register_tailscale(
        self,
        name,
        address,
        *,
        expected_fingerprint=None,
    ):
        validate_name(name)

        record = self.registry.get(name)

        address = validate_tailscale_address(
            address
        )

        if address == record["host"] or self.get_tailscale(name) == record["host"]:
            raise EnrollmentBlocked(
                "Duplicate connection address"
            )

        with closing(
            self.registry.connect()
        ) as db:
            if expected_fingerprint is not None:
                db.execute("BEGIN IMMEDIATE")
                current = db.execute("SELECT fingerprint FROM devices WHERE name=?", (name,)).fetchone()
                private = db.execute("SELECT address, fingerprint FROM private_routes WHERE name=?", (name,)).fetchone()
                if current != (expected_fingerprint,) or private not in (None, (address, expected_fingerprint)):
                    raise EnrollmentBlocked("Saved device or private address changed")
                if db.execute("""
                    SELECT 1 FROM private_routes JOIN devices USING (name, fingerprint)
                    WHERE private_routes.name != ? AND private_routes.address = ? AND devices.port = ?
                """, (name, address, record["port"])).fetchone():
                    raise EnrollmentBlocked("Private address already registered")
            db.execute("""
                INSERT INTO private_routes
                    (name, address, fingerprint)
                VALUES (?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    address=excluded.address,
                    fingerprint=excluded.fingerprint
            """, (
                name,
                address,
                record["fingerprint"],
            ))

            db.commit()

        return {
            "status": "ROUTE_SAVED_UNVERIFIED",
            "address": address,
        }

    def get_tailscale(self, name):
        record = self.registry.get(name)

        with closing(
            self.registry.connect()
        ) as db:

            row = db.execute("""
                SELECT address, fingerprint
                FROM private_routes
                WHERE name=?
            """, (name,)).fetchone()

        if row is None:
            return None

        if row[1] != record["fingerprint"]:
            raise EnrollmentBlocked(
                "Route identity mismatch"
            )

        return validate_tailscale_address(
            row[0]
        )

    def find_enrollment(self, device, address):
        with closing(self.registry.connect()) as db:
            names = db.execute("""
                SELECT devices.name FROM devices LEFT JOIN private_routes USING (name, fingerprint)
                WHERE devices.port = ? AND (devices.host = ? COLLATE NOCASE
                    OR (? != '' AND private_routes.address = ?))
            """, (device.port, device.host, address, address)).fetchall()
        if not names:
            return None
        if len(names) != 1:
            raise EnrollmentBlocked("These addresses belong to different saved devices.")
        name, = names[0]
        record = self.registry.get(name)
        saved = self.get_tailscale(name)
        if (address and address == device.host and address == saved and
                (device.username, device.port) == (record["username"], record["port"])):
            return record, saved
        if (record["host"].lower(), record["username"], record["port"]) != (
                device.host.lower(), device.username, device.port):
            raise EnrollmentBlocked("This address already belongs to a saved device. Use its saved connection details.")
        if address and saved and address != saved:
            raise EnrollmentBlocked("This device has a different saved Tailscale address. Review it in Advanced connection settings.")
        return record, saved

    def candidates(
        self,
        name,
        mode="automatic",
    ):
        if (
            not isinstance(mode, str)
            or mode not in MODES
        ):
            raise EnrollmentBlocked(
                "Invalid connection mode"
            )

        record = self.registry.get(name)

        local = Device(
            record["host"],
            record["username"],
            record["port"],
        )

        address = self.get_tailscale(name)
        if address == record["host"]:
            if mode == "local":
                raise EnrollmentBlocked("Only private access is saved for this device")
            return [("tailscale", local)]
        if mode == "local":
            return [("local", local)]

        if address is None:

            if mode == "tailscale":
                raise EnrollmentBlocked(
                    "Tailscale route not configured"
                )

            return [("local", local)]

        remote = Device(
            address,
            record["username"],
            record["port"],
        )

        if mode == "tailscale":
            return [("tailscale", remote)]

        return [
            ("local", local),
            ("tailscale", remote),
        ]

    def inspect(
        self,
        name,
        probe,
        mode="automatic",
        *,
        authentication="SSH key",
        password_session=None,
    ):
        from ssh_auth import selected_probe
        probe = selected_probe(probe, authentication, password_session)
        attempts = []
        candidates = self.candidates(
            name, mode
        )

        for route, device in candidates:

            result = (
                self.registry
                .inspect_with_endpoint(
                    name,
                    probe,
                    endpoint=device,
                )
            )

            if (
                not isinstance(result, dict)
                or not isinstance(
                    result.get("status"), str
                )
            ):
                raise EnrollmentBlocked(
                    "Invalid connection result"
                )

            attempts.append({
                "route": route,
                "status": result["status"],
            })

            report = dict(result)

            report["connection_route"] = route
            report["connection_attempts"] = (
                list(attempts)
            )

            # Identity, authentication, and
            # unknown failures must not fall back.
            if (
                result["status"]
                not in TRANSIENT_ERRORS
            ):
                return report

        return report

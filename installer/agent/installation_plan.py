#!/usr/bin/env python3
"""Validated, persistent installation plans.

Does not authorize or perform installation.
"""

import hashlib
import json
import re
import runpy
from pathlib import Path

from dataclasses import asdict, dataclass

from operation_store import OperationBlocked
from operating_mode import validate_mode

# The standalone agent deliberately does not add setup to its import path.
DESTINATION = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "setup" / "filen_destination.py")
)["DESTINATION"]


@dataclass(frozen=True)
class InstallationPlan:
    release_sha256: str
    shared_folder: str = "QA"
    enable_filen: bool = False
    enable_tailscale: bool = False
    filen_destination: str = ""
    operating_mode: str = "preserve"

    def __post_init__(self):
        validate_mode(self.operating_mode)

        if (
            not isinstance(
                self.release_sha256, str
            )
            or not re.fullmatch(
                r"[a-f0-9]{64}",
                self.release_sha256,
            )
        ):
            raise OperationBlocked(
                "Invalid release checksum"
            )

        if (
            not isinstance(
                self.shared_folder, str
            )
            or not re.fullmatch(
                r"[A-Za-z0-9_-]{1,64}",
                self.shared_folder,
            )
        ):
            raise OperationBlocked(
                "Invalid shared folder"
            )

        reserved = {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }

        if self.shared_folder.upper() in reserved:
            raise OperationBlocked(
                "Reserved USB folder name"
            )

        for value in (
            self.enable_filen,
            self.enable_tailscale,
        ):
            if type(value) is not bool:
                raise OperationBlocked(
                    "Invalid optional component setting"
                )

        if self.enable_filen:
            if (
                not isinstance(
                    self.filen_destination, str
                )
                or not DESTINATION.fullmatch(self.filen_destination)
            ):
                raise OperationBlocked(
                    "Invalid Filen destination. Use 1–8 folders of 1–64 letters, digits, hyphens or underscores."
                )

        elif self.filen_destination != "":
            raise OperationBlocked(
                "Disabled Filen must have no destination"
            )

    def components(self):
        result = [
            "DEPENDENCIES",
            "BOOT",
        ]

        if self.enable_tailscale:
            result.append("TAILSCALE")

        result.extend([
            "USB",
            "WEBSITE",
        ])

        if self.enable_filen:
            result.append("FILEN")

        return tuple(result)

    def serialize(self):
        return json.dumps(
            {
                "schema_version": 2,
                "configuration": asdict(self),
            },
            sort_keys=True,
            separators=(",", ":"),
        )

    def digest(self):
        return hashlib.sha256(
            self.serialize().encode("utf-8")
        ).hexdigest()

    @classmethod
    def deserialize(cls, value):
        if (
            not isinstance(value, str)
            or len(value) > 8192
        ):
            raise OperationBlocked(
                "Invalid stored plan"
            )

        try:
            data = json.loads(value)

            if (
                not isinstance(data, dict)
                or set(data) != {
                    "schema_version",
                    "configuration",
                }
                or type(data["schema_version"])
                is not int
                or data["schema_version"] != 2
            ):
                raise ValueError(
                    "Unknown plan schema"
                )

            configuration = data[
                "configuration"
            ]

            if (
                not isinstance(
                    configuration, dict
                )
                or set(configuration) != {
                    "release_sha256",
                    "shared_folder",
                    "enable_filen",
                    "enable_tailscale",
                    "filen_destination",
                    "operating_mode",
                }
            ):
                raise ValueError(
                    "Invalid plan fields"
                )

            return cls(**configuration)

        except (ValueError, TypeError) as error:
            raise OperationBlocked(
                "Invalid stored installation plan"
            ) from error


class PlanStore:

    def __init__(self, store):
        self.store = store

        with store.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS
                    installation_plans (
                    operation_id TEXT PRIMARY KEY,
                    plan TEXT NOT NULL,
                    digest TEXT NOT NULL,
                    FOREIGN KEY(operation_id)
                        REFERENCES operations(id)
                )
            """)

    def bind(self, operation_id, plan):
        if not isinstance(
            plan, InstallationPlan
        ):
            raise OperationBlocked(
                "Validated installation plan required"
            )

        with self.store.transaction() as db:
            record = self.store.read(
                db, operation_id
            )

            if (
                record["kind"] != "INSTALL"
                or record["component"] != "CORE"
                or record["state"] != "QUEUED"
            ):
                raise OperationBlocked(
                    "Queued core installation required"
                )

            existing = db.execute(
                """
                SELECT operation_id
                FROM installation_plans
                WHERE operation_id=?
                """,
                (operation_id,),
            ).fetchone()

            if existing is not None:
                raise OperationBlocked(
                    "Installation plan already bound"
                )

            db.execute(
                """
                INSERT INTO installation_plans
                VALUES (?, ?, ?)
                """,
                (
                    operation_id,
                    plan.serialize(),
                    plan.digest(),
                ),
            )

        return plan

    def load(self, operation_id):
        with self.store.transaction() as db:
            self.store.read(
                db, operation_id
            )

            row = db.execute(
                """
                SELECT plan, digest
                FROM installation_plans
                WHERE operation_id=?
                """,
                (operation_id,),
            ).fetchone()

        if row is None:
            raise OperationBlocked(
                "Installation plan unavailable"
            )

        plan = InstallationPlan.deserialize(
            row["plan"]
        )

        if (
            plan.serialize() != row["plan"]
            or plan.digest() != row["digest"]
        ):
            raise OperationBlocked(
                "Installation plan integrity failure"
            )

        return plan


class PlannedInstaller:
    """Internal development integration.

    Does not grant remote administrator access.
    """

    def __init__(self, coordinator):
        self.coordinator = coordinator
        self.plans = PlanStore(
            coordinator.store
        )

    def run(self, operation_id):
        plan = self.plans.load(operation_id)

        return self.coordinator.run(
            operation_id,
            plan.components(),
        )

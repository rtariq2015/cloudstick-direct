#!/usr/bin/env python3
"""Modular operation coordination foundation.

Only registered internal component handlers are used.
No production handlers are enabled by this module.
"""

import fcntl
import os
import stat

from dataclasses import dataclass
from contextlib import contextmanager

from operation_store import (
    OperationBlocked,
    COMPONENTS,
)


@dataclass(frozen=True)
class ComponentHandler:
    component: str
    execute: object
    verify: object

    def __post_init__(self):
        if self.component not in COMPONENTS:
            raise OperationBlocked(
                "Unsupported component"
            )

        if not callable(self.execute):
            raise OperationBlocked(
                "Execution handler required"
            )

        if not callable(self.verify):
            raise OperationBlocked(
                "Verification handler required"
            )


class Coordinator:

    def __init__(self, store, handlers):
        self.store = store
        self.handlers = {}

        for handler in handlers:
            if not isinstance(
                handler, ComponentHandler
            ):
                raise OperationBlocked(
                    "Invalid component handler"
                )

            if handler.component in self.handlers:
                raise OperationBlocked(
                    "Duplicate component handler"
                )

            self.handlers[
                handler.component
            ] = handler

    @contextmanager
    def execution_lock(self):
        self.store.check_directory()

        path = (
            self.store.directory
            / "execution.lock"
        )

        fd = os.open(
            path,
            os.O_RDWR
            | os.O_CREAT
            | os.O_NOFOLLOW
            | os.O_NONBLOCK,
            0o600,
        )

        try:
            info = os.fstat(fd)

            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode)
                != 0o600
                or info.st_nlink != 1
            ):
                raise OperationBlocked(
                    "Unsafe execution lock"
                )

            try:
                fcntl.flock(
                    fd,
                    fcntl.LOCK_EX
                    | fcntl.LOCK_NB,
                )
            except BlockingIOError as error:
                raise OperationBlocked(
                    "Another worker is active"
                ) from error

            yield

        finally:
            os.close(fd)

    def validate_plan(self, components):
        if (
            not isinstance(
                components, (list, tuple)
            )
            or not components
            or len(components) > len(COMPONENTS)
        ):
            raise OperationBlocked(
                "Invalid execution plan"
            )

        for name in components:
            if (
                not isinstance(name, str)
                or name not in self.handlers
            ):
                raise OperationBlocked(
                    "Component handler unavailable"
                )

        if len(set(components)) != len(components):
            raise OperationBlocked(
                "Duplicate execution stage"
            )

        return tuple(components)

    def recover_interrupted_worker(self):
        with self.execution_lock():
            record = self.store.active()

            if record is None:
                return None

            if record["state"] == "RUNNING":
                return self.store.transition(
                    record["id"],
                    "RECOVERY_REQUIRED",
                )

            return record

    def run(self, operation_id, components):
        plan = self.validate_plan(components)

        with self.execution_lock():
            record = self.store.get(
                operation_id
            )

            if record["state"] != "QUEUED":
                raise OperationBlocked(
                    "Operation is not queued"
                )

            self.store.transition(
                operation_id,
                "RUNNING",
            )

            for component in plan:
                handler = self.handlers[
                    component
                ]

                self.store.record_stage(
                    operation_id,
                    component,
                    "STAGE_STARTED",
                )

                try:
                    handler.execute()

                    if handler.verify() is not True:
                        raise OperationBlocked(
                            "Component verification failed"
                        )

                except Exception:
                    # Raw exceptions may contain
                    # credentials or private paths.
                    # Record only controlled events.
                    self.store.record_stage(
                        operation_id,
                        component,
                        "STAGE_FAILED",
                    )

                    return self.store.transition(
                        operation_id,
                        "RECOVERY_REQUIRED",
                    )

                self.store.record_stage(
                    operation_id,
                    component,
                    "STAGE_VERIFIED",
                )

            self.store.transition(
                operation_id,
                "VERIFIED",
            )

            return self.store.transition(
                operation_id,
                "COMPLETED",
            )

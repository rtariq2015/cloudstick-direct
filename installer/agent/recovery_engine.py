#!/usr/bin/env python3
"""Controlled component recovery.

Internal development module.
Production repair handlers are not enabled.
"""

from dataclasses import dataclass

from diagnostics import DIAGNOSES
from operation_store import (
    COMPONENTS,
    MAX_RETRIES,
    OperationBlocked,
)


@dataclass(frozen=True)
class RecoveryHandler:
    component: str
    reason: str
    preflight: object
    repair: object
    verify: object

    def __post_init__(self):
        if self.component not in COMPONENTS:
            raise OperationBlocked(
                "Invalid recovery component"
            )

        diagnosis = DIAGNOSES.get(self.reason)

        if (
            diagnosis is None
            or not diagnosis.recovery_candidate
        ):
            raise OperationBlocked(
                "Automatic recovery not permitted"
            )

        for callback in (
            self.preflight,
            self.repair,
            self.verify,
        ):
            if not callable(callback):
                raise OperationBlocked(
                    "Recovery callback required"
                )


class RecoveryEngine:

    def __init__(self, coordinator, handlers):
        self.coordinator = coordinator
        self.store = coordinator.store
        self.handlers = {}

        for handler in handlers:
            if not isinstance(
                handler, RecoveryHandler
            ):
                raise OperationBlocked(
                    "Invalid recovery handler"
                )

            key = (
                handler.component,
                handler.reason,
            )

            if key in self.handlers:
                raise OperationBlocked(
                    "Duplicate recovery handler"
                )

            self.handlers[key] = handler

    def latest_failure(self, operation_id):
        events = self.store.history(
            operation_id
        )

        for event in reversed(events):
            code = event["code"]

            if code.startswith("DIAGNOSTIC_"):
                return (
                    event["component"],
                    code.removeprefix(
                        "DIAGNOSTIC_"
                    ),
                )

        return None

    def report(
        self,
        operation_id,
        status,
        component=None,
        reason=None,
    ):
        record = self.store.get(
            operation_id
        )

        return {
            "operation_id": operation_id,
            "status": status,
            "component": component,
            "reason": reason,
            "retries": record["retries"],
            "operation_state": record["state"],
            "installation_resumed": False,
        }

    def recover(self, operation_id):
        with self.coordinator.execution_lock():
            record = self.store.get(
                operation_id
            )

            if (
                record["state"]
                != "RECOVERY_REQUIRED"
            ):
                raise OperationBlocked(
                    "Recovery state required"
                )

            events = self.store.history(
                operation_id
            )

            failure_index = max(
                (index for index, event in enumerate(events)
                 if event["code"].startswith("DIAGNOSTIC_")),
                default=-1,
            )
            current_events = events[failure_index + 1:]

            if any(
                event["code"]
                == "REPAIR_VERIFIED"
                for event in current_events
            ):
                return self.report(
                    operation_id,
                    "REPAIR_ALREADY_VERIFIED",
                )

            attempt_events = [
                event["code"]
                for event in current_events
                if event["code"] in {
                    "RETRY_RESERVED",
                    "REPAIR_STARTED",
                    "REPAIR_FAILED",
                    "REPAIR_VERIFIED",
                }
            ]

            if (
                attempt_events
                and attempt_events[-1] in {
                    "RETRY_RESERVED",
                    "REPAIR_STARTED",
                }
            ):
                return self.report(
                    operation_id,
                    "INTERRUPTED_REPAIR_REVIEW_REQUIRED",
                )

            failure = self.latest_failure(
                operation_id
            )

            if failure is None:
                return self.report(
                    operation_id,
                    "MANUAL_REVIEW_REQUIRED",
                )

            component, reason = failure

            handler = self.handlers.get(
                (component, reason)
            )

            if handler is None:
                return self.report(
                    operation_id,
                    "MANUAL_REVIEW_REQUIRED",
                    component,
                    reason,
                )

            remaining = (
                MAX_RETRIES - record["retries"]
            )

            if remaining <= 0:
                return self.report(
                    operation_id,
                    "RETRY_LIMIT_EXHAUSTED",
                    component,
                    reason,
                )


            try:
                ready = (
                    handler.preflight()
                    is True
                )
            except Exception:
                ready = False

            if not ready:
                self.store.record_recovery(
                    operation_id,
                    component,
                    "REPAIR_BLOCKED",
                )

                return self.report(
                    operation_id,
                    "REPAIR_BLOCKED",
                    component,
                    reason,
                )

            self.store.reserve_retry(
                operation_id
            )

            self.store.record_recovery(
                operation_id,
                component,
                "REPAIR_STARTED",
            )

            try:
                handler.repair()

                verified = (
                    handler.verify()
                    is True
                )

            except Exception:
                # Never record raw exception text.
                verified = False

            if verified:
                self.store.record_recovery(
                    operation_id,
                    component,
                    "REPAIR_VERIFIED",
                )

                return self.report(
                    operation_id,
                    "REPAIR_VERIFIED",
                    component,
                    reason,
                )

            self.store.record_recovery(
                operation_id,
                component,
                "REPAIR_FAILED",
            )

            # Do not repeat a potentially partially
            # applied repair without fresh review.
            return self.report(
                operation_id,
                "REPAIR_FAILED_REVIEW_REQUIRED",
                component,
                reason,
            )

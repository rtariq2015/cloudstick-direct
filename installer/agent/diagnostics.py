#!/usr/bin/env python3
"""Structured diagnostic classification.

No commands, repairs, or privileged operations
are executed by this module.
"""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Diagnosis:
    code: str
    description: str
    recommendation: str
    recovery_candidate: bool


DIAGNOSES = MappingProxyType({
    "STAGING_BUSY": Diagnosis(
        "STAGING_BUSY",
        "Package staging is busy",
        "Wait for the existing staging operation.",
        False,
    ),
    "NETWORK_UNAVAILABLE": Diagnosis(
        "NETWORK_UNAVAILABLE",
        "Network connection unavailable",
        "Verify connectivity before retrying.",
        True,
    ),
    "DOWNLOAD_INCOMPLETE": Diagnosis(
        "DOWNLOAD_INCOMPLETE",
        "Software download incomplete",
        "Verify the download and restart safely.",
        True,
    ),
    "DEPENDENCY_MISSING": Diagnosis(
        "DEPENDENCY_MISSING",
        "Required dependency missing",
        "Check the approved dependency list.",
        True,
    ),
    "PACKAGE_MANAGER_BUSY": Diagnosis(
        "PACKAGE_MANAGER_BUSY",
        "Package manager is busy",
        "Wait for the existing operation to finish.",
        True,
    ),
    "SERVICE_UNAVAILABLE": Diagnosis(
        "SERVICE_UNAVAILABLE",
        "Required service is unavailable",
        "Inspect service state and dependencies.",
        True,
    ),
    "STORAGE_INSUFFICIENT": Diagnosis(
        "STORAGE_INSUFFICIENT",
        "Insufficient available storage",
        "Request additional storage without deleting files.",
        False,
    ),
    "AUTHENTICATION_REQUIRED": Diagnosis(
        "AUTHENTICATION_REQUIRED",
        "Account authorization required",
        "Request authentication from the owner.",
        False,
    ),
    "PERMISSION_DENIED": Diagnosis(
        "PERMISSION_DENIED",
        "Required permission denied",
        "Review the authorization boundary.",
        False,
    ),
    "INTEGRITY_FAILURE": Diagnosis(
        "INTEGRITY_FAILURE",
        "Integrity verification failed",
        "Do not execute or install the affected artifact.",
        False,
    ),
    "USB_UNSAFE": Diagnosis(
        "USB_UNSAFE",
        "USB storage is not safe to modify",
        "Request safe USB detachment and verification.",
        False,
    ),
    "FILESYSTEM_ERROR": Diagnosis(
        "FILESYSTEM_ERROR",
        "Filesystem problem detected",
        "Preserve storage and request manual review.",
        False,
    ),
    "VERIFICATION_FAILED": Diagnosis(
        "VERIFICATION_FAILED",
        "Component verification failed",
        "Inspect the component before repeating operations.",
        False,
    ),
    "WORKER_INTERRUPTED": Diagnosis(
        "WORKER_INTERRUPTED",
        "Previous execution was interrupted",
        "Verify completed work before continuation.",
        False,
    ),
    "UNKNOWN_FAILURE": Diagnosis(
        "UNKNOWN_FAILURE",
        "Unclassified component failure",
        "Collect diagnostics and request manual review.",
        False,
    ),
})


class ComponentFailure(RuntimeError):

    def __init__(self, code):
        if (
            not isinstance(code, str)
            or code not in DIAGNOSES
        ):
            raise ValueError(
                "Unsupported diagnostic code"
            )

        self.code = code
        super().__init__(DIAGNOSES[code].description)


def classify(error):
    # Never classify by arbitrary exception text.
    # Production handlers must supply verified codes.
    if isinstance(error, ComponentFailure):
        return DIAGNOSES.get(
            error.code,
            DIAGNOSES["UNKNOWN_FAILURE"],
        )

    return DIAGNOSES["UNKNOWN_FAILURE"]


def explain(code):
    if not isinstance(code, str):
        return DIAGNOSES["UNKNOWN_FAILURE"]

    return DIAGNOSES.get(
        code,
        DIAGNOSES["UNKNOWN_FAILURE"],
    )


def diagnostic_event(code):
    if (
        not isinstance(code, str)
        or code not in DIAGNOSES
    ):
        raise ValueError(
            "Unsupported diagnostic code"
        )

    return "DIAGNOSTIC_" + code


DIAGNOSTIC_EVENTS = frozenset(
    diagnostic_event(code)
    for code in DIAGNOSES
)

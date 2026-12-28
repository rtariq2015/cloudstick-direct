#!/usr/bin/env python3
"""Desktop and headless environment policy.

Read-only planning. No system configuration changes.
"""

from operation_store import OperationBlocked


MODES = frozenset({
    "preserve",
    "desktop",
    "headless",
})

TARGETS = frozenset({
    "graphical.target",
    "multi-user.target",
})


def validate_mode(mode):
    if (
        not isinstance(mode, str)
        or mode not in MODES
    ):
        raise OperationBlocked(
            "Invalid operating environment"
        )

    return mode


def assess_environment(
    requested_mode,
    current_target,
    desktop_available,
    available_memory,
    *, qualified_minimum_bytes=None,
):
    validate_mode(requested_mode)

    if (
        not isinstance(current_target, str)
        or type(desktop_available) is not bool
        or type(available_memory) is not int
        or not 0 <= available_memory < 2**63
    ):
        raise OperationBlocked(
            "Invalid environment information"
        )

    if qualified_minimum_bytes is not None and (
        type(qualified_minimum_bytes) is not int
        or not 0 < qualified_minimum_bytes < 2**63
    ):
        raise OperationBlocked("Invalid qualified memory threshold")

    if available_memory == 0:
        memory_status = "MEMORY_UNAVAILABLE"
    elif qualified_minimum_bytes is None:
        memory_status = "MEMORY_QUALIFICATION_REQUIRED"
    elif available_memory < qualified_minimum_bytes:
        memory_status = "BELOW_QUALIFIED_MINIMUM"
    else:
        memory_status = "MEETS_SUPPLIED_MINIMUM"

    result = {
        "memory_status": memory_status,
        "qualified_minimum_bytes": qualified_minimum_bytes,
        "memory_admission_passed": memory_status == "MEETS_SUPPLIED_MINIMUM",
        "requested_mode": requested_mode,
        "current_target": current_target,
        "desktop_available": desktop_available,
        "available_memory": available_memory,
        "proposed_target": None,
        "desktop_installation_required": False,
        "administrator_approval_required": False,
        "changes_performed": False,
        "execution_authorized": False,
    }

    if current_target not in TARGETS:
        result["status"] = (
            "ENVIRONMENT_REVIEW_REQUIRED"
        )
        return result

    if requested_mode == "preserve":
        result["status"] = "PRESERVE_EXISTING"
        return result

    if requested_mode == "desktop":

        if not desktop_available:
            result["status"] = (
                "DESKTOP_INSTALLATION_REQUIRED"
            )

            result[
                "desktop_installation_required"
            ] = True

            result[
                "administrator_approval_required"
            ] = True

            return result

        target = "graphical.target"

    else:
        target = "multi-user.target"

    result["proposed_target"] = target

    if current_target == target:
        result["status"] = (
            "REQUESTED_BOOT_MODE_CONFIGURED"
        )

    else:
        result["status"] = "MODE_CHANGE_REQUIRED"

        result[
            "administrator_approval_required"
        ] = True

    return result

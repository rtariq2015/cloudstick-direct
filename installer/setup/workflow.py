#!/usr/bin/env python3
"""CloudStick installation workflow simulation."""

import argparse
import json

from executor import (
    InstallationBlocked,
    check_authorization,
)


def build_workflow(remote=True, filen=True):
    stages = [
        ("preflight", "Verify system compatibility"),
        ("authorization", "Confirm installation authorization"),
        ("dependencies", "Install required software"),
        ("boot", "Verify USB boot configuration"),
        ("payload", "Verify CloudStick application files"),
        ("credentials", "Configure website authentication"),
        ("storage", "Prepare USB storage and shared folder"),
        ("services", "Install CloudStick background services"),
        ("commission", "Activate and verify local services"),
    ]

    if remote:
        stages.extend([
            ("tailscale", "Configure Tailscale"),
            ("remote_auth", "Verify remote authorization"),
            ("remote_check", "Verify protected website"),
        ])

    if filen:
        stages.extend([
            ("filen_client", "Install native Filen client"),
            ("filen_auth", "Verify Filen account"),
            ("filen_folder", "Configure backup destination"),
            ("filen_service", "Configure automatic backup"),
            ("filen_check", "Verify synthetic backup"),
        ])

    stages.extend([
        ("diagnostics", "Run final system checks"),
        ("receipt", "Generate installation summary"),
    ])

    return stages


def simulate_workflow(
    host,
    approved,
    remote=True,
    filen=True,
    fail_at=None,
):
    check_authorization(host, approved)

    stages = build_workflow(remote, filen)
    identifiers = {key for key, _ in stages}

    if fail_at is not None and fail_at not in identifiers:
        raise ValueError("Unknown failure stage")

    results = []
    stopped = False

    for key, description in stages:
        if stopped:
            status = "NOT_RUN"
        elif key == fail_at:
            status = "SIMULATED_FAILURE"
            stopped = True
        else:
            status = "SIMULATED_PASS"

        results.append({
            "stage": key,
            "description": description,
            "status": status,
        })

    return {
        "mode": "SIMULATION",
        "simulation_completed": not stopped,
        "installation_performed": False,
        "results": results,
    }


def synthetic_host():
    return {
        "checks": {
            "Supported Raspberry Pi": True,
            "Supported operating system": True,
            "Required Pi account": True,
            "Maintenance account available": True,
            "Fresh installation": True,
            "Sufficient storage": True,
            "Systemd available": True,
        }
    }


def self_test():
    host = synthetic_host()

    result = simulate_workflow(host, True)

    if not result["simulation_completed"]:
        raise RuntimeError("Workflow failed")

    print("PASS: Complete installation sequence")

    result = simulate_workflow(
        host, True, remote=False, filen=False
    )

    names = {
        row["stage"] for row in result["results"]
    }

    if "tailscale" in names or "filen_client" in names:
        raise RuntimeError("Optional stages not excluded")

    print("PASS: Optional components excluded correctly")

    stages = build_workflow()

    for failure, _ in stages:
        result = simulate_workflow(
            host, True, fail_at=failure
        )

        if result["simulation_completed"]:
            raise RuntimeError("Failure reported as success")

        seen_failure = False

        for row in result["results"]:
            if seen_failure and row["status"] != "NOT_RUN":
                raise RuntimeError("Continued after failure")

            if row["stage"] == failure:
                if row["status"] != "SIMULATED_FAILURE":
                    raise RuntimeError("Failure not recorded")
                seen_failure = True

        if not seen_failure:
            raise RuntimeError("Failure stage missing")

    print(
        f"PASS: Safe stop tested at all "
        f"{len(stages)} installation stages"
    )

    try:
        simulate_workflow(host, False)
    except InstallationBlocked:
        print("PASS: Unauthorized workflow blocked")
    else:
        raise RuntimeError("Authorization bypass")

    result = simulate_workflow(host, True)

    if result["installation_performed"]:
        raise RuntimeError("Simulation reported real install")

    print("PASS: Simulation performs no system changes")
    print("SUCCESS: Installation workflow tests passed")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("self-test", "preview"),
    )

    args = parser.parse_args()

    if args.action == "self-test":
        self_test()
    else:
        print(json.dumps(
            simulate_workflow(synthetic_host(), True),
            indent=2,
        ))


if __name__ == "__main__":
    main()

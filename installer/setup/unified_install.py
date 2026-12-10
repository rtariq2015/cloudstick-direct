"""Headless product adapter; planning and verification grant no install authority.

The only executable installation commands returned are the existing installed
physical-console helper. This module never executes them or opens a terminal.
"""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from dataclasses import asdict
from pathlib import Path

# Explicit sibling imports also work under Python -I in repository/installed use.
BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "agent"))
sys.path.insert(0, str(BASE / "setup"))

from installation_plan import InstallationPlan
from local_install import installation_stages
from package_staging import PackageStaging
from recovery import RecoveryBlocked, load_checkpoint, recovery_status
from release_auth import stage_authenticated_release, verify_release

MAX_REQUEST = 16384
HELPER = ["/usr/bin/python3", "-I", "-B",
          "/usr/lib/cloudstick-installer/setup/privileged_helper.py"]
PLAN_FIELDS = frozenset({
    "release_sha256", "shared_folder", "enable_filen", "enable_tailscale",
    "filen_destination", "operating_mode",
})


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate request field")
        result[key] = value
    return result


def read_request(stream):
    raw = stream.read(MAX_REQUEST + 1)
    if not raw or len(raw) > MAX_REQUEST:
        raise ValueError("Invalid request size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)


def plan_request(request):
    """Pure planning: no host discovery, network, writes or command execution."""
    if (type(request) is not dict or not PLAN_FIELDS <= request.keys()
            or request.keys() - PLAN_FIELDS - {"device_label", "capacity_gib"}):
        raise ValueError("Invalid plan fields")
    # InstallationPlan validates values; explicit types cover disabled fields too.
    for key in PLAN_FIELDS - {"enable_filen", "enable_tailscale"}:
        if type(request[key]) is not str:
            raise ValueError("Invalid plan field type")
    plan = InstallationPlan(**{key: request[key] for key in PLAN_FIELDS})
    label = request.get("device_label", "")
    capacity = request.get("capacity_gib", 16)
    if (type(label) is not str
            or not re.fullmatch(r"[A-Za-z0-9 _.-]{0,64}", label)):
        raise ValueError("Invalid descriptive device label")
    if type(capacity) is not int or capacity != 16:
        raise ValueError("Only 16 GiB is supported")
    settings = {**asdict(plan), "device_label": label, "capacity_gib": capacity}
    canonical = json.dumps({"schema": 1, "installation_plan_digest": plan.digest(),
                            "device_label": label, "capacity_gib": capacity},
                           sort_keys=True, separators=(",", ":"))
    stages = []

    def add(identifier, title, detail, operation=None, args=()):
        stages.append({"id": identifier, "title": title,
                       "argv": HELPER + [operation, *args] if operation else [],
                       "requires_human": True, "detail": detail})

    add("bootstrap", "Prepare fresh Pi and verified package",
        "Use Raspberry Pi Imager or the physical console for OS, WiFi, user and "
        "hostname. Independently trust the release signing public key; verify and "
        "stage the signed package with this CLI. Separately approve and install "
        "that exact verified package on a fresh Pi; no automatic root bootstrap.")
    add("usb_boot", "Configure USB boot", "Existing console boot guard applies; "
        "separate root/physical-console approval and detached USB are required.",
        "configure-usb-boot")
    add("manual_reboot", "Manual reboot if required", "If boot setup changed, "
        "manually reboot with approval and verify readiness before core setup. "
        "No automatic reboot or retry.")
    # Reuse the accepted stage builder, including its folder validation/order.
    def unused(*_args):
        raise RuntimeError("Planning must not execute installation stages")
    original = installation_stages(plan.shared_folder, unused, unused, unused, unused)
    stage_names = ", ".join(name for name, _ in original)
    mode = "connect" if plan.enable_tailscale else "local"
    add("core", "Install and commission core", "Existing checkpointed sequence: "
        + stage_names + ". Tailscale client remains a core prerequisite even with "
        "public access disabled. Stop on failure/existing checkpoint; no replay. "
        "Website and maintenance passwords are collected only by the existing "
        "fresh physical console. Account connection requires separate approval.",
        "install-core", ("--shared-folder", plan.shared_folder, "--tailscale-mode", mode))
    if plan.enable_filen:
        add("configure_filen", "Configure Filen", "Separate installation/account "
            "approval required; destination is not a credential.",
            "configure-filen", ("--shared-folder", plan.filen_destination))
        add("authenticate_filen", "Authenticate Filen", "Authenticate only using "
            "the existing physical-console flow; never enter credentials in JSON.",
            "authenticate-filen")
        add("activate_filen", "Activate Filen", "Separate cloud activation approval "
            "and existing commissioned/detached-source checks apply.", "activate-filen")
    if plan.enable_tailscale:
        add("activate_funnel", "Activate Tailscale Funnel", "Separate public Funnel "
            "approval required after account connection and commissioning.", "activate-funnel")
    if plan.operating_mode != "preserve":
        add("boot_mode", "Select requested boot target", "Separate boot-target "
            "approval required. Desktop is selectable only when already installed; "
            "no desktop packages are installed. Takes effect on manual reboot.",
            "boot-" + plan.operating_mode)
    add("verify", "Verify and return to Manager", "At the physical console verify "
        "all existing required local postconditions and selected optional components. "
        "A completed checkpoint or terminal exit 0 alone is not installation success. "
        "Return to Manager after verification; hardware qualification remains separate.")
    return {
        "status": "PLAN_READY", "plan_digest": hashlib.sha256(canonical.encode()).hexdigest(),
        "release_sha256": plan.release_sha256, "settings": settings, "stages": stages,
        "prerequisites": [
            "Fresh supported Raspberry Pi and independently authenticated package.",
            "Existing installed root-owned trusted helper; direct fresh physical console.",
            "Separate root, detachment, dependency, account and Funnel approvals as applicable.",
            "WiFi/user/hostname configured using Imager or manual NetworkManager.",
        ],
        "warnings": [
            "A plan is not installation authorization. No changes were performed.",
            "Device label is descriptive; hostname has not been applied.",
            "Only the existing fixed 16 GiB USB image is supported.",
            ("Laptop, SSH and graphical pseudo-consoles do not qualify as physical console; "
             "opening a terminal grants no approval."),
            "No permanent production signer is configured; trust is explicit external input.",
        ],
        "installation_performed": False, "physical_console_required": True,
        "remote_privileged_installation": False,
    }


def read_bounded_file(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
            raise ValueError("Invalid release input")
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Oversized release input")
    return raw


def release_request(args):
    raw = read_bounded_file(args.manifest, 8192)
    signature = read_bounded_file(args.signature, 16384)
    key = read_bounded_file(args.trusted_public_key, 257).decode("ascii").rstrip("\n")
    values = (args.package, raw, signature, key, args.expected_version, args.expected_commit)
    # Verification must succeed before even creating a staging directory.
    verified = verify_release(*values)
    artifact = {"path": str(args.package), "sha256": verified["sha256"],
                "size": verified["size"]}
    result = verified
    if args.command == "stage-release":
        staging = PackageStaging(args.staging_dir)
        result = stage_authenticated_release(staging, *values)
        if stat.S_IMODE(Path(result["path"]).lstat().st_mode) != 0o400:
            raise ValueError("Staged artifact is not immutable")
        artifact.update(path=result["path"], mode="0400")
    return {**result, "authenticated_release": {
        "version": verified["version"], "source_commit": verified["source_commit"],
        "sha256": verified["sha256"], "size": verified["size"],
        "publisher_authenticated": True,
    }, "artifact": artifact, "installation_performed": False}


def local_status(directory):
    """No live postcondition probes or permission changes; never auto-resume."""
    result = {"status": "UNKNOWN", "checkpoint": None, "installed": None,
              "installation_performed": False, "physical_console_required": True,
              "remote_privileged_installation": False,
              "detail": "No checkpoint evidence; installation state is unknown."}
    try:
        record = load_checkpoint(directory)
    except FileNotFoundError:
        return result
    except PermissionError:
        result.update(status="NEEDS_PHYSICAL_CONSOLE_VERIFICATION",
                      detail="Protected checkpoint unavailable to caller; verify at physical console.")
        return result
    except (RecoveryBlocked, OSError, ValueError, TypeError, RecursionError):
        result.update(status="REVIEW_REQUIRED",
                      detail="Checkpoint unreadable or unsafe; stop for local review. No replay.")
        return result
    result["checkpoint"] = record
    result["checkpoint_status"] = recovery_status(record)
    if record is None:
        return result
    if record["stage"] == "commission" and record["state"] == "COMPLETED":
        result.update(status="NEEDS_PHYSICAL_CONSOLE_VERIFICATION",
                      detail="Core checkpoint completed; existing live postconditions and optional "
                      "components still require physical-console verification. Not installed proof.")
    else:
        result.update(status="REVIEW_REQUIRED",
                      detail="Incomplete/failed checkpoint; stop for local review. No resume or replay.")
    return result


class JsonParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, add_help=False, allow_abbrev=False, **kwargs)

    def error(self, message):
        raise ValueError("Invalid CLI arguments")


def main(argv=None):
    parser = JsonParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=JsonParser)
    sub.add_parser("plan")
    status = sub.add_parser("status")
    status.add_argument("--checkpoint-dir", required=True)
    for name in ("verify-release", "stage-release"):
        release = sub.add_parser(name)
        for flag in ("package", "manifest", "signature", "trusted-public-key",
                     "expected-version", "expected-commit"):
            release.add_argument("--" + flag, required=True)
        if name == "stage-release":
            release.add_argument("--staging-dir", required=True)
    try:
        args = parser.parse_args(argv)
    except ValueError:
        print(json.dumps({"status": "REJECTED", "error": "Invalid CLI arguments",
                          "installation_performed": False}))
        return 2
    try:
        if args.command == "plan":
            result = plan_request(read_request(sys.stdin.buffer))
        elif args.command == "status":
            result = local_status(args.checkpoint_dir)
        else:
            result = release_request(args)
    except (OSError, ValueError, TypeError, RuntimeError, KeyboardInterrupt):
        # Never reflect untrusted request values, credentials, paths or tool output.
        print(json.dumps({"status": "REJECTED", "error": "Request rejected; no installation performed",
                          "installation_performed": False}))
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

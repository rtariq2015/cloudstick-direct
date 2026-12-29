"""Headless product adapter; planning and verification grant no install authority.

The only executable installation commands returned are the existing installed
physical-console helper. This module never executes them or opens a terminal.
"""

import argparse
import hashlib
import http.client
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

# New root admission happens before importing sibling product modules. Normal
# planning and the existing physical-console entry points retain their behavior.
if (__name__ == "__main__" and sys.argv[1:2] in
        (["sd-apply"], ["sd-inspect"], ["sd-plan"])):
    try:
        _app = Path("/usr/lib/cloudstick-installer")
        if (os.geteuid() != 0 or not sys.flags.isolated or BASE != _app
                or Path(__file__).absolute() != _app / "setup/unified_install.py"):
            raise RuntimeError("Installed isolated administrator helper required")
        for _path in (Path("/"), Path("/usr"), Path("/usr/lib"), _app, _app / "setup"):
            _info = _path.lstat()
            if not stat.S_ISDIR(_info.st_mode) or _info.st_uid != 0 or _info.st_mode & 0o022:
                raise RuntimeError("Unsafe installed helper ancestry")
        _info = (_app / "setup/privileged_helper.py").lstat()
        if (not stat.S_ISREG(_info.st_mode) or _info.st_uid != 0
                or _info.st_nlink != 1 or _info.st_mode & 0o022):
            raise RuntimeError("Unsafe installed verifier")
        # Validate the WHOLE installed tree before loading even the verifier.
        def _walk_error(error):
            raise RuntimeError("Trusted tree traversal failed") from error
        for _directory, _dirs, _files in os.walk(_app, followlinks=False, onerror=_walk_error):
            for _name in _dirs + _files:
                _entry = Path(_directory) / _name
                _meta = _entry.lstat()
                _isdir = _name in _dirs
                if (not (stat.S_ISDIR(_meta.st_mode) if _isdir else stat.S_ISREG(_meta.st_mode))
                        or _meta.st_uid != 0 or _meta.st_mode & 0o022
                        or not _isdir and _meta.st_nlink != 1):
                    raise RuntimeError("Unsafe installed tree")
        from privileged_helper import verify_trusted_tree as _verify_sd_tree
        _verify_sd_tree()
    except (OSError, RuntimeError):
        print(json.dumps({"status": "REJECTED", "error": "Installed administrator SD helper required",
                          "error_code": "REQUEST_REJECTED", "installation_performed": False}))
        raise SystemExit(1) from None

from github_release import GitHubRejected, GitHubReleases
from installation_plan import InstallationPlan
from local_install import installation_stages
from package_staging import PackageStaging
from recovery import RecoveryBlocked, load_checkpoint, recovery_status
from release_auth import stage_authenticated_release, verify_release
from release_checksum import verify_checksum_release

MAX_REQUEST = 16384
SD_MAX_REQUEST = 1048576  # Bounded schema2 staging plan; no embedded payload or archive.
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


def read_request(stream, limit=MAX_REQUEST):
    raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("Invalid request size")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)


def plan_request(request):
    """Pure planning: no host discovery, network, writes or command execution."""
    if (type(request) is not dict or not PLAN_FIELDS <= request.keys()
            or request.keys() - PLAN_FIELDS - {"device_label", "capacity_gib", "verification_method"}):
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
    method = request.get("verification_method", "publisher-signature")
    if method not in ("sha256", "publisher-signature"):
        raise ValueError("Invalid verification method")
    settings = {**asdict(plan), "device_label": label, "capacity_gib": capacity}
    canonical = json.dumps({"schema": 1, "installation_plan_digest": plan.digest(),
                            "device_label": label, "capacity_gib": capacity},
                           sort_keys=True, separators=(",", ":"))
    if "verification_method" in request:
        settings["verification_method"] = method
        canonical = json.dumps({"legacy_plan": json.loads(canonical),
                                "verification_method": method},
                               sort_keys=True, separators=(",", ":"))
    stages = []

    def add(identifier, title, detail, operation=None, args=()):
        stages.append({"id": identifier, "title": title,
                       "argv": HELPER + [operation, *args] if operation else [],
                       "requires_human": True, "detail": detail})

    package_detail = (
        "Select an explicit published GitHub release or local canonical checksum candidate; "
        "verify SHA256 and stage that exact package. SHA256 provides integrity against the "
        "selected metadata, not independent publisher authentication."
        if method == "sha256" else
        "Independently trust the release signing public key; verify and stage the signed package.")
    add("bootstrap", "Prepare fresh Pi and verified package",
        "Use Raspberry Pi Imager or the physical console for OS, WiFi, user and hostname. "
        + package_detail + " Separately approve and install that exact verified package on a "
        "fresh Pi; no automatic root bootstrap.")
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
            "approval required; preserve existing credentials. Backup source remains the whole "
            "/mnt/cloudstick_ro; destination is the validated chosen cloud path, not a "
            "credential or proof of account correctness/cloud-folder creation.",
            "configure-filen", ("--shared-folder", plan.filen_destination))
        add("authenticate_filen", "Authenticate Filen", "Authenticate only using "
            "the existing physical-console flow, CONDITIONAL only when sign-in was deferred "
            "during configure-filen. Skip when already signed in; never overwrite existing "
            "credentials or enter them in JSON.",
            "authenticate-filen")
        add("activate_filen", "Activate Filen", "Separate cloud activation approval "
            "and existing commissioned/detached-source checks apply. Active service is distinct "
            "from verified backup transfer; independently verify a synthetic transfer with "
            "separate approval.", "activate-filen")
        stages[-2]["condition"] = "sign-in-deferred-during-configure-filen"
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
        "verification_method": method,
        "release_sha256": plan.release_sha256, "settings": settings, "stages": stages,
        "prerequisites": [
            ("Fresh supported Raspberry Pi and selected GitHub/checksum candidate verified and staged."
             if method == "sha256" else
             "Fresh supported Raspberry Pi and independently authenticated package."),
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
            ("SHA256 is integrity against selected metadata, not independent publisher proof."
             if method == "sha256" else
             "No permanent production signer is configured; trust is explicit external input."),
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
    for name in ("sd-discover", "sd-inspect", "sd-plan", "sd-apply"):
        sub.add_parser(name)
    status = sub.add_parser("status")
    status.add_argument("--checkpoint-dir", required=True)
    for name in ("verify-release", "stage-release"):
        release = sub.add_parser(name)
        for flag in ("package", "manifest", "signature", "trusted-public-key",
                     "expected-version", "expected-commit"):
            release.add_argument("--" + flag, required=True)
        if name == "stage-release":
            release.add_argument("--staging-dir", required=True)
    for name in ("verify-checksum-release", "stage-checksum-release"):
        release = sub.add_parser(name)
        release.add_argument("--package", required=True)
        release.add_argument("--manifest", required=True)
        if name == "stage-checksum-release":
            release.add_argument("--staging-dir", required=True)
    sub.add_parser("list-github-releases")
    resolve = sub.add_parser("resolve-github-release")
    resolve.add_argument("--release-id", required=True, type=int)
    fetch = sub.add_parser("fetch-stage-github-release")
    fetch.add_argument("--staging-dir", required=True)
    try:
        args = parser.parse_args(argv)
    except ValueError:
        print(json.dumps({"status": "REJECTED", "error": "Invalid CLI arguments", "error_code": "INVALID_ARGUMENTS",
                          "installation_performed": False}))
        return 2
    try:
        if args.command.startswith("sd-"):
            import sd_install
            request = read_request(sys.stdin.buffer, SD_MAX_REQUEST)
            if args.command == "sd-discover":
                if type(request) is not dict or request:
                    raise ValueError("Invalid discovery request")
                result = sd_install.discover()
            else:
                handler = {"sd-inspect": sd_install.inspect,
                           "sd-plan": sd_install.plan_request,
                           "sd-apply": sd_install.apply_request}[args.command]
                result = handler(request)
        elif args.command == "plan":
            result = plan_request(read_request(sys.stdin.buffer))
        elif args.command == "status":
            result = local_status(args.checkpoint_dir)
        elif args.command in ("verify-checksum-release", "stage-checksum-release"):
            raw = read_bounded_file(args.manifest, 8192)
            result = verify_checksum_release(args.package, raw)
            if args.command == "stage-checksum-release":
                result = verify_checksum_release(args.package, raw, PackageStaging(args.staging_dir))
        elif args.command == "list-github-releases":
            result = GitHubReleases().list_releases()
        elif args.command == "resolve-github-release":
            result = {"status": "RELEASE_RESOLVED",
                      "descriptor": GitHubReleases().resolve(args.release_id)}
        elif args.command == "fetch-stage-github-release":
            request = read_request(sys.stdin.buffer)
            if type(request) is not dict or set(request) != {"descriptor"}:
                raise ValueError("Invalid descriptor request")
            result = GitHubReleases().fetch_stage(request["descriptor"], args.staging_dir)
        else:
            result = release_request(args)
    except (OSError, ValueError, TypeError, RuntimeError, KeyboardInterrupt,
            RecursionError, http.client.HTTPException) as error:
        # Never reflect untrusted request values, credentials, paths or tool output.
        print(json.dumps({"status": "REJECTED", "error": "Request rejected; no installation performed",
                          "error_code": error.code if isinstance(error, GitHubRejected) else "REQUEST_REJECTED",
                          "installation_performed": False}))
        return 1
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

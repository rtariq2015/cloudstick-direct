"""Authenticated, unprivileged bridge to the original provisioning planner.

Never installs, starts services, grants privilege, or runs prepare/commission.
A trusted signing key is required; this is not a sandbox for hostile code.
"""
import json
import os
import stat
import subprocess
import tempfile
from pathlib import Path

from installation_plan import PlanStore
from release_auth import verify_manifest, ReleaseRejected
from package_staging import PackageStaging
from package_integrity import verify_package


def command(args):
    return subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True,
        text=True, check=True, timeout=120,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8"},
    ).stdout


def preflight(store, operation_id, received, raw, signature,
              trusted_public_key, expected_version, expected_commit):
    if os.geteuid() == 0:
        raise ReleaseRejected("Unprivileged planning only")

    record = store.get(operation_id)
    if (record["kind"], record["component"], record["state"]) != (
        "INSTALL", "CORE", "QUEUED"
    ):
        raise ReleaseRejected("Queued core installation required")

    plan = PlanStore(store).load(operation_id)
    manifest = verify_manifest(raw, signature, trusted_public_key)

    if (manifest["version"] != expected_version
            or manifest["source_commit"] != expected_commit
            or manifest["sha256"] != plan.release_sha256):
        raise ReleaseRejected("Release or plan identity mismatch")

    # The receiver uses a content-addressed filename, not the release name.
    received = Path(received)
    if received.name != manifest["sha256"] + ".deb":
        raise ReleaseRejected("Unexpected incoming package identity")

    with tempfile.TemporaryDirectory(prefix="cloudstick-preflight-") as td:
        folder = Path(td)
        staged = PackageStaging(folder / "staged")
        result = staged.stage(received, manifest["sha256"], manifest["size"])
        artifact = Path(result["path"])
        verify_package(artifact, manifest["sha256"], manifest["size"])

        for field, expected in (
            ("Package", manifest["product"]),
            ("Version", manifest["version"]),
            ("Architecture", manifest["architecture"]),
        ):
            value = command(["/usr/bin/dpkg-deb", "-f", str(artifact), field])
            if value.strip() != expected:
                raise ReleaseRejected("Debian package metadata mismatch")

        control = folder / "control"
        command(["/usr/bin/dpkg-deb", "-e", str(artifact), str(control)])
        if set(p.name for p in control.iterdir()) - {"control", "md5sums"}:
            raise ReleaseRejected("Unexpected package control entry")

        extracted = folder / "extracted"
        command(["/usr/bin/dpkg-deb", "-x", str(artifact), str(extracted)])
        verify_package(artifact, manifest["sha256"], manifest["size"])

        for p in extracted.rglob("*"):
            info = p.lstat()
            if (not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode))
                    or info.st_mode & 0o022):
                raise ReleaseRejected("Unsafe extracted package entry")

        app = extracted / "usr/lib/cloudstick-installer"

        command(["/usr/bin/python3", "-I", "-B", str(app / "install.py"), "verify"])

        # Execute only the existing fixed, read-only planner.
        output = command([
            "/usr/bin/python3", "-I", "-B",
            str(app / "provision.py"), "plan",
            "--shared-folder", plan.shared_folder,
        ])

        suffix = "\nRead-only plan; no files or services changed.\n"
        if not output.endswith(suffix):
            raise ReleaseRejected("Missing read-only planning confirmation")
        prefix = "PASS: payload inventory, checksums, syntax and engine pins\n"
        if not output.startswith(prefix):
            raise ReleaseRejected("Missing payload verification confirmation")
        try:
            host = json.loads(output[len(prefix):-len(suffix)])
        except ValueError:
            raise ReleaseRejected("Invalid provisioner response") from None

        if (not isinstance(host, dict)
                or host.get("planned_shared_folder") != plan.shared_folder
                or type(host.get("fresh_prepare_eligible")) is not bool
                or host.get("installer_enables_public_exposure") is not False):
            raise ReleaseRejected("Provisioner plan mismatch")

        return {
            "status": "AUTHENTICATED_PREFLIGHT_COMPLETE",
            "plan_digest": plan.digest(),
            "release_sha256": manifest["sha256"],
            "components": list(plan.components()),
            "shared_folder": plan.shared_folder,
            "host": host,
            "optional_components_applied": False,
            "operating_mode_applied": False,
            "installation_authorized": False,
            "installation_performed": False,
        }

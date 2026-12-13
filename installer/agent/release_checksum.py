"""Canonical checksum candidates: integrity, never publisher authentication."""

import hashlib
import stat
from pathlib import Path

from package_integrity import verify_package
from release_auth import validate_manifest, validate_desktop_manifest


def verify_checksum_release(package, raw, staging=None, provenance="local-candidate"):
    return _verify(package, raw, staging, provenance, validate_manifest(raw))


def verify_desktop_checksum(package, raw, staging=None, provenance="local-candidate"):
    return _verify(package, raw, staging, provenance, validate_desktop_manifest(raw))


def _verify(package, raw, staging, provenance, release):
    if Path(package).name != release["filename"]:
        raise ValueError("Release filename mismatch")
    verify_package(package, release["sha256"], release["size"])
    artifact = {"path": str(package), "sha256": release["sha256"], "size": release["size"]}
    status = "CHECKSUM_PACKAGE_VERIFIED"
    if staging is not None:
        result = staging.stage(package, release["sha256"], release["size"])
        staging.verify_staged(release["sha256"], release["size"])
        if stat.S_IMODE(Path(result["path"]).lstat().st_mode) != 0o400:
            raise ValueError("Invalid staged mode")
        artifact.update(path=result["path"], mode="0400")
        status = "CHECKSUM_PACKAGE_STAGED"
    return {"schema": 1, "status": status, "verification_method": "sha256",
            "checksum_verified": True, "publisher_authenticated": False,
            "release": release, "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "artifact": artifact, "provenance": provenance,
            "sha256": release["sha256"], "size": release["size"],
            "installation_authorized": False, "installation_performed": False,
            "package_executed": False}

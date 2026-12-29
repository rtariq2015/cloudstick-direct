"""Read-only postconditions for the original local-console installer.

The live functions are intended only for the existing protected local path.
No remote privilege or repair capability is granted.
"""
import hashlib
import json
import os
import runpy
import stat
import subprocess
from pathlib import Path

from dependencies import inspect_dependencies, package_installed

APP = Path("/usr/lib/cloudstick-installer")
ROOT = Path("/")
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8"}


class PostconditionBlocked(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise PostconditionBlocked(message)


def verify_dependencies():
    report = inspect_dependencies()
    require(not report["debian_packages"], "Debian dependencies incomplete")


def verify_tailscale_client():
    require(package_installed("tailscale"), "Tailscale package incomplete")
    subprocess.run(["/usr/bin/tailscale", "version"], check=True,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=15, env=ENV)


def read_record(root):
    marker = root / "var/lib/cloudstick-provision"
    # Check every ancestor inside the supplied root, including the root.
    for p in (root, root / "var", root / "var/lib", marker):
        info = p.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                and not info.st_mode & 0o022, "Unsafe provisioning directory")
    require(stat.S_IMODE(marker.lstat().st_mode) == 0o700, "Unsafe marker mode")
    fd = os.open(marker / "state.json", os.O_RDONLY | os.O_NOFOLLOW |
                 os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o077
                and info.st_size <= 1048576, "Unsafe provisioning record")
        raw = stream.read(1048577)
    require(len(raw) <= 1048576, "Oversized provisioning record")
    record = json.loads(raw)
    require(isinstance(record, dict), "Invalid provisioning record")
    return record


def verify_record(root, expected_state, folder, expected_hashes, capacity):
    """Validate the saved state, source hashes and image metadata.

    The expected hashes are independently derived from the trusted payload.
    This is not a complete filesystem or USB hardware qualification.
    """
    record = read_record(root)
    require(record.get("state") == expected_state, "Unexpected provisioning state")
    require(record.get("shared_folder") == folder, "Shared folder mismatch")
    require(record.get("installed_hashes") == expected_hashes,
            "Provisioning source inventory mismatch")
    for name, checksum in expected_hashes.items():
        path = root / name
        require(path.resolve() == path and path.is_file(),
                "Installed payload path mismatch")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and not info.st_mode & 0o022, "Unsafe installed payload")
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        require(digest == checksum, "Installed payload checksum mismatch")
    image = (root / "piusb.img").lstat()
    require(stat.S_ISREG(image.st_mode) and image.st_uid == os.geteuid()
            and image.st_nlink == 1 and image.st_size == capacity
            and not image.st_mode & 0o077, "Unexpected USB image")
    return record


def verify_provisioned(state, folder, tailscale_mode, *, capacity=None):
    require(os.geteuid() == 0, "Protected local installer required")
    require(Path(__file__).resolve().parent == APP / "setup",
            "Trusted package location required")
    provision = runpy.run_path(str(APP / "provision.py"))
    record = read_record(ROOT)
    origin = provision["origin_value"](record.get("origin"))
    if tailscale_mode == "local":
        require(origin == provision["DEFAULT_ORIGIN"], "Local origin mismatch")
    elif tailscale_mode == "connect":
        from tailscale_activate import read_status, verified_origin
        require(origin == verified_origin(read_status()), "Tailscale origin mismatch")
    manifest = provision["verify_payload"]()
    expected = {name: hashlib.sha256(
        provision["payload_bytes"](name, origin, folder)).hexdigest()
        for name in manifest}
    verify_record(ROOT, state, folder, expected, provision["CAPACITY"] if capacity is None else capacity)
    if state == "LOCAL_COMMISSIONED":
        require(provision["http_status"](8091) == 401
                and provision["http_status"](8092) == 200, "Website health mismatch")
        from filen_activate import verify_usb_source
        verify_usb_source()
        for unit in provision["ENABLE"]:
            subprocess.run(["/usr/bin/systemctl", "is-enabled", "--quiet", unit],
                           check=True, timeout=15, env=ENV)
    provision["detached"](allow_no_udc=(state == "PREPARED"))

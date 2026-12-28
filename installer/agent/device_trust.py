"""Read independently provisioned trust policy; never grant root privileges.

The production loader accepts only a fixed root-controlled policy and the
device's own SSH host public key. No trust-on-first-use or remote key replacement.
"""
import base64
import hashlib
import json
import os
import re
import stat
from pathlib import Path
from release_auth import validate_public_key, unique_fields, canonical

POLICY = Path("/etc/cs-direct-trust/policy.json")
HOST_KEY = Path("/etc/ssh/ssh_host_ed25519_key.pub")


class TrustBlocked(RuntimeError):
    pass


def protected_read(path, owner, maximum, private=False):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise TrustBlocked("Absolute protected path required")
    # Pin each ancestor using directory descriptors; do not follow symlinks.
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in path.parts[1:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY |
                              os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            info = os.fstat(fd)
            if info.st_uid not in (0, owner) or info.st_mode & 0o022:
                raise TrustBlocked("Unprotected policy ancestor")
        file_fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW |
                          os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=fd)
        with os.fdopen(file_fd, "rb") as f:
            before = os.fstat(f.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_uid != owner
                    or before.st_nlink != 1 or before.st_mode & 0o022
                    or (private and before.st_mode & 0o077)
                    or not 0 < before.st_size <= maximum):
                raise TrustBlocked("Unsafe policy file")
            raw = f.read(maximum + 1)
            after = os.fstat(f.fileno())
            if (len(raw) != before.st_size or len(raw) > maximum
                    or before.st_ctime_ns != after.st_ctime_ns
                    or before.st_mtime_ns != after.st_mtime_ns):
                raise TrustBlocked("Policy changed during read")
            return raw
    finally:
        os.close(fd)


def fingerprint(key):
    key = validate_public_key(key)
    digest = hashlib.sha256(base64.b64decode(key.split()[1])).digest()
    return "SHA256:" + base64.b64encode(digest).decode("ascii").rstrip("=")


def parse_policy(raw, local_host_key):
    if type(raw) is not bytes or not 0 < len(raw) <= 8192:
        raise TrustBlocked("Invalid policy size")
    try:
        data = json.loads(raw, object_pairs_hook=unique_fields)
        if not isinstance(data, dict) or set(data) != {
            "schema", "publisher_key", "owner_key", "device_fingerprint",
            "expected_version", "expected_commit",
        }:
            raise ValueError()
        if type(data["schema"]) is not int or data["schema"] != 1:
            raise ValueError()
        publisher = validate_public_key(data["publisher_key"])
        owner = validate_public_key(data["owner_key"])
        if publisher == owner:
            raise ValueError()
        if data["device_fingerprint"] != fingerprint(local_host_key):
            raise ValueError()
        if not isinstance(data["expected_commit"], str) or not re.fullmatch(
                r"[a-f0-9]{40}", data["expected_commit"]):
            raise ValueError()
        if not isinstance(data["expected_version"], str) or not re.fullmatch(
                r"[0-9][A-Za-z0-9.+~:-]{0,63}", data["expected_version"]):
            raise ValueError()
        if canonical(data) != raw:
            raise ValueError()
        return data
    except (ValueError, TypeError, RuntimeError, UnicodeError, RecursionError):
        raise TrustBlocked("Trust policy rejected") from None


def load_device_policy():
    # Public keys only. The policy is root-controlled and publicly readable
    # so the existing unprivileged preflight worker can verify it.
    raw = protected_read(POLICY, 0, 8192)
    host = protected_read(HOST_KEY, 0, 1024).decode("ascii").split()
    if len(host) < 2:
        raise TrustBlocked("Local host key unavailable")
    return parse_policy(raw, " ".join(host[:2]))


def verify_request_policy(policy, publisher_key, expected_version, expected_commit):
    if (publisher_key != policy["publisher_key"]
            or expected_version != policy["expected_version"]
            or expected_commit != policy["expected_commit"]):
        raise TrustBlocked("Request differs from independently pinned release")

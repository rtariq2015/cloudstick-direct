#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 8a206262e60d2bd48fd7f14b74581b33b9026938
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-137-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 137: Independent device trust policy"
run_step() (
set -euo pipefail
cat > installer/agent/device_trust.py <<'PY'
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
PY
# The systemd reference path must use the independently pinned trust policy,
# rather than accepting a key embedded in a user-submitted request.
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/agent/background_worker.py")
s=p.read_text()
old="    def run(self, operation_id):"
assert s.count(old)==1
s=s.replace(old,"    def run(self, operation_id, *, trust_policy=None):")
marker='                result = preflight(\n'
assert s.count(marker)==1
s=s.replace(marker,'''                if trust_policy is not None:
                    from device_trust import verify_request_policy
                    verify_request_policy(
                        trust_policy, args["publisher_key"],
                        args["expected_version"], args["expected_commit"],
                    )
'''+marker)
p.write_text(s)
p=Path("installer/agent/systemd_worker.py")
s=p.read_text()
s=s.replace("def dispatch(worker, operation_id):","def dispatch(worker, operation_id, *, trust_policy=None):")
s=s.replace("return worker.run(operation_id)","return worker.run(operation_id, trust_policy=trust_policy)")
old="        result = dispatch(worker, sys.argv[1])"
assert s.count(old)==1
s=s.replace(old,'''        from device_trust import load_device_policy
        result = dispatch(worker, sys.argv[1], trust_policy=load_device_policy())''')
p.write_text(s)
PY
cat > installer/agent/test_device_trust.py <<'PY'
"""Real key fixtures; no production trust or system file modifications."""
import base64
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from device_trust import (
    TrustBlocked, fingerprint, parse_policy, protected_read, verify_request_policy,
)
from release_auth import canonical
from background_worker import BackgroundPreflight
from operation_store import OperationStore


def key(byte):
    raw = struct.pack(">I", 11) + b"ssh-ed25519" + struct.pack(">I", 32) + bytes([byte])*32
    return "ssh-ed25519 " + base64.b64encode(raw).decode()


class TrustTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(schema=1, publisher_key=key(1), owner_key=key(2),
                         device_fingerprint=fingerprint(key(3)),
                         expected_version="0.5.0~dev1", expected_commit="a"*40)

    def test_valid_policy(self):
        self.assertEqual(parse_policy(canonical(self.data), key(3)), self.data)

    def test_wrong_device(self):
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data), key(4))

    def test_same_signing_roles(self):
        self.data["owner_key"] = self.data["publisher_key"]
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data), key(3))

    def test_invalid_release_commit(self):
        self.data["expected_commit"] = "main"
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data), key(3))

    def test_noncanonical_policy(self):
        with self.assertRaises(TrustBlocked):
            parse_policy(canonical(self.data)+b" ", key(3))

    def test_wrong_request_release(self):
        for values in ((key(4),"0.5.0~dev1","a"*40),
                       (key(1),"0.4.0","a"*40),
                       (key(1),"0.5.0~dev1","b"*40)):
            with self.assertRaises(TrustBlocked):
                verify_request_policy(self.data,*values)

    def test_protected_reader(self):
        # Home is used because /tmp is intentionally world-writable.
        with tempfile.TemporaryDirectory(dir=Path.home()) as td:
            path=Path(td)/"policy.json"
            path.write_bytes(canonical(self.data))
            path.chmod(0o600)
            self.assertEqual(protected_read(path,os.geteuid(),8192),canonical(self.data))
            path.chmod(0o666)
            with self.assertRaises(TrustBlocked):
                protected_read(path,os.geteuid(),8192)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path.home()) as td:
            p=Path(td)/"key"
            p.write_text("fixture")
            link=p.with_name("link")
            link.symlink_to(p)
            with self.assertRaises(OSError):
                protected_read(link,os.geteuid(),8192)

    def test_worker_rejects_untrusted_request_before_execution(self):
        with tempfile.TemporaryDirectory() as td:
            store=OperationStore(Path(td)/"ops")
            op=store.create("INSTALL","CORE")
            worker=BackgroundPreflight(store)
            worker.submit(op,"unused",b"fixture",b"signature",key(4),
                          "0.5.0~dev1","a"*40)
            with patch("background_worker.preflight") as probe:
                result=worker.run(op,trust_policy=self.data)
                self.assertEqual(result["state"],"PREFLIGHT_FAILED")
                probe.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== INDEPENDENT DEVICE TRUST ====="\npython3 -B installer/agent/test_device_trust.py\n\n'+marker))
PY
python3 -B installer/agent/test_device_trust.py
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/DEVICE-TRUST.json").write_text(json.dumps({
    "step":137,"baseline_commit":"8a206262e60d2bd48fd7f14b74581b33b9026938",
    "new_tests":9,"root_controlled_policy_loader":True,
    "systemd_worker_uses_independent_release_policy":True,
    "local_ssh_host_identity_binding":True,
    "production_policy_provisioned":False,"privileged_execution_enabled":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 137 - Independent device trust policy

- Fixed root-controlled public trust policy and local SSH host key paths.
- Protected descriptor-based reads; separate owner/publisher keys.
- Pin exact approved release version and commit, plus target host fingerprint.
- Systemd preflight reference rejects requests differing from local policy.
- Nine tests, full regressions and actual package preflight rerun.
- No trust files provisioned on any host, no permanent keys generated.
- No systemd activation or privileged execution. The development detached
  worker remains separate and accepts test trust. Owner approval integration
  into a root-controlled execution boundary remains pending.
- Original installer guards and working Raspberry Pi unchanged.
EOF
git add installer/agent/device_trust.py installer/agent/test_device_trust.py installer/agent/background_worker.py installer/agent/systemd_worker.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/DEVICE-TRUST.json
git diff --cached --check
git commit -m "Pin independent device release trust for protected preflight worker"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 137 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 137 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 137 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"

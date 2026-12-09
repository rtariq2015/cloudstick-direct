#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = 69494c4313b5023b0bf07d2b28e99266a14a03d5
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-145-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 145: Authenticated release retention and rollback selection"
run_step() (
set -euo pipefail
cat > installer/agent/release_history.py <<'PY'
"""Authenticated installer artifact history, not a live system backup.

Preserve exact signed Debian releases in private content-addressed custody.
Activation records refer only to locally tested development artifacts.
No package installation, credential backup, USB access or live rollback.
"""
import os
import subprocess
from pathlib import Path
from coordinator import Coordinator
from operation_store import OperationStore, OperationBlocked
from package_staging import PackageStaging
from release_auth import verify_manifest, validate_public_key


class ReleaseHistory:
    def __init__(self, directory, publisher_key):
        if os.geteuid() == 0:
            raise OperationBlocked("Development history is unprivileged only")
        self.publisher = validate_public_key(publisher_key)
        self.store = OperationStore(directory)
        self.staging = PackageStaging(self.store.directory / "packages")
        with self.store.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS release_history (
                sha TEXT PRIMARY KEY, raw BLOB NOT NULL, signature BLOB NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS release_selection (
                slot INTEGER PRIMARY KEY CHECK(slot=1),
                current_sha TEXT NOT NULL REFERENCES release_history(sha),
                previous_sha TEXT REFERENCES release_history(sha)
            )""")

    def retain(self, source, raw, signature):
        data = verify_manifest(raw, signature, self.publisher)
        sha = data["sha256"]
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                row = db.execute("SELECT raw,signature FROM release_history WHERE sha=?",
                                 (sha,)).fetchone()
                if row is not None and (row["raw"] != raw or row["signature"] != signature):
                    raise OperationBlocked("Existing artifact identity differs")
                self.staging.stage(source, sha, data["size"])
                self._verify_artifact(data)
                if row is None:
                    db.execute("INSERT INTO release_history VALUES (?,?,?)",
                               (sha,raw,signature))
        return sha

    def _verify_artifact(self, data):
        sha,size=data["sha256"],data["size"]
        self.staging.verify_staged(sha,size)
        path=self.staging.package_path(sha,size)
        for field,value in (("Package",data["product"]),
                            ("Version",data["version"]),
                            ("Architecture",data["architecture"])):
            result=subprocess.run(
                ["/usr/bin/dpkg-deb","-f",str(path),field],
                stdin=subprocess.DEVNULL,capture_output=True,text=True,
                timeout=20,check=True,
            )
            if result.stdout.strip()!=value:
                raise OperationBlocked("Retained package metadata differs")
        self.staging.verify_staged(sha,size)
        return path

    def _verified(self, db, sha):
        row=db.execute("SELECT raw,signature FROM release_history WHERE sha=?",
                       (sha,)).fetchone()
        if row is None:
            raise OperationBlocked("Release not retained")
        data=verify_manifest(row["raw"],row["signature"],self.publisher)
        if data["sha256"]!=sha:
            raise OperationBlocked("Retained release identity mismatch")
        return data,self._verify_artifact(data)

    def status(self):
        with self.store.transaction() as db:
            row=db.execute("SELECT current_sha,previous_sha FROM release_selection WHERE slot=1").fetchone()
            return dict(current_sha=None if row is None else row["current_sha"],
                        previous_sha=None if row is None else row["previous_sha"],
                        installation_performed=False,live_rollback_performed=False)

    def select(self, sha, *, expected_current, approved, verify_callback):
        """Select an artifact only after fixture verification; no installation."""
        if approved is not True or not callable(verify_callback):
            raise OperationBlocked("Explicit development selection required")
        with Coordinator(self.store, []).execution_lock():
            with self.store.transaction() as db:
                row=db.execute("SELECT current_sha,previous_sha FROM release_selection WHERE slot=1").fetchone()
                current=None if row is None else row["current_sha"]
                if current!=expected_current or sha==current:
                    raise OperationBlocked("Selection changed or already current")
                data,path=self._verified(db,sha)
                if current is not None:
                    self._verified(db,current)
                if verify_callback(path) is not True:
                    raise OperationBlocked("Candidate verification failed")
                self._verified(db,sha)
                if current is not None:
                    self._verified(db,current)
                db.execute("""INSERT INTO release_selection VALUES (1,?,?)
                    ON CONFLICT(slot) DO UPDATE SET
                    current_sha=excluded.current_sha,
                    previous_sha=excluded.previous_sha""",(sha,current))
        return self.status()

    def rollback(self, *, expected_current, approved, verify_callback):
        record=self.status()
        if record["current_sha"]!=expected_current or record["previous_sha"] is None:
            raise OperationBlocked("No matching previous release")
        return self.select(record["previous_sha"],expected_current=expected_current,
                           approved=approved,verify_callback=verify_callback)
PY
cat > installer/agent/test_release_history.py <<'PY'
"""Real disposable Debian packages and signatures; never install packages."""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from release_history import ReleaseHistory
from operation_store import OperationBlocked
from release_auth import canonical


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root=Path(cls.temp.name)
        cls.key=root/"publisher"
        subprocess.run(["/usr/bin/ssh-keygen","-q","-t","ed25519","-N","","-f",str(cls.key)],check=True)
        cls.public=" ".join(cls.key.with_suffix(".pub").read_text().split()[:2])
        cls.artifacts=[]
        for version in ("0.5.0","0.5.1"):
            tree=root/version
            (tree/"DEBIAN").mkdir(parents=True)
            (tree/"DEBIAN/control").write_text(
                "Package: cloudstick-installer\nVersion: "+version+
                "\nArchitecture: all\nMaintainer: Test <test@example.invalid>\nDescription: Disposable test fixture\n")
            filename="cloudstick-installer_"+version+"_all.deb"
            path=root/filename
            subprocess.run(["/usr/bin/dpkg-deb","--build",str(tree),str(path)],
                           check=True,stdout=subprocess.DEVNULL)
            raw=canonical(dict(schema=1,product="cloudstick-installer",
                architecture="all",version=version,filename=filename,
                source_commit="a"*40,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                size=path.stat().st_size))
            sig=subprocess.run(["/usr/bin/ssh-keygen","-Y","sign","-f",str(cls.key),
                "-n","cloudstick-release"],input=raw,capture_output=True,check=True).stdout
            cls.artifacts.append((path,raw,sig))

    def setUp(self):
        self.local=tempfile.TemporaryDirectory()
        self.addCleanup(self.local.cleanup)
        self.directory=Path(self.local.name)/"history"
        self.h=ReleaseHistory(self.directory,self.public)
        self.old,self.new=[self.h.retain(*a) for a in self.artifacts]
        self.check=Mock(return_value=True)

    def select(self,sha,current=None,approved=True):
        return self.h.select(sha,expected_current=current,approved=approved,
                             verify_callback=self.check)

    def test_signed_artifacts_retained(self):
        self.assertNotEqual(self.old,self.new)
        self.assertIsNone(self.h.status()["current_sha"])

    def test_select_and_restore(self):
        self.select(self.old)
        self.select(self.new,self.old)
        result=self.h.rollback(expected_current=self.new,approved=True,verify_callback=self.check)
        self.assertEqual(result["current_sha"],self.old)
        self.assertEqual(result["previous_sha"],self.new)
        self.assertFalse(result["live_rollback_performed"])

    def test_history_survives_reopen(self):
        self.select(self.old)
        self.select(self.new,self.old)
        self.h=ReleaseHistory(self.directory,self.public)
        self.assertEqual(self.h.status()["previous_sha"],self.old)

    def test_failed_candidate_preserves_selection(self):
        self.select(self.old)
        self.check.return_value=False
        with self.assertRaises(OperationBlocked):
            self.select(self.new,self.old)
        self.assertEqual(self.h.status()["current_sha"],self.old)

    def test_stale_selection_rejected(self):
        self.select(self.old)
        with self.assertRaises(OperationBlocked):
            self.select(self.new)

    def test_approval_required(self):
        with self.assertRaises(OperationBlocked):
            self.select(self.old,approved=False)
        self.check.assert_not_called()

    def test_no_previous_release(self):
        self.select(self.old)
        with self.assertRaises(OperationBlocked):
            self.h.rollback(expected_current=self.old,approved=True,verify_callback=self.check)

    def test_corrupt_previous_blocks_update(self):
        self.select(self.old)
        path=self.h.staging.directory/(self.old+".deb")
        path.chmod(0o600)
        path.write_bytes(b"corrupt")
        with self.assertRaises(RuntimeError):
            self.select(self.new,self.old)
        self.assertEqual(self.h.status()["current_sha"],self.old)

    def test_invalid_signature_rejected(self):
        path,raw,sig=self.artifacts[0]
        with self.assertRaises(RuntimeError):
            self.h.retain(path,raw,b"invalid")

    def test_unknown_release_rejected(self):
        with self.assertRaises(OperationBlocked):
            self.select("f"*64)


if __name__=="__main__":
    unittest.main(verbosity=2)
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== AUTHENTICATED RELEASE HISTORY ====="\npython3 -B installer/agent/test_release_history.py\n\n'+marker))
PY
python3 -B installer/agent/test_release_history.py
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
Path("docs/RELEASE-ROLLBACK-HISTORY.json").write_text(json.dumps({
    "step":145,"baseline_commit":"69494c4313b5023b0bf07d2b28e99266a14a03d5",
    "new_tests":10,"authenticated_release_retention":True,
    "actual_disposable_debian_packages_tested":True,
    "atomic_previous_release_selection":True,
    "live_component_update_enabled":False,"live_rollback_enabled":False,
    "usb_or_system_backup_performed":False,
    "installation_performed":False,"production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 145 - Authenticated release retention and rollback selection

- Preserve signed installer packages in verified private content-addressed custody.
- Verify both current and candidate artifact before atomic selection.
- Preserve the previous verified selection and reject stale or failed changes.
- Ten tests with real disposable Debian packages and OpenSSH signatures.
- Development artifact selection only. Not a live component update, system
  backup, SD image backup, or live rollback. Privileged deployment and
  per-component recovery remain pending.
- No scanner files, credentials, services or working Pi touched.
EOF
git add installer/agent/release_history.py installer/agent/test_release_history.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/RELEASE-ROLLBACK-HISTORY.json
git diff --cached --check
git commit -m "Retain authenticated releases and verify reversible artifact selection"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 145 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 145 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 145 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"

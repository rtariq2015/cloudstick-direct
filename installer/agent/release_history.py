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

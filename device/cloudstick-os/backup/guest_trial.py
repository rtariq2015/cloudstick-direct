"""Run only inside the offline disposable QA guest, with a synthetic USB volume."""

import contextlib
import os
import time
from pathlib import Path

from protection import Backup
from source import SOURCE, validate
from test_protection import Fixture


def trial():
    state = Path("/var/lib/cloudstick-backup-lab")
    if os.getuid() != 1000 or not (state / "synthetic-only").is_file():
        raise PermissionError
    remote = Fixture()
    with contextlib.closing(Backup(state, remote.binding, reserve=128 * 1024**2, quiet=60)) as q:
        if not (state / "restart").exists():
            first = q.scan(SOURCE, validate)
            print("FIRST", first, flush=True)
            if first["waiting"] != 3 or first["skipped"] != 1:
                raise RuntimeError
            time.sleep(60)
            final = q.scan(SOURCE, validate)
            print("SECOND", final, flush=True)
            if final["queued"] != 3:
                raise RuntimeError
            remote.fail = "offline"
            if q.send_one(remote) != "retry" or q.counts()["pending_versions"] != 3:
                raise RuntimeError
            (state / "restart").touch()
            print("OFFLINE_QUEUE_OK", flush=True)
        else:
            if q.counts()["pending_versions"] != 3:
                raise RuntimeError
            for _ in range(3):
                if q.send_one(remote) != "verified":
                    raise RuntimeError
            if q.counts() != {"pending_versions": 0, "verified_versions": 3}:
                raise RuntimeError
            for name, content in remote.store.items():
                relative = name.split("/", 3)[3]
                if (SOURCE / relative).read_bytes() != content:
                    raise RuntimeError
            if len(remote.store) != 3:
                raise RuntimeError
            print("REBOOT_READBACK_OK", sum(map(len, remote.store.values())), flush=True)


if __name__ == "__main__":
    trial()

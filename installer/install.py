#!/usr/bin/env python3
"""Verify and stage the original CloudStick baseline without activating services."""
import argparse
import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
PAYLOAD = BASE / 'payload'

# Separate from the repository README: the staged package has no sibling docs
# directory. Pin public guidance to the recovered repository revision instead of
# copying a transitive documentation tree (or following filesystem links).
STAGED_README = """# Staged CloudStick Direct baseline candidate

Do not install this provisional candidate on the working device. This directory
is a private source staging package, not an installed Pi application or upgrade.
Staging does not activate services or change USB, networking or system files.

From this directory, safely verify the local [payload](manifest.json) with:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 install.py verify
```

The [verifier](install.py), manifest and payload are included. Fresh provisioning
and its tests remain in the repository; they are not included or runnable here.
Do not run prepare/commission on a laptop or deployed installation. Fresh hardware
installation, backup/restoration and concurrent FAT access remain unqualified.

Read the pinned public [installation guidance](https://github.com/rtariq2015/cloudstick-direct/blob/1d1eab92440736730c8897eeb10bbde81159e579/docs/INSTALLATION.md)
and [testing guidance](https://github.com/rtariq2015/cloudstick-direct/blob/1d1eab92440736730c8897eeb10bbde81159e579/docs/TESTING.md)
before considering further work. Those pages require internet access; their
repository-root commands apply to a full checkout, not this package. Follow their
public repository links for additional context. Deployment requires separate
explicit approval; a local verification pass is not hardware acceptance.
"""


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def verify():
    manifest = json.loads((BASE / 'manifest.json').read_text())
    actual = set()
    for p in PAYLOAD.rglob('*'):
        st = p.lstat()
        require(not stat.S_ISLNK(st.st_mode), 'Symlink in payload')
        if stat.S_ISDIR(st.st_mode):
            continue
        require(stat.S_ISREG(st.st_mode), 'Unexpected payload type')
        actual.add(p.relative_to(PAYLOAD).as_posix())
    require(actual == set(manifest), 'Payload inventory mismatch')
    for name, record in manifest.items():
        p = PAYLOAD / name
        require(digest(p) == record['sha256'], 'Checksum mismatch: ' + name)
        require(record['mode'] in (0o644, 0o755), 'Unexpected mode')
        if p.suffix == '.py' or name == 'usr/local/sbin/cloudstick-maintenance':
            compile(p.read_bytes(), name, 'exec')
    storage = PAYLOAD / 'opt/cloudstick-storage'
    for pinfile in ('backup-release-v1/backup_executor_pins.json', 'restore-release-v1/pins.json'):
        pins = json.loads((storage / pinfile).read_text())
        for name, expected in pins.items():
            path = storage / name
            if pinfile.startswith('backup-') and name == 'file_backup.py':
                path = storage / 'backup-release-v1/file_backup.py'
            require(digest(path) == expected, 'Engine pin mismatch: ' + name)
    print('PASS: payload inventory, checksums, syntax and engine pins')
    return manifest


def compare(manifest):
    result = {'matching': [], 'missing': [], 'different': []}
    for name, record in manifest.items():
        p = Path('/') / name
        try:
            s = p.lstat()
            same = stat.S_ISREG(s.st_mode) and digest(p) == record['sha256']
            result['matching' if same else 'different'].append(name)
        except FileNotFoundError:
            result['missing'].append(name)
        except OSError:
            result['different'].append(name)
    print(json.dumps(result, indent=2))
    print('Read-only comparison; no installed files changed.')


def stage(manifest, destination):
    # Stage only into a new directory below the current user's home. Never write
    # into system paths or activate any source code from the captured payload.
    require(os.geteuid() != 0, 'Run staging without sudo')
    home = Path.home().resolve()
    dest = Path(destination).absolute()
    require(dest.parent == home and dest.name.startswith('CloudStick-Baseline-'), 'Choose a new CloudStick-Baseline-* directory directly in your home')
    require(not os.path.lexists(dest), 'Destination already exists')
    tmp = Path(tempfile.mkdtemp(prefix='.cloudstick-stage-', dir=home))
    try:
        for name, record in manifest.items():
            p = tmp / 'payload' / name
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open('xb') as f:
                with (PAYLOAD / name).open('rb') as src:
                    shutil.copyfileobj(src, f)
            os.chmod(p, record['mode'])
            require(digest(p) == record['sha256'], 'Staged checksum mismatch')
        for name in ('manifest.json', 'install.py'):
            shutil.copyfile(BASE / name, tmp / name)
        (tmp / 'README.md').write_text(STAGED_README, encoding='utf-8')
        # mkdir is exclusive: refuse if another process created the destination.
        dest.mkdir(mode=0o700)
        try:
            for child in tmp.iterdir():
                child.rename(dest / child.name)
        except BaseException:
            print('Incomplete staging directory retained; do not deploy:', dest)
            raise
        print('PASS: private baseline staged at', dest)
    finally:
        shutil.rmtree(tmp)
    print('System files, USB, services and networking unchanged.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['verify', 'compare', 'stage'])
    p.add_argument('--destination')
    a = p.parse_args()
    m = verify()
    if a.command == 'compare':
        compare(m)
    elif a.command == 'stage':
        require(a.destination, 'Destination required')
        stage(m, a.destination)

if __name__ == '__main__':
    main()

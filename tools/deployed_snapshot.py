"""Reconstruct ONLY pinned public Git blobs. Never read private source exports.

Manifest is a reviewed local input, not a sanitizer or proof of deployment.
Output must be a new private directory outside the development checkout.
"""
import hashlib
import json
import re
import subprocess
from pathlib import Path, PurePosixPath


def reconstruct(repo, destination, manifest):
    repo = Path(repo).resolve()
    destination = Path(destination).absolute()
    if destination.is_relative_to(repo) or destination.exists():
        raise ValueError('destination must be new and outside checkout')
    revision = manifest['public_commit']
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('exact commit required')
    files = manifest['files']
    if len(files) > 49:
        raise ValueError('file cap')
    prepared = []
    seen = set()
    total = 0
    for row in files:
        name = row['path']
        path = PurePosixPath(name)
        if (path.is_absolute() or '..' in path.parts or str(path) != name
                or not name.startswith('installer/payload/') or name in seen):
            raise ValueError('unsafe path')
        seen.add(name)
        if row['evidence_class'] not in ('dated-public-equal', 'historical-public-equal'):
            raise ValueError('unverified source excluded')
        mode = subprocess.check_output(
            ['/usr/bin/git', '-C', str(repo), 'ls-tree', revision, '--', name], timeout=5)
        if not mode.startswith(b'100644 blob ') and not mode.startswith(b'100755 blob '):
            raise ValueError('regular public blob required')
        size = int(subprocess.check_output(
            ['/usr/bin/git', '-C', str(repo), 'cat-file', '-s', revision + ':' + name], timeout=5))
        total += size
        if size > 2097152 or total > 4194304:
            raise ValueError('byte cap')
        data = subprocess.check_output(
            ['/usr/bin/git', '-C', str(repo), 'show', revision + ':' + name], timeout=5)
        if hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('public hash mismatch')
        prepared.append((name, data))
    # Parent must be private and trusted; caller owns exclusive local creation.
    if destination.parent.resolve() != destination.parent:
        raise ValueError('symlink parent')
    destination.mkdir(mode=0o700)
    for name, data in prepared:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with target.open('xb') as stream:
            stream.write(data)
        target.chmod(0o600)
    (destination / 'SOURCE-MAP.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return len(prepared)

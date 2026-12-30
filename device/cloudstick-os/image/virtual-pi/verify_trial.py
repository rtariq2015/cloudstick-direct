"""Offline preflight for the two-history ARM fixture. Never import staged guest code."""
import ast
import hashlib
import inspect
import json
import os
import stat
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def sparse(path):
    # This small function also runs in the isolated guest. Include offsets so
    # moving a data range cannot look like an unchanged test drive.
    out = []
    with path.open('rb') as f:
        # Read-ahead can make uninitialized, preallocated extents appear
        # to be data. Keep a sequential read from pulling in the next hole.
        os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_RANDOM)
        pos = 0
        while pos < path.stat().st_size:
            try:
                pos = f.seek(pos, os.SEEK_DATA)
            except OSError as e:
                if e.errno == 6:  # ENXIO, no data left before the end of the image
                    break
                raise
            end = f.seek(pos, os.SEEK_HOLE)
            assert pos < end <= path.stat().st_size and (not out or pos >= out[-1][1])
            f.seek(pos)
            h = hashlib.sha256()
            while f.tell() < end:
                chunk = f.read(min(end - f.tell(), 1024 * 1024))
                assert chunk
                h.update(chunk)
            out.append([pos, end, h.hexdigest()])
            pos = end
    assert out
    return out


def check_reader(source):
    """Match reviewed logic without evaluating the submitted Python on the laptop."""
    funcs = [node for node in ast.parse(source).body
             if isinstance(node, ast.FunctionDef) and node.name == 'sparse']
    if len(funcs) != 1 or ast.dump(funcs[0]) != ast.dump(ast.parse(inspect.getsource(sparse)).body[0]):
        raise ValueError('The guest drive reader differs from the tested one')
    with TemporaryDirectory() as tmp:
        image = Path(tmp) / 'sample.raw'
        with image.open('wb') as stream:
            stream.write(b'a' * 4096)
            stream.seek(4 * 1024**2)
            stream.write(b'b' * 4096)
            stream.truncate(8 * 1024**2)
        before = sparse(image)
        with image.open('r+b') as stream:
            stream.seek(4 * 1024**2)
            stream.write(b'c')
        if before == sparse(image):
            raise ValueError('Test drive change went undetected')


def checked_hash(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 96 * 1024**2:
        raise ValueError('Expected a bounded regular test file')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_payloads(folder, packages, inventory):
    updaters = [v for name, v in inventory.items() if name.startswith('cloudstick-updater_')]
    staged = list(folder.glob('updater*.deb'))
    if len(updaters) != 1 or len(staged) != 1 or checked_hash(staged[0]) != updaters[0]:
        raise ValueError('Stage the single updater from the current build inventory')
    offers = folder / 'offers'
    if offers.is_symlink() or {p.name for p in offers.iterdir()} != set(packages):
        raise ValueError('Stage exactly the four update and recovery packages')
    for name, (_, expected) in packages.items():
        if checked_hash(offers / name) != expected or (
                name.startswith('new-') and expected not in inventory.values()):
            raise ValueError(f'Wrong update or recovery package {name}')


# Synthetic display-only successor. These are isolated test identities, never
# added to a production reader or accepted as publisher approval.
LAB_NEXT = {
    'new-helper.deb': ('0.7.1~rc42.16~dev20', '22f674f2f7034baa23560fed628fe35481d219ddf20dd654f475632948f4b235'),
    'new-desktop.deb': ('0.7.0~rc42.16~dev20', '784094db5e713222328b231affe7c68075c7277e1d2b8b2e5e3dbadd7fb13eee'),
}


def check_plan(folder, packages, inventory):
    """Check the reusable offline rehearsal against independent fixture identities."""
    data = folder / 'data'
    plan_path = data / 'plan.json'
    if (data.is_symlink() or not stat.S_ISREG(plan_path.lstat().st_mode)
            or not 0 < plan_path.stat().st_size <= 16384):
        raise ValueError('Unexpected trial plan')
    steps = json.loads(plan_path.read_bytes())['steps']
    expected = [packages, {**{'old-' + k[4:]: v for k, v in packages.items() if k.startswith('new-')}, **LAB_NEXT}]
    required = {'plan.json'}
    for step, pins in zip(steps, expected, strict=True):
        files = step['files']
        if set(files) != set(pins):
            raise ValueError('Wrong trial package roles')
        for name, (version, digest) in pins.items():
            path = data / (digest + '.deb')
            required.add(path.name)
            if (checked_hash(path) != digest
                    or files[name] != {'version': version, 'sha256': digest, 'size': path.stat().st_size}):
                raise ValueError('Wrong trial asset or recovery file')
    if (set(p.name for p in data.iterdir()) != required
            or any(v[1] not in inventory.values() for k, v in packages.items() if k.startswith('new-'))):
        raise ValueError('Unexpected rehearsal assets')
    updater, = folder.glob('updater*.deb')
    expected_digest, = (v for k, v in inventory.items() if k.startswith('cloudstick-updater_'))
    if checked_hash(updater) != expected_digest:
        raise ValueError('Wrong updater package')


def check(folder):
    # Resolve the existing trusted build inventory and release definitions only.
    root = Path(__file__).resolve().parents[4]
    automation = root / 'device/cloudstick-os/automation'
    sys.path[:0] = [str(root / 'tools'), str(automation)]
    import build_candidate
    import private_bundle

    if (folder / 'path-id').read_text().strip() not in ('fresh', 'migrated'):
        raise ValueError('Unknown update fixture')
    readers = ['private_bundle.py', 'release.py', 'update_plan.py']
    if (folder / 'data').exists():
        check_plan(folder, private_bundle.PACKAGES, build_candidate.hashes())
        if checked_hash(folder / 'plan_release.py') != checked_hash(automation / 'plan_release.py'):
            raise ValueError('Wrong plan builder')
    else:
        check_payloads(folder, private_bundle.PACKAGES, build_candidate.hashes())
    for name in readers:
        if checked_hash(folder / 'link' / name) != checked_hash(automation / name):
            raise ValueError('Link does not match the current release reader')
    protocol = checked_hash(automation.parent / 'laptop/install_protocol.py')
    if any(checked_hash(directory / 'install_protocol.py') != protocol
           for directory in (folder, folder / 'link')):
        raise ValueError('The guest and Link must use the current install protocol')
    script = folder / 'transitions.py'
    if not stat.S_ISREG(script.lstat().st_mode) or script.stat().st_size > 128 * 1024:
        raise ValueError('Unexpected trial script')
    check_reader(script.read_bytes())


if __name__ == '__main__':
    if not sys.flags.isolated or sys.flags.optimize:
        raise SystemExit('Use isolated Python with assertions enabled')
    check(Path(sys.argv[1]))
    print('TRIAL_PACKAGES_AND_READER_OK')

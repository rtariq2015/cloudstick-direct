"""Build the qualification-only, fresh-device core. No installation or scripts."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'installer/setup'))
import sd_install as sd

BASE = ROOT / 'tests/fixtures/cloudstick-installer_0.6.0+candidate3_all.deb'
PREFIX = 'usr/lib/cloudstick-installer/'
VERSION = '0.6.0+candidate3.fresh14'


def inventory(tree):
    return {path.relative_to(tree).as_posix(): {
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'mode': path.stat().st_mode & 0o7777}
        for path in (tree / 'usr').rglob('*') if path.is_file()}


def build(destination):
    package = destination / f'cloudstick-installer_{VERSION}_all.deb'
    raw = BASE.read_bytes()
    sd.require(sd.sha(raw) == sd.PACKAGE_SHA and len(raw) == sd.PACKAGE_SIZE)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        tree = Path(tmp) / 'tree'
        base = Path(tmp) / 'verified.deb'
        base.write_bytes(raw)
        subprocess.run(['/usr/bin/dpkg-deb', '-R', base, tree], check=True, timeout=30)
        sd.require(inventory(tree) == sd.CANDIDATE3_FILES)
        control = tree / 'DEBIAN/control'
        sd.require(list(control.parent.iterdir()) == [control])
        old = 'Version: 0.6.0+candidate3\n'
        text = control.read_text()
        sd.require(text.count(old) == 1)
        control.write_text(text.replace(old, f'Version: {VERSION}\n'))
        for name in sd.FRESH_HASHES:
            source = ROOT / 'installer'
            if name in sd.RADIO_HASHES:
                source /= 'guardian-r3'
            data = (source / name).read_bytes()
            sd.require(sd.sha(data) == sd.FRESH_HASHES[name])
            target = tree / PREFIX / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.parent.chmod(0o755)
            target.write_bytes(data)
            target.chmod(sd.fresh_inventory()[PREFIX + name]['mode'])
        sd.require(inventory(tree) == sd.fresh_inventory())
        subprocess.run(['/usr/bin/python3', '-I', '-B', tree / PREFIX / 'install.py', 'verify'],
                       check=True, timeout=30)
        output = Path(tmp) / 'core.deb'
        subprocess.run(['/usr/bin/dpkg-deb', '--root-owner-group', '--threads-max=1', '-Zxz',
                        '--build', tree, output], check=True, timeout=60,
                       env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'SOURCE_DATE_EPOCH': '1700000000'})
        result = output.read_bytes()
        sd.require(sd.sha(result) == sd.FRESH_RELEASE['sha256']
                   and len(result) == sd.FRESH_RELEASE['size'] and package.name == sd.FRESH_RELEASE['filename'],
                   'Build differs from reviewed core. No package saved.')
        print(len(result), sd.sha(result))
        os.link(output, package)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve(strict=True))

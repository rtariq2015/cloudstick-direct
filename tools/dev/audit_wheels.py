"""Inspect downloaded binary wheels without importing them; pin verified PyPI hashes."""
import email
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    records = []
    for wheel in sorted((ROOT / '.devtools/wheels').glob('*.whl')):
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            metadata = email.message_from_bytes(archive.read(next(n for n in names if n.endswith('.dist-info/METADATA'))))
            name, version = metadata['Name'], metadata['Version']
            with urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{version}/json', timeout=30) as response:
                release = json.load(response)
            digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
            if not any(f['filename'] == wheel.name and f['digests']['sha256'] == digest for f in release['urls']):
                raise RuntimeError(f'PyPI release hash mismatch: {wheel.name}')
            pth = [n for n in names if n.endswith('.pth')]
            if pth:
                raise RuntimeError(f'Unexpected startup path hooks: {pth}')
            records.append(dict(name=name, version=version, wheel=wheel.name, sha256=digest,
                                license=metadata['License-Expression'] or metadata['License'],
                                dependencies=metadata.get_all('Requires-Dist', []),
                                licenses=[n for n in names if 'license' in n.lower() or 'copying' in n.lower()],
                                entrypoints={n: archive.read(n).decode() for n in names if n.endswith('entry_points.txt')},
                                pth=pth))
    (ROOT / 'tools/dev/wheels.json').write_text(json.dumps(records, indent=2) + '\n')
    (ROOT / 'tools/dev/requirements.lock').write_text(''.join(f"{r['name']}=={r['version']} --hash=sha256:{r['sha256']}\n" for r in records))


if __name__ == '__main__':
    main()

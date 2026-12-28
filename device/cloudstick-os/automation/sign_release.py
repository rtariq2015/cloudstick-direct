"""Offline publisher tool. Use a dedicated external release key. Does not publish."""
import os
import subprocess
import sys
import time
from pathlib import Path

import release


def sign(directory, key, revision, lifetime=30, *, private=False):
    channel = release.PRIVATE_CHANNEL if private else release.CHANNEL
    updater = release.PRIVATE_UPDATER if private else release.UPDATER
    files = {}
    for name in release.NAMES:
        package = directory / name
        if private:
            import private_bundle as bundle
            raw = bundle.read_file(package, release.LIMIT)
            release.need(release.digest(raw) == bundle.PACKAGES[name][1])
        else:
            raw = package.read_bytes()
        version = subprocess.check_output(['/usr/bin/dpkg-deb', '-f', package, 'Version'],
                                          text=True, timeout=20).strip()
        files[name] = {'size': len(raw), 'sha256': release.digest(raw), 'version': version}
    now = int(time.time())
    body = release.schema({'channel': channel, 'requires_updater': updater,
                           'revision': revision, 'issued': now,
                           'expires': now + lifetime * 86400, 'files': files}, now, private=private)
    sig = subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-n', channel, '-f', key],
                         input=release.canonical(body), check=True, capture_output=True)
    if private:
        envelope = release.canonical({'body': body, 'signature': sig.stdout.decode('ascii')})
        assets = {n: bundle.read_file(directory / n, release.LIMIT) for n in release.NAMES}
        data = bundle.pack(envelope, assets)
        pub = ' '.join(Path(str(key) + '.pub').read_text('ascii').split()[:2])
        bundle.verify(data, pub)
        bundle.publish_copy(directory / 'CloudStick.csupdate', data)
        return
    with (directory / release.ENVELOPE).open('xb') as stream:
        stream.write(release.canonical({'body': body, 'signature': sig.stdout.decode('ascii')}))


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) not in (4, 5) or (len(sys.argv) == 5 and sys.argv[4] != '--private'):
        raise SystemExit('Usage: sign_release.py DIRECTORY DEDICATED_KEY REVISION [--private]')
    sign(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), private=len(sys.argv) == 5)

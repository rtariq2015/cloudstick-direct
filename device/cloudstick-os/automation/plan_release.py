"""Prepare or seal one tested path. Signers review the same canonical plan offline."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import companions
import private_bundle as bundle
import release
import site_update
import update_plan
from release import need


def describe(package):
    """Derive the exact companion files from the desktop, outside the device."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(['/usr/bin/dpkg-deb', '-x', package, root / 'app'], check=True, timeout=60)
        kit = root / 'app' / companions.PAYLOAD.relative_to('/')
        identity = companions.inventory(kit, os.getuid())
        core, = kit.glob('cloudstick-installer_0.6.*_all.deb')
        subprocess.run(['/usr/bin/dpkg-deb', '-x', core, root / 'core'], check=True, timeout=60)
        payload = root / 'core/usr/lib/cloudstick-installer/payload'
        return dict(kit=identity, watch=release.digest(bundle.read_file(kit / companions.WATCH)),
                    core=core.name, core_sha256=release.digest(bundle.read_file(core)),
                    site=[release.digest(bundle.read_file(payload / n)) for n in site_update.FILES])


def prepare(inputs, directory, revision, private=False, lifetime=30):
    need(1 <= len(inputs) <= update_plan.MAX_STEPS)
    directory.mkdir(mode=0o700)
    steps = []
    for index, folder in enumerate(inputs):
        files = {}
        for name in release.NAMES:
            source = folder / name
            data = bundle.read_file(source, release.LIMIT)
            dest = directory / (release.digest(data) + '.deb')
            if not dest.exists():
                bundle.publish_copy(dest, data)
            need(bundle.read_file(dest, release.LIMIT) == data)
            version = subprocess.check_output(['/usr/bin/dpkg-deb', '-f', dest, 'Version'],
                                              text=True, timeout=20).strip()
            files[name] = dict(size=len(data), sha256=release.digest(data), version=version)
        steps.append(dict(revision=revision+index, files=files,
                          before=describe(directory / update_plan.asset_name(files['old-desktop.deb'])),
                          after=describe(directory / update_plan.asset_name(files['new-desktop.deb']))))
    now = int(time.time())
    body = update_plan.schema(dict(channel=update_plan.PRIVATE if private else update_plan.PUBLIC,
                                   capability=update_plan.CAPABILITY, issued=now, expires=now+lifetime*86400,
                                   revision=steps[-1]['revision'], steps=steps), now, private)
    raw = release.canonical(body)
    need(len(raw) <= update_plan.MAX_HEADER-2048)
    bundle.publish_copy(directory / 'plan.json', raw)
    return body


def seal(directory, publisher, reviewer):
    """Assemble only after two detached, independently verified signatures."""
    raw = bundle.read_file(directory / 'plan.json', update_plan.MAX_HEADER)
    body = json.loads(raw)
    need(release.canonical(body) == raw)
    private = body['channel'] == update_plan.PRIVATE
    envelope = release.canonical(dict(body=body, signature=bundle.read_file(directory / 'publisher.sig', 1024).decode(),
                                      approval=bundle.read_file(directory / 'approval.sig', 1024).decode()))
    release.verify(envelope, publisher, private=private, approval=reviewer)
    data = []
    for name, item in update_plan.assets(body).items():
        asset = bundle.read_file(directory / name, release.LIMIT)
        release.validate_asset(item, asset)
        data.append(asset)
    if private:
        blob = b''.join([bundle.MAGIC, len(envelope).to_bytes(4, 'big'), envelope, *data])
        bundle.verify(blob, publisher, approval=reviewer)
        bundle.publish_copy(directory / 'CloudStick.csupdate', blob)
    else:
        bundle.publish_copy(directory / release.ENVELOPE, envelope)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    create = commands.add_parser('prepare')
    create.add_argument('directory', type=Path)
    create.add_argument('revision', type=int)
    create.add_argument('inputs', type=Path, nargs='+')
    create.add_argument('--private', action='store_true')
    finish = commands.add_parser('seal')
    finish.add_argument('directory', type=Path)
    finish.add_argument('public_keys', type=Path, nargs=2)
    options = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Use an unprivileged offline build account.')
    if options.action == 'prepare':
        prepare(options.inputs, options.directory, options.revision, options.private)
    else:
        seal(options.directory, *(' '.join(bundle.read_file(p, 512).decode().split()[:2])
                                  for p in options.public_keys))

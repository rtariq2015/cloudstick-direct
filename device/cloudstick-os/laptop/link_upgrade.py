"""User-initiated Link updates. Never read Pi credentials or use the Pi client."""
import fcntl
import http.client
import io
import json
import os
import re
import select
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or sys.argv[1:] != ['--check']:
        raise SystemExit(2)
    sys.path.insert(0, str(HERE))

import cloudstick_link as link
import delivery
import github_fetch as transport
import github_release as gh

import release
from release import need

APP = 'cloudstick-link'
MARKER = HERE / 'link-version'
VERSION = MARKER.read_text().strip() if MARKER.is_file() else 'development'
TAG = r'cloudstick-(?:r[1-9][0-9]{0,15}|(?:link|setup)-[0-9][0-9A-Za-z.~+-]{0,62})'
ASSET = r'CloudStick-Link-([a-zA-Z0-9][a-zA-Z0-9.~+-]{0,62})_all\.deb'
DEBIAN = r'[0-9][a-zA-Z0-9.+~-]{0,62}'
ENV = {'LC_ALL': 'C', 'PATH': '/usr/sbin:/usr/bin:/sbin:/bin'}
ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError,
          subprocess.SubprocessError, http.client.HTTPException)


@dataclass(frozen=True)
class Offer:
    tag: str
    version: str
    sha256: str
    size: int


class Unavailable(Exception):
    """A checked failure with a user-facing explanation."""


def display(version):
    return version.rsplit('~', 1)[-1] if '~dev' in version else version


def output(*args, timeout=10):
    return subprocess.run(args, check=True, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=timeout, env=ENV).stdout.decode('utf-8').strip()


def installed():
    result = output('/usr/bin/dpkg-query', '-W', '-f=${Status}\t${Version}\t${Architecture}', APP)
    status, version, arch = result.split('\t')
    need(status == 'install ok installed' and arch == 'all' and re.fullmatch(DEBIAN, version))
    return version


def newer(candidate, current):
    need(re.fullmatch(DEBIAN, candidate) and re.fullmatch(DEBIAN, current))
    result = subprocess.run(['/usr/bin/dpkg', '--compare-versions', candidate, 'gt', current],
                            timeout=5, env=ENV, capture_output=True, check=False)
    need(result.returncode in (0, 1))
    return result.returncode == 0


def package(data):
    # Only inspect bytes after authentication. Never run scripts from the archive.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'link.deb'
        path.write_bytes(data)
        fields = output('/usr/bin/dpkg-deb', '--show', '--showformat=${Package}\t${Version}\t${Architecture}', path)
        name, version, arch = fields.split('\t')
        need(name == APP and arch == 'all' and re.fullmatch(DEBIAN, version))
        return version


def candidate():
    """Use the most recently published stable Link release, independently of Pi latest."""
    releases = gh.parse(transport.api('releases?per_page=50', gh.METADATA_LIMIT), gh.METADATA_LIMIT)
    need(type(releases) is list and len(releases) <= 50)
    eligible = []
    for item in releases:
        if item['draft'] is not False or item['prerelease'] is not False or not re.fullmatch(TAG, item['tag_name']):
            continue
        assets = gh.unique([(a['name'], a) for a in item['assets']])
        names = [name for name in assets if name.startswith('CloudStick-Link-') and name.endswith('.deb')]
        if names:
            need(len(names) == 1 and re.fullmatch(ASSET, names[0]))
            need(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', item['published_at']))
            eligible.append((item, assets, names[0]))
    need(eligible)
    item, assets, name = max(eligible, key=lambda row: row[0]['published_at'])
    tag, identity = item['tag_name'], item['id']
    gh.update_plan.number(identity)
    need(item['immutable'] is True and item['url'] == f'https://api.github.com/repos/{gh.REPOSITORY}/releases/{identity}')
    asset = assets[name]
    digest, size = asset['digest'], asset['size']
    need(re.fullmatch(r'sha256:[0-9a-f]{64}', digest) and type(size) is int and 0 < size <= release.LIMIT)
    gh.check_asset(assets, tag, name, size, digest[7:])
    ref = gh.parse(transport.api('git/ref/tags/' + tag, 8192), 8192)
    need(ref['ref'] == 'refs/tags/' + tag and ref['object']['type'] == 'commit')
    proof = gh.parse(transport.proof(digest), gh.PROOF_LIMIT)
    files = gh.subjects(gh.authenticate(proof), tag, identity, ref['object']['sha'])
    need(files[name] == digest[7:])
    data = transport.get(asset['browser_download_url'], size, release.HOSTS)
    need(len(data) == size and release.digest(data) == files[name])
    version = package(data)
    need(re.fullmatch(ASSET, name)[1] in (version, display(version)))
    return Offer(tag, version, files[name], size), data


def probe():
    # A separate process bounds network, DNS, proof parsing and package inspection.
    try:
        proc = subprocess.run(['/usr/bin/python3', '-IB', str(Path(__file__).resolve()), '--check'],
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=75, env=ENV, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Unavailable('The check could not finish. Check your connection and try again.') from error
    if proc.returncode == 1:
        raise Unavailable('Could not reach GitHub. Check your connection and try again later.')
    if proc.returncode:
        raise Unavailable('Could not verify a public Link package. Nothing was installed. Try again later.')
    header, data = proc.stdout.split(b'\n', 1)
    offer = Offer(**gh.parse(header, 1024))
    need(re.fullmatch(TAG, offer.tag) and re.fullmatch(DEBIAN, offer.version))
    need(0 < offer.size == len(data) <= release.LIMIT and release.digest(data) == offer.sha256)
    return offer, data


def check():
    offer, _ = probe()
    return offer, newer(offer.version, VERSION)


STATUS = Path('/var/lib/dpkg/status')
BASE = 'usr/share/cloudstick-link/'
FIXED = {'usr/bin/cloudstick-link-mcp', 'usr/share/applications/cloudstick-link.desktop',
         'usr/share/icons/hicolor/scalable/apps/cloudstick-link.svg', 'usr/share/doc/cloudstick-link/copyright'}
DIRECTORIES = {'.', BASE[:-1], BASE + 'art', *(str(p) for f in FIXED for p in Path(f).parents)}
REQUIRED = FIXED | {BASE + f for f in ('start.py', 'link-version', 'link_upgrade.py', 'link_update_ui.py',
                                       'github-release-ca.pem', 'link_askpass.py', 'cloudstick_link.py')}
EXECUTABLE = {'usr/bin/cloudstick-link-mcp', BASE + 'link_askpass.py'}


def archive(path, kind, limit):
    """Bound decompression and inspect metadata without extracting to laptop paths."""
    with subprocess.Popen(['/usr/bin/dpkg-deb', kind, path], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ENV) as child:
        try:
            deadline = time.monotonic() + 15
            buf = bytearray()
            while True:
                need(select.select([child.stdout], [], [], max(0., deadline - time.monotonic()))[0])
                chunk = os.read(child.stdout.fileno(), 65536)
                if not chunk:
                    break
                buf.extend(chunk)
                need(len(buf) <= limit)
            need(child.wait(timeout=5) == 0)
        finally:
            if child.poll() is None:
                child.kill()
    return bytes(buf)


def members(raw, control):
    files = {}
    seen = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as stream:
        for member in stream:
            name = member.name.removeprefix('./')
            need(name not in seen and len(seen) < 512 and member.name in ('.', './' + name))
            seen.add(name)
            need(member.uid == member.gid == 0 and not member.pax_headers and not member.linkname)
            if member.isdir():
                need(name in ({'.'} if control else DIRECTORIES) and member.mode == 0o755)
                continue
            need(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE))
            need(member.mode == (0o755 if name in EXECUTABLE else 0o644))
            if control:
                need(name in {'control', 'md5sums'})
            else:
                need(name in FIXED or re.fullmatch(BASE + r'(?:[a-z][a-z0-9_]*\.py|art/[\w-]+\.png|'
                                                   r'link-version|github-release-ca\.pem)', name))
            files[name] = stream.extractfile(member).read()
    return files


def inventory(path, version):
    records = members(archive(path, '--ctrl-tarfile', 256 * 1024), True)
    fields = [line.partition(':')[0].lower() for line in records['control'].decode().splitlines()
              if not line.startswith((' ', '\t'))]
    need(len(fields) == len(set(fields)) and set(fields) <= {
        'package', 'version', 'architecture', 'maintainer', 'depends', 'recommends', 'description',
        'section', 'priority', 'installed-size', 'homepage'})
    files = members(archive(path, '--fsys-tarfile', 16 * 1024 * 1024), False)
    need(REQUIRED <= files.keys() and files[BASE + 'link-version'] == (version + '\n').encode())
    return {name: release.digest(data) for name, data in files.items()}


def matches(files, root=Path('/')):
    for name, digest in files.items():
        path = root / name
        meta = path.lstat()
        mode = 0o755 if name in EXECUTABLE else 0o644
        if not (stat.S_ISREG(meta.st_mode) and meta.st_uid == meta.st_gid == 0 and meta.st_nlink == 1
                and stat.S_IMODE(meta.st_mode) == mode and meta.st_size <= 16 * 1024 * 1024
                and release.digest(path.read_bytes()) == digest):
            return False
    return bool(files)


def database():
    # Do not authorize a plan made against an interrupted package operation.
    need(not any(p.name.isdecimal() for p in STATUS.with_name('updates').iterdir()))
    return release.digest(STATUS.read_bytes())


def preflight(data, offer):
    """Require the laptop's package manager to plan only this one upgrade."""
    need(len(data) == offer.size and release.digest(data) == offer.sha256 and package(data) == offer.version)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'link.deb'
        path.write_bytes(data)
        files = inventory(path, offer.version)
        before = database()
        plan = output('/usr/bin/apt-get', '--simulate', '--no-download', '--no-remove',
                      '--no-install-recommends', 'install', path, timeout=35)
        steps = [line.split() for line in plan.splitlines() if line.startswith(('Inst ', 'Conf ', 'Remv ', 'Purg '))]
        if ([row[:2] for row in steps] != [['Inst', APP], ['Conf', APP]]
                or not all('(' + offer.version in row for row in steps)):
            raise Unavailable('Link needs other software first. Use the laptop software installer instead.')
        need(database() == before)
        return files, before


def transaction_guard(snapshot):
    # dpkg runs this after authorization, before unpack. Only a validated local
    # SHA256 enters the constant command. No shell expansion of package metadata.
    need(re.fullmatch('[a-f0-9]{64}', snapshot))
    return ("set -- /var/lib/dpkg/updates/[0-9]*; test ! -e \"$1\" && "
            f"printf '{snapshot}  /var/lib/dpkg/status\\n' | /usr/bin/sha256sum --check --status -")


def recovery_message(before, result):
    try:
        current = installed()
        if current == VERSION and MARKER.read_text().strip() == VERSION:
            if result == 126:
                return 'Installation cancelled. Your version of Link is unchanged.'
            if result == 127:
                return 'Laptop approval was unavailable. Open Link in your desktop session and try again.'
            if before != database():
                return 'Other laptop software changed. Finish any software updates, then check Link again.'
            return 'The installer stopped. Your laptop still reports the previous version of Link.'
    except ERRORS:
        pass
    return ('Link may be partly installed. Close Link and finish or repair the installation in your laptop’s '
            'software installer using the same verified package. Keep your saved pairing.')


def sealed_install(data, snapshot):
    """Only pass the verified bytes to the system installer. Never ask Link for a password."""
    fd = os.memfd_create('CloudStick-Link.deb', os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        need(os.write(fd, data) == len(data))
        seals = fcntl.F_SEAL_SEAL | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_GROW | fcntl.F_SEAL_WRITE
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, seals)
        need(fcntl.fcntl(fd, fcntl.F_GET_SEALS) == seals)
        os.lseek(fd, 0, os.SEEK_SET)
        # Hold fd until dpkg finishes. Never interrupt a package transaction on a timer.
        command = ['/usr/bin/pkexec', '--disable-internal-agent', '/usr/bin/dpkg', '--refuse-downgrade',
                   '--skip-same-version', '--pre-invoke=' + transaction_guard(snapshot),
                   '--install', f'/proc/{os.getpid()}/fd/{fd}']
        return subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, check=False, cwd='/').returncode
    finally:
        os.close(fd)


def install(target, approved):
    if HERE != Path('/usr/share/cloudstick-link') or VERSION != installed():
        raise Unavailable('Reopen your installed copy of Link from Applications to update it.')
    need(newer(approved.version, VERSION))
    offer, data = probe()
    if offer != approved:
        raise Unavailable('The download changed. Check for updates again before installing.')
    with link.profile_lock(target):
        if delivery.install_hold(target):
            raise Unavailable('Finish checking the earlier Pi update first.')
        try:
            files, snapshot = preflight(data, offer)
        except (*ERRORS, tarfile.TarError) as error:
            raise Unavailable('The installer or laptop package checks failed. Nothing was installed.') from error
        need(VERSION == installed() and newer(offer.version, VERSION))
        result = sealed_install(data, snapshot)
        try:
            if not result and installed() == offer.version and matches(files):
                return offer.version
        except ERRORS:
            pass
        raise Unavailable(recovery_message(snapshot, result))


if __name__ == '__main__':
    try:
        found, raw = candidate()
        sys.stdout.buffer.write(json.dumps(vars(found)).encode('ascii') + b'\n' + raw)
    except (OSError, http.client.HTTPException):
        raise SystemExit(1) from None
    except ERRORS:
        raise SystemExit(2) from None

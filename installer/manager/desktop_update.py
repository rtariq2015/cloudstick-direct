"""Unprivileged update validation and native Debian installer handoff.

No sudo, service action, Pi update, arbitrary command or privileged daemon.
User settings stay outside the inert /usr package; recovery retains both debs.
"""
import hashlib
import io
import json
import os
import stat
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFERENCE_FILES = ('devices.sqlite3', 'appearance.json', 'updates.json', 'qt-runtime.json', 'sd-write-state.json',
                    'files.ini', 'backup-check.ini', 'setup-progress.ini')
for name in ('agent', 'setup'):
    if str(ROOT / name) not in sys.path:
        sys.path.insert(0, str(ROOT / name))

from sd_install import (ARCHIVE_CAP, deb_members, unpack_inert, helper_product,
                        helper_artifact, Product, package_records, _inspect_contents)
from release_auth import canonical, validate_manifest, validate_desktop_manifest

DESKTOP_DEPS = ('python3 (>= 3.12), python3 (<< 3.13), python3-tk, openssh-client, ca-certificates, '
                'libgl1, libegl1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, '
                'libxcb-shape0, libxcb-xinerama0, libxcb-render-util0, libxcb-randr0, libxcb-sync1, '
                'libxcb-xfixes0, libfontconfig1, libdbus-1-3, libx11-xcb1, udisks2')
from sd_target import Tree


def sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def installed_version():
    result = subprocess.run(['/usr/bin/dpkg-query', '-W', '-f=${Status}\\t${Version}', 'cloudstick-installer'],
                            capture_output=True, text=True, check=False, timeout=15)
    if result.returncode != 0 or not result.stdout.startswith('install ok installed\t'):
        return ''
    value = result.stdout.removeprefix('install ok installed\t').strip()
    import re
    return value if re.fullmatch(r'[0-9][A-Za-z0-9.+:~\-]{0,63}', value) else ''


def public_version(component):
    """Recognize component versions used by the public product manifest."""
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:~rc[1-9][0-9]*)?", component):
        return component.replace("~rc", "-preview.")
    return ""


def newer(candidate, installed):
    if not installed:
        return False
    result = subprocess.run(['/usr/bin/dpkg', '--compare-versions', candidate, 'gt', installed],
                            stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=10)
    if result.returncode not in (0, 1):
        raise RuntimeError('Version comparison unavailable')
    return result.returncode == 0


def installed_control():
    fields = subprocess.run(
        ['/usr/bin/dpkg-query', '-W', '-f=${Architecture}\t${Depends}', 'cloudstick-installer'],
        capture_output=True, text=True, check=True, timeout=15).stdout
    if fields == 'amd64\t' + DESKTOP_DEPS:
        return 'amd64'
    if fields == 'all\tpython3, openssh-client':
        return 'all'
    raise RuntimeError('Unexpected installed package architecture or dependencies')


def laptop_component(product):
    return 'desktop' if 'desktop' in product else 'manager'


def verify_download(path, release):
    """Inspect every package member and reject hooks, changed payloads or extras."""
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size != release['size'] or info.st_size > ARCHIVE_CAP):
            raise RuntimeError('Unsafe private update package')
        raw = stream.read(ARCHIVE_CAP + 1)
    if hashlib.sha256(raw).hexdigest() != release['sha256']:
        raise RuntimeError('Update checksum differs')
    members, _, data = deb_members(raw)
    expanded = unpack_inert(members[data], data)
    admitted = []
    with tarfile.open(fileobj=io.BytesIO(expanded), mode='r:') as archive:
        for index, member in enumerate(archive):
            if index >= 4096:
                raise RuntimeError('Too many package entries')
            if member.name.removeprefix('./') == 'usr/lib/cloudstick-installer/setup/sd-admission.json':
                if not member.isfile() or member.size > 1048576:
                    raise RuntimeError('Invalid package admission')
                with archive.extractfile(member) as stream:
                    admitted.append(stream.read(1048577))
    if len(admitted) != 1:
        raise RuntimeError('Unique package admission required')
    if release['architecture'] == 'amd64':
        validate_desktop_manifest(canonical(release))
        # The inner inventory is shared with the all helper. Only the outer
        # desktop control has amd64 dependencies. Never pass this deb to Pi code.
        inner = dict(release, architecture='all',
                     filename='cloudstick-installer_' + release['version'] + '_all.deb')
        product = helper_product(admitted[0], inner)
        _inspect_contents(raw, product, release, True, DESKTOP_DEPS)
    else:
        validate_manifest(canonical(release))
        product = helper_product(admitted[0], release)
        helper_artifact(str(path.absolute()), release, product)
    product.package_architecture = release['architecture']
    return product


def verify_installed(expected):
    if installed_control() != expected.package_architecture:
        raise RuntimeError('Installed package architecture differs')
    installed = Product(Tree('/usr/lib/cloudstick-installer', lambda: None, owner=0))
    try:
        if installed.admission_bytes != expected.admission_bytes:
            raise RuntimeError('Installed update inventory differs')
        version = installed_version()
        if version != expected.release_identity['version']:
            raise RuntimeError('Installed package version differs')
        root = Tree('/', lambda: None, owner=0)
        try:
            files = {'usr/lib/cloudstick-installer/' + n for n in installed.files}
            files.add('usr/lib/cloudstick-installer/setup/sd-admission.json')
            package_records(root, files | set(installed.external_files))
            for name, record in installed.external_files.items():
                raw, info = root.read(name)
                if (stat.S_IMODE(info.st_mode) != record['mode']
                        or hashlib.sha256(raw).hexdigest() != record['sha256']):
                    raise RuntimeError('Installed launcher differs')
        finally:
            root.close()
    finally:
        installed.close()
    return version


def stage_fresh_kit(folder, directory):
    """An explicitly selected local folder cannot confer package trust.

    Only the fixed core and a helper matching the installed root-owned
    inventory may advance to review. No network, elevation or card access.
    """
    from package_staging import PackageStaging
    from release_checksum import verify_checksum_release
    from sd_install import FRESH_RELEASE, verify_artifact
    folder = Path(folder)
    if not folder.is_absolute() or not stat.S_ISDIR(folder.lstat().st_mode):
        raise ValueError('Choose a local setup folder')
    fd = os.open(folder / 'manager.manifest.json', os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 8192:
            raise ValueError('Invalid helper manifest')
        raw = stream.read(8193)
    release = validate_manifest(raw)
    if release['size'] > ARCHIVE_CAP:
        raise ValueError('Oversized helper')
    installed = Product(Tree('/usr/lib/cloudstick-installer', lambda: None, owner=0))
    try:
        installed.package_architecture = 'amd64'
        verify_installed(installed)
        helper = folder / release['filename']
        # Check the fixed control and member set against installed bytes before
        # the selected archive can become the source of a privileged Pi plan.
        helper_artifact(str(helper), release, installed)
    finally:
        installed.close()
    core = folder / FRESH_RELEASE['filename']
    verify_artifact(str(core), FRESH_RELEASE)
    staging = PackageStaging(directory)
    manager = verify_checksum_release(helper, raw, staging)
    pi = verify_checksum_release(core, canonical(FRESH_RELEASE), staging)
    return {'manager': manager, 'pi_core': pi, 'product': {'manager': release}}


def compatible_components(bundle):
    expected = verify_download(bundle['manager']['artifact']['path'], bundle['product']['manager'])
    if 'desktop' in bundle['product']:
        desktop = verify_download(bundle['desktop']['artifact']['path'], bundle['product']['desktop'])
        if desktop.admission_bytes != expected.admission_bytes:
            raise RuntimeError('Desktop and Pi helper inventories differ')
        if installed_control() == 'amd64':
            expected = desktop
    verify_installed(expected)
    return True


def pending_update(directory, version_reader=installed_version):
    """Read-only recovery classification; never retries installation."""
    from product_release import validate_product
    fd = os.open(directory / 'desktop-update-claim.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > 131072):
            raise RuntimeError('Unsafe update recovery record')
        record = json.load(stream)
    if (type(record) is not dict or set(record) != {'schema','previous','selected','preserved','backup','phase','automatic_retry'}
            or record['schema'] != 1 or record['phase'] != 'native-installer-handoff' or record['automatic_retry'] is not False):
        raise RuntimeError('Invalid update recovery record')
    selected, previous, preserved = record['selected'], record['previous'], record['preserved']
    validate_product(json.dumps(selected['product']).encode())
    key = laptop_component(selected['product'])
    prior = previous['release']
    validator = validate_desktop_manifest if prior['architecture'] == 'amd64' else validate_manifest
    validator(canonical(prior))
    if (type(preserved) is not dict or set(preserved) - set(PREFERENCE_FILES)
            or any(not isinstance(v,str) or len(v)!=64 or any(c not in '0123456789abcdef' for c in v) for v in preserved.values())):
        raise RuntimeError('Invalid preserved preference identity')
    backup = record['backup']
    prefix = 'update-recovery-' + selected['product'][key]['sha256'] + '-'
    if not isinstance(backup, str) or not re.fullmatch(re.escape(prefix) + r'[A-Za-z0-9_-]{6,32}', backup):
        raise RuntimeError('Invalid update backup identity')
    info = (directory / backup).lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RuntimeError('Unsafe update backup directory')
    verify_preferences(directory, preserved)
    current = version_reader()
    if current == selected['product'][key]['version']:
        expected = verify_download(selected[key]['artifact']['path'], selected['product'][key])
        verify_installed(expected)
        return 'new-verified', expected, preserved
    if current == previous['release']['version']:
        expected = verify_download(previous['artifact']['path'], previous['release'])
        verify_installed(expected)
        return 'previous-intact', expected, preserved
    raise RuntimeError('Incomplete or unexpected package state; preserve recovery files for review')


def open_native_installer(path):
    """A visible OS installer owns administrator authentication and installation."""
    if ROOT != Path('/usr/lib/cloudstick-installer') or os.geteuid() == 0:
        raise RuntimeError('Use the installed Manager as your regular user')
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).absolute()))):
        raise RuntimeError('System package installer unavailable')


def backup_preferences(directory, identity):
    destination = Path(tempfile.mkdtemp(prefix='update-recovery-' + identity + '-', dir=directory))
    result = {}
    for name in PREFERENCE_FILES:
        path = directory / name
        if not os.path.lexists(path):
            continue
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                    or info.st_nlink != 1 or info.st_size > 16 * 1024 * 1024):
                raise RuntimeError('Unsafe existing preference file')
            data = stream.read(16 * 1024 * 1024 + 1)
        result[name] = hashlib.sha256(data).hexdigest()
        output = destination / name
        if name == 'devices.sqlite3':
            fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as source:
                with sqlite3.connect(output) as target:
                    source.backup(target)
            with output.open('rb') as stream:
                os.fsync(stream.fileno())
        else:
            fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
    sync_directory(destination)
    sync_directory(directory)
    return result, destination.name


def verify_preferences(directory, expected):
    for name, checksum in expected.items():
        fd = os.open(directory / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 16 * 1024 * 1024:
                raise RuntimeError('Preferences changed during update')
            if hashlib.sha256(stream.read(16 * 1024 * 1024 + 1)).hexdigest() != checksum:
                raise RuntimeError('Preferences changed during update; preserve recovery backup')


def restart_manager():
    if ROOT != Path('/usr/lib/cloudstick-installer') or os.geteuid() == 0:
        raise RuntimeError('Installed Manager required')
    process = subprocess.Popen([sys.executable, '-I', '-B', str(ROOT / 'manager_launcher.py')],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True)
    return process.pid

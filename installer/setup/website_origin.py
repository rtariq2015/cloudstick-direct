"""One-use, consented HTTPS-origin configuration for exact commissioned files.

No credential file is opened. Retained backups and an exclusive claim stop replay
following interruption. The website is the only service restarted.
"""
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

DIRECTORY = Path('/var/lib/cs-direct-installer-state/website-origin-change')
RECORD = Path('/var/lib/cloudstick-provision/state.json')
FILES = ('home/pi/cloudstick-direct-v2/server.py', 'opt/cloudstick-guardian/guardian.py')
ENVIRONMENT = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'HOME': '/root', 'LANG': 'C.UTF-8'}


class OriginChangeBlocked(RuntimeError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, content, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def check_prior_change():
    """Never treat an interrupted two-file/configuration change as retryable."""
    if not os.path.lexists(DIRECTORY):
        return
    info = DIRECTORY.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise OriginChangeBlocked('Unsafe website address recovery directory')
    marker = DIRECTORY / 'VERIFIED'
    try:
        fd = os.open(marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError as error:
        raise OriginChangeBlocked('Website address change was interrupted; preserve backups for review') from error
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077
                or info.st_nlink != 1 or stream.read(32) != b'LOCAL_AUTH_VERIFIED\n'):
            raise OriginChangeBlocked('Website address recovery marker needs review')


def open_source(name, expected):
    """Pin the root-owned destination directory even below the Pi-owned home."""
    target = Path('/') / name
    from filen_activate import check_root_directory
    # /home/pi is intentionally user-owned. No file operation uses that path
    # again after opening the root-owned child directory descriptor.
    for parent in reversed(target.parent.parents):
        if parent == Path('/home/pi'):
            value = parent.lstat()
            if not stat.S_ISDIR(value.st_mode) or value.st_uid != 1000 or value.st_mode & 0o022:
                raise OriginChangeBlocked('Unsafe Pi home')
        else:
            check_root_directory(parent)
    check_root_directory(target.parent)
    parent_fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        pinned = os.fstat(parent_fd)
        if not stat.S_ISDIR(pinned.st_mode) or pinned.st_uid != 0 or pinned.st_mode & 0o022:
            raise OriginChangeBlocked('Untrusted opened website directory')
        fd = os.open(target.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent_fd)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022
                    or info.st_nlink != 1 or info.st_size > 2 * 1024 * 1024):
                raise OriginChangeBlocked('Unexpected installed website file')
            data = stream.read(2 * 1024 * 1024 + 1)
        if digest(data) != expected:
            raise OriginChangeBlocked('Installed website differs from its commissioned checksum')
        actual = os.stat(target.parent, follow_symlinks=False)
        pinned = os.fstat(parent_fd)
        if (actual.st_dev, actual.st_ino) != (pinned.st_dev, pinned.st_ino):
            raise OriginChangeBlocked('Website directory changed')
        return parent_fd, target, info, data
    except BaseException:
        os.close(parent_fd)
        raise


def website_labels(template):
    """Label only the admitted website during its existing first public setup."""
    if digest(template) != '3f019348f60be3c313a4322866dba88c1cdca3d9b0603ccede7e43958dd2a823':
        return template
    for old, new in (
        (b'Backup & Recovery', b'Device recovery copies'),
        (b'Compressed backups', b'Compressed recovery copies'),
        (b'Backup inventory unavailable.', b'Recovery inventory unavailable.'),
        (b'Backup creation requires physical console access.',
         b'These are historical device archives. Use CloudStick Direct Manager for Filen cloud backup.'),
        (b'Restoration remains disabled.', b'Creating or restoring recovery copies is unavailable here.'),
    ):
        if template.count(old) != 1:
            raise OriginChangeBlocked('Unexpected recovery panel')
        template = template.replace(old, new)
    return template


def replace_source(parent_fd, target, metadata, data):
    """Atomically replace only the pinned file, through its checked directory."""
    temporary = '.cloudstick-origin-new'
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 stat.S_IMODE(metadata.st_mode), dir_fd=parent_fd)
    with os.fdopen(fd, 'wb') as stream:
        os.fchown(stream.fileno(), metadata.st_uid, metadata.st_gid)
        os.fchmod(stream.fileno(), stat.S_IMODE(metadata.st_mode))
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    current = os.stat(target.name, dir_fd=parent_fd, follow_symlinks=False)
    if (current.st_dev, current.st_ino, current.st_ctime_ns) != (metadata.st_dev, metadata.st_ino, metadata.st_ctime_ns):
        raise OriginChangeBlocked('Installed file changed; retained backup requires review')
    pinned = os.fstat(parent_fd)
    actual = os.stat(target.parent, follow_symlinks=False)
    if (actual.st_dev, actual.st_ino) != (pinned.st_dev, pinned.st_ino):
        raise OriginChangeBlocked('Installed directory changed; stop for review')
    os.replace(temporary, target.name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
    os.fsync(parent_fd)


def configure_origin(origin):
    from account_setup import require_context
    require_context()
    from tailscale_activate import (load_installed_record, verified_origin, read_status,
                                   verify_protected_website, require_empty_routes)
    from provision_bridge import origin_value
    origin = origin_value(origin)
    record = load_installed_record()
    if record.get('origin') != 'https://cloudstick.invalid' or record.get('state') != 'LOCAL_COMMISSIONED':
        raise OriginChangeBlocked('Only an unchanged local-only installation can prepare a new website address')
    require_empty_routes()
    if verified_origin(read_status()) != origin:
        raise OriginChangeBlocked('Tailscale website name changed')
    verify_protected_website('http://127.0.0.1:8091')
    hashes = record.get('installed_hashes')
    if not isinstance(hashes, dict) or not all(isinstance(hashes.get(n), str) for n in FILES):
        raise OriginChangeBlocked('Commissioned file checksums unavailable')
    opened = []
    try:
        for name in FILES:
            opened.append(open_source(name, hashes[name]))
        # Claim/backup before either installed file is replaced; never overwrite.
        from filen_activate import check_root_directory
        check_root_directory(DIRECTORY.parent)
        DIRECTORY.mkdir(mode=0o700)
        sync_directory(DIRECTORY.parent)
        old_record = RECORD.read_bytes()
        if json.loads(old_record) != record:
            raise OriginChangeBlocked('Installation record changed')
        write_new(DIRECTORY / 'state.original.json', old_record)
        for index, (_, _, _, data) in enumerate(opened):
            write_new(DIRECTORY / (str(index) + '.original.py'), data)
        plan = {'origin': origin, 'old_hashes': {n: hashes[n] for n in FILES}, 'new_hashes': {}}
        for name, (parent_fd, target, metadata, old_data) in zip(FILES, opened):
            if b'https://cloudstick.invalid' not in old_data:
                raise OriginChangeBlocked('Expected local-only website template missing')
            template = website_labels(old_data) if name == FILES[0] else old_data
            data = template.replace(b'https://cloudstick.invalid', origin.encode('ascii'))
            compile(data, str(target), 'exec')
            plan['new_hashes'][name] = digest(data)
            replace_source(parent_fd, target, metadata, data)
        # Root-only record update: preserve every prior field/checkpoint.
        if RECORD.read_bytes() != old_record:
            raise OriginChangeBlocked('Installation record changed; stop for review')
        updated = dict(record, origin=origin, installed_hashes=dict(hashes, **plan['new_hashes']))
        temporary = RECORD.parent / '.cloudstick-origin-state'
        write_new(temporary, (json.dumps(updated, indent=2, sort_keys=True)+'\n').encode())
        os.replace(temporary, RECORD)
        sync_directory(RECORD.parent)
        write_new(DIRECTORY / 'plan.json', (json.dumps(plan, indent=2)+'\n').encode())
        require_context()
        subprocess.run(['/usr/bin/systemctl', 'restart', 'cloudstick-direct-ui.service'],
                       check=True, cwd='/', env=ENVIRONMENT, timeout=90)
        # systemd's simple service can report started before the listener is ready.
        from tailscale_activate import wait_for_website
        wait_for_website('http://127.0.0.1:8091', local=True)
        for name, (parent_fd, target, _, _) in zip(FILES, opened):
            fd = os.open(target.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
            with os.fdopen(fd, 'rb') as stream:
                if digest(stream.read(2 * 1024 * 1024 + 1)) != plan['new_hashes'][name]:
                    raise OriginChangeBlocked('Website readback mismatch')
        write_new(DIRECTORY / 'VERIFIED', b'LOCAL_AUTH_VERIFIED\n')
        print('PASS: Website address configured; local password challenge verified')
        print('Original files and installation record retained for reviewed recovery')
    finally:
        for parent_fd, _, _, _ in opened:
            os.close(parent_fd)

"""Bounded manifests and conservative cooperative SFTP workspace policy.

SFTP v3 has no nofollow open, inode identity or conditional rename. Metadata
revalidation narrows ordinary races; it is NOT a sandbox against the same account
changing paths concurrently. No authoritative remote snapshot is claimed.
"""
import errno
import os
import posixpath
import stat
from dataclasses import dataclass
from pathlib import Path

MAX_ITEMS = 2048
MAX_DEPTH = 16
MAX_BYTES = 64 * 1024**3
PROTECTED = frozenset({'.ssh', '.aws', '.config', '.gnupg', '.local', '.cache',
                       'credentials', 'tokens', 'secrets', 'cloudstick',
                       'raspi-cloud-sync-pro', 'usb', 'images',
                       'scanner', 'dicom', 'patients'})


class Refused(ValueError):
    """Fixed, safe-to-display policy refusal."""


def text(value):
    if (not isinstance(value, str) or not value or len(value.encode('utf-8', 'strict')) > 4096
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise Refused('Invalid UTF-8 path or name')
    return value


def name(value):
    text(value)
    if value in ('.', '..') or '/' in value or '\\' in value or len(value.encode()) > 255:
        raise Refused('Invalid entry name')
    return value


def absolute(value):
    text(value)
    if (not value.startswith('/') or value.startswith('//') or '\\' in value
            or posixpath.normpath(value) != value or any(p in ('.', '..') for p in value.split('/'))):
        raise Refused('A normalized absolute path is required')
    return value


def safe_content(path):
    absolute(path)
    for part in path.split('/'):
        low = part.lower()
        if (low in PROTECTED or low.endswith(('.img', '.iso', '.qcow2', '.pem', '.key', '.dcm'))
                or low.startswith(('id_rsa', 'id_ed25519', 'service-account'))):
            raise Refused('Protected content is unavailable for transfer or mutation')
    if path == '/' or path.split('/')[1] in ('etc', 'proc', 'sys', 'dev', 'boot', 'root', 'run', 'var', 'opt', 'srv', 'mnt', 'media', 'usr', 'bin', 'sbin', 'lib', 'lib64'):
        raise Refused('Protected system or storage path')
    return path


# Bound to loaded source, never supplied by a UI/request. Keep source browsing
# separate: this is an additional local destination rule only.
_MANAGER_ROOT = Path(__file__).resolve().parent
_APPLICATION_ROOTS = (_MANAGER_ROOT, _MANAGER_ROOT.parent,
                      _MANAGER_ROOT.parent.parent / 'tools')
_SHELL_CONFIG = frozenset({'.bashrc', '.bash_profile', '.bash_login', '.bash_logout',
                           '.bash_aliases', '.bash_completion',
                           '.profile', '.zshrc', '.zshenv', '.zprofile', '.zlogin',
                           '.zlogout', '.kshrc', '.cshrc', '.tcshrc', '.login',
                           '.logout', '.pam_environment', '.bash_history',
                           '.zsh_history', '.netrc', '.gitconfig', '.git-credentials',
                           '.cloudstick-manager', '.git', '.codex', '.agents', '.env',
                           '.npmrc', '.pypirc', '.inputrc'})


def local_destination(path):
    """Deny application/config writes without restricting permitted reads."""
    safe_content(path)
    target = Path(path)
    if any(target == root or root in target.parents for root in _APPLICATION_ROOTS):
        raise Refused('Protected application destination')
    if any(part.lower() in _SHELL_CONFIG or part.startswith('cloudstick-trust-')
           for part in target.parts):
        raise Refused('Protected configuration or trust destination')
    return path


def local_directory_authority(info, *, parent=False, private_child=False):
    """Metadata-only write check; true denotes a root-owned sticky ancestor."""
    uid, mode = info.st_uid, info.st_mode
    user = os.getuid()
    if user == 0 or not stat.S_ISDIR(mode) or uid not in (0, user):
        raise Refused('Untrusted local directory owner or type')
    shared = bool(mode & 0o022)
    if parent and (uid != user or shared):
        raise Refused('Local destination parent must be owned and not shared writable')
    if private_child and (uid != user or mode & 0o077):
        raise Refused('Shared ancestor requires an owned private child')
    if shared and not (uid == 0 and mode & stat.S_ISVTX and not parent):
        raise Refused('Unsafe writable local ancestor')
    return shared


def local_write_parent(path, held=None):
    """Validate nofollow write ancestry; return a held owned commit parent.

    A sticky root-owned shared directory is only an ancestor of an owned private
    child. No permission repair. Same-account cooperative races remain excluded.
    """
    local_destination(path)
    absolute(path)
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        parts = path.split('/')[1:-1]
        shared = local_directory_authority(os.fstat(fd), parent=not parts)
        for index, part in enumerate(parts):
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
            shared = local_directory_authority(os.fstat(fd), parent=index == len(parts) - 1,
                                               private_child=shared)
        if held is not None:
            before, current = os.fstat(held), os.fstat(fd)
            local_directory_authority(before, parent=True)
            if (before.st_dev, before.st_ino) != (current.st_dev, current.st_ino):
                raise Refused('Local destination parent changed')
        result, fd = fd, None
        return result
    finally:
        if fd is not None:
            os.close(fd)


def recheck_local_write(path, held):
    fd = local_write_parent(path, held)
    os.close(fd)


USB_ROOT = '/mnt/cloudstick_ro'

def remote_read_source(path):
    """Allow only the fixed USB read tree; this proves no mount/snapshot state."""
    absolute(path)
    root = USB_ROOT
    if path == root or path.startswith(root + '/'):
        # Reuse every protected component/name rule without the system-root ban.
        safe_content('/read-source/' + path[len('/mnt/'):])
        return path
    return safe_content(path)


def kind(info):
    mode = getattr(info, 'st_mode', None)
    if mode is None:
        return 'unknown'
    for test, label in ((stat.S_ISREG, 'file'), (stat.S_ISDIR, 'directory'), (stat.S_ISLNK, 'symlink')):
        if test(mode):
            return label
    return 'special'


def metadata(info):
    return tuple(getattr(info, field, None) for field in
                 ('st_mode', 'st_uid', 'st_gid', 'st_size', 'st_mtime', 'st_ino', 'st_dev', 'st_nlink'))


def entry(path, info):
    mode = getattr(info, 'st_mode', None)
    label = kind(info)
    return {'name': posixpath.basename(path), 'path': path, 'type': label,
                'size': getattr(info, 'st_size', None), 'mtime': getattr(info, 'st_mtime', None),
                'permissions': stat.filemode(mode) if mode is not None else None,
                'selectable': label in ('file', 'directory')}


def missing(lstat, path):
    try:
        return lstat(path)
    except OSError as error:
        if error.errno == errno.ENOENT:
            return None
        raise


def local_parent(path):
    """Return a held parent dirfd, rejecting every symlink ancestor."""
    absolute(path)
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.split('/')[1:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise


def local_chain(path):
    """Freeze directory identities without following any local symlink."""
    absolute(path)
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    result, current = [], ''
    try:
        for part in path.split('/')[1:]:
            current += '/' + part
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
            result.append((current, metadata(os.fstat(fd))))
        return tuple(result)
    finally:
        os.close(fd)


def local_stat(path):
    fd = local_parent(path)
    try:
        return os.stat(name(posixpath.basename(path)), dir_fd=fd, follow_symlinks=False)
    finally:
        os.close(fd)


def remote_chain(client, path):
    absolute(path)
    current = ''
    result = []
    for part in path.split('/')[1:]:
        current += '/' + part
        info = client.lstat(current)
        if kind(info) != 'directory':
            raise Refused('Remote ancestor is not a real directory')
        result.append((current, metadata(info)))
    return tuple(result)


@dataclass(frozen=True)
class Item:
    source: str
    relative: str
    type: str
    metadata: tuple


def manifest(sources, lstat, children, *, source_rule=safe_content):
    if not isinstance(sources, (list, tuple)) or not 1 <= len(sources) <= MAX_ITEMS:
        raise Refused('Select a bounded set of entries')
    result, roots, total = [], set(), 0

    def visit(path, relative, depth):
        nonlocal total
        if depth > MAX_DEPTH or len(result) >= MAX_ITEMS:
            raise Refused('Transfer manifest limit exceeded')
        source_rule(path)
        info = lstat(path)
        label = kind(info)
        if label not in ('file', 'directory') or any(getattr(info, k, None) is None for k in ('st_mode', 'st_uid', 'st_gid', 'st_size', 'st_mtime')):
            raise Refused('Links, special entries or unknown metadata refused')
        if label == 'file':
            if info.st_size < 0:
                raise Refused('Invalid file size')
            total += info.st_size
            if total > MAX_BYTES:
                raise Refused('Transfer byte limit exceeded')
        result.append(Item(path, relative, label, metadata(info)))
        if label == 'directory':
            seen = set()
            for child in children(path):
                name(child)
                if child in seen:
                    raise Refused('Duplicate directory entry')
                seen.add(child)
                visit(posixpath.join(path, child), posixpath.join(relative, child), depth + 1)

    for source in sources:
        source_rule(source)
        base = name(posixpath.basename(source))
        if base in roots:
            raise Refused('Colliding selected names')
        roots.add(base)
        visit(source, base, 0)
    return tuple(result), total


class WorkspacePolicy:
    def __init__(self, client):
        self.client = client
        self.home = absolute(client.normalize('.'))
        safe_content(self.home)
        home = client.lstat(self.home)
        self.owner = getattr(home, 'st_uid', None)
        if (type(self.owner) is not int or self.owner <= 0
                or type(getattr(home, 'st_gid', None)) is not int
                or type(getattr(home, 'st_mode', None)) is not int):
            raise Refused('Unknown or unsafe server-home owner')
        self.workspace = self.home + '/CloudStick-Transfers'
        self.home_binding = metadata(home)[:3]
        self.check_home()

    def check_home(self):
        chain = remote_chain(self.client, self.home)
        for path, meta in chain:
            mode, uid = meta[:2]
            if (type(mode) is not int or type(uid) is not int or type(meta[2]) is not int
                    or uid not in (0, self.owner) or mode & 0o022):
                raise Refused('Unsafe server-home ancestor')
            if path == self.home and (uid != self.owner or meta[:3] != self.home_binding):
                raise Refused('Server-home identity changed')
        return chain

    def target(self, path, *, workspace_required=True):
        safe_content(path)
        if path != self.workspace and not path.startswith(self.workspace + '/'):
            raise Refused('Only the fixed private transfer workspace is writable')
        self.check_home()
        current = self.workspace
        relative = path[len(self.workspace):].strip('/')
        parents = [current]
        for part in relative.split('/')[:-1] if relative else []:
            current += '/' + name(part)
            parents.append(current)
        for parent in parents:
            info = missing(self.client.lstat, parent)
            if info is None and parent == self.workspace and not workspace_required:
                continue
            if (info is None or kind(info) != 'directory' or info.st_uid != self.owner or type(info.st_gid) is not int
                    or stat.S_IMODE(info.st_mode) != 0o700):
                raise Refused('Workspace and ancestors must be owned private directories')
        info = missing(self.client.lstat, path)
        if info is not None and (kind(info) not in ('file', 'directory')
                                 or info.st_uid != self.owner or type(info.st_gid) is not int or info.st_mode & 0o077
                                 or (kind(info) == 'directory' and stat.S_IMODE(info.st_mode) != 0o700)):
            raise Refused('Unsafe target owner, type or permissions')
        return info

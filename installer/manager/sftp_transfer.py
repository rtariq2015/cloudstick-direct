"""Checked Paramiko v3 requests, bounded byte streams and staged file commits.

No SSH authentication here. All handles stay on the session owner. STATUS OK is
an acknowledgement, not a durability or server-checksum guarantee.
"""
import hashlib
import os
import posixpath
import select
import stat
import struct
import time
import uuid

from paramiko import Message, SFTPAttributes, SFTPClient, SFTPError, SSHException
from paramiko.sftp import (
    CMD_ATTRS,
    CMD_CLOSE,
    CMD_DATA,
    CMD_FSTAT,
    CMD_HANDLE,
    CMD_INIT,
    CMD_NAME,
    CMD_OPEN,
    CMD_OPENDIR,
    CMD_READ,
    CMD_READDIR,
    CMD_STATUS,
    CMD_VERSION,
    CMD_WRITE,
    SFTP_FLAG_CREATE,
    SFTP_FLAG_EXCL,
    SFTP_FLAG_READ,
    SFTP_FLAG_WRITE,
    int64,
)
from sftp_policy import (
    Refused,
    kind,
    local_parent,
    local_write_parent,
    metadata,
    name,
    recheck_local_write,
)

CHUNK = 32768
PACKET_LIMIT = 256 * 1024


class Interrupted(OSError):
    pass


class UnknownCommit(OSError):
    pass


class PipeStream:
    """Socket-shaped binary pipe adapter; diagnostics never mix with SFTP bytes.

    Cancellation polls at <=50ms, including stalled reads AND writes. A partial
    protocol interruption poisons the connection; it must never be reused.
    """
    def __init__(self, process, stop, cancelled, timeout=30):
        self.process, self.stop, self.cancelled = process, stop, cancelled
        self.timeout = timeout
        self.diagnostics = bytearray()
        self.poisoned = False
        self.stderr_eof = False
        for stream in (process.stdin, process.stdout, process.stderr):
            os.set_blocking(stream.fileno(), False)

    def drain(self):
        try:
            data = os.read(self.process.stderr.fileno(), CHUNK)
            if not data:
                self.stderr_eof = True
            # Fixed cap; discard further diagnostics, never display raw bytes.
            room = 8192 - len(self.diagnostics)
            self.diagnostics.extend(data[:room])
        except BlockingIOError:
            pass

    def _io(self, data, writing):
        deadline = time.monotonic() + self.timeout
        fd = (self.process.stdin if writing else self.process.stdout).fileno()
        while True:
            if self.stop.is_set() or self.cancelled.is_set() or time.monotonic() >= deadline:
                self.poisoned = True
                raise Interrupted('Transport stopped or timed out')
            reads, writes, _ = select.select(
                ([] if self.stderr_eof else [self.process.stderr.fileno()]) + ([] if writing else [fd]),
                [fd] if writing else [], [], 0.05)
            if self.process.stderr.fileno() in reads:
                self.drain()
            try:
                if writing and writes:
                    return os.write(fd, data[:CHUNK])
                if not writing and fd in reads:
                    return os.read(fd, min(data, CHUNK))
            except BlockingIOError:
                continue

    def recv(self, count):
        return self._io(count, False)

    def send(self, data):
        return self._io(data, True)

    def close(self):
        # Process cleanup is performed by the owner, inside pinned trust lifetime.
        pass


class CheckedClient(SFTPClient):
    """Paramiko parser/serializer with strict v3 handshake and wire bounds."""
    def _send_version(self):
        self.extensions = {}
        message = Message()
        message.add_int(3)
        self._send_packet(CMD_INIT, message)
        command, data = self._read_packet()
        if command != CMD_VERSION or len(data) < 4 or struct.unpack('>I', data[:4])[0] != 3:
            raise SFTPError('SFTP v3 required')
        rest = data[4:]
        # Parse extension pairs strictly; Paramiko's default discards them.
        values = []
        while rest:
            if len(rest) < 4:
                raise SFTPError('Invalid extension length')
            size = struct.unpack('>I', rest[:4])[0]
            if size > len(rest) - 4 or size > 4096:
                raise SFTPError('Invalid extension value')
            values.append(rest[4:4 + size].decode('utf-8', 'strict'))
            rest = rest[4 + size:]
        if len(values) % 2 or len(values) > 128:
            raise SFTPError('Invalid extension pairs')
        self.extensions = dict(zip(values[::2], values[1::2]))
        return 3

    def _read_packet(self):
        size = struct.unpack('>I', self._read_all(4))[0]
        if not 1 <= size <= PACKET_LIMIT:
            raise SFTPError('Packet bound exceeded')
        data = self._read_all(size)
        if data[0] in (CMD_HANDLE, CMD_DATA):
            if len(data) < 9:
                raise SFTPError('Truncated binary response')
            count = struct.unpack('>I', data[5:9])[0]
            if count != len(data) - 9 or count == 0:
                raise SFTPError('Invalid binary response length')
            if data[0] == CMD_HANDLE and count > 1024:
                raise SFTPError('Oversized handle')
        if data[0] == CMD_STATUS:
            # Paramiko Message pads truncated fields with zeroes. Reject a short
            # STATUS rather than accidentally accepting a fabricated STATUS OK.
            rest = data[1:]
            if len(rest) < 16:
                raise SFTPError('Truncated status acknowledgement')
            rest = rest[8:]
            for _ in range(2):
                if len(rest) < 4:
                    raise SFTPError('Truncated status string')
                length = struct.unpack('>I', rest[:4])[0]
                if length > len(rest) - 4:
                    raise SFTPError('Truncated status string')
                rest = rest[4 + length:]
            if rest:
                raise SFTPError('Unexpected status payload')
        return data[0], data[1:]

    def _log(self, *args, **kwargs):
        # Paths and protocol buffers never enter Paramiko/application logs.
        pass

    def directory(self, path):
        command, message = self._request(CMD_OPENDIR, path)
        if command != CMD_HANDLE:
            raise SFTPError('Expected directory handle')
        handle = message.get_binary()
        result = []
        try:
            while True:
                try:
                    command, message = self._request(CMD_READDIR, handle)
                except EOFError:
                    break
                if command != CMD_NAME:
                    raise SFTPError('Expected structured names')
                count = message.get_int()
                if count > 2048 or len(result) + count > 2050:
                    raise Refused('Directory entry limit exceeded')
                for _ in range(count):
                    filename = message.get_binary().decode('utf-8', 'strict')
                    message.get_binary()  # Discard longname, never parse/render it.
                    info = SFTPAttributes._from_msg(message)
                    if filename in ('.', '..'):
                        continue
                    name(filename)
                    info.filename = filename
                    result.append(info)
        finally:
            checked_close(self, handle)
        return result


def checked_close(client, handle):
    command, _ = client._request(CMD_CLOSE, handle)
    if command != CMD_STATUS:
        raise SFTPError('Missing CLOSE acknowledgement')


class Handle:
    """No SFTPFile GC or suppressed close; all writes synchronously acknowledged."""
    def __init__(self, client, path, writing=False):
        self.client, self.path = client, path
        flags = SFTP_FLAG_WRITE | SFTP_FLAG_CREATE | SFTP_FLAG_EXCL if writing else SFTP_FLAG_READ
        attrs = SFTPAttributes()
        if writing:
            attrs.st_mode = 0o600
        command, message = client._request(CMD_OPEN, path, flags, attrs)
        if command != CMD_HANDLE:
            raise SFTPError('Expected file handle')
        self.handle, self.offset, self.closed = message.get_binary(), 0, False

    def stat(self):
        command, message = self.client._request(CMD_FSTAT, self.handle)
        if command != CMD_ATTRS:
            raise SFTPError('Expected handle metadata')
        return SFTPAttributes._from_msg(message)

    def read(self):
        try:
            command, message = self.client._request(CMD_READ, self.handle, int64(self.offset), CHUNK)
        except EOFError:
            return b''
        if command != CMD_DATA:
            raise SFTPError('Expected file data')
        data = message.get_binary()
        if not data or len(data) > CHUNK:
            raise SFTPError('Invalid read length')
        self.offset += len(data)
        return data

    def write(self, data):
        if not data or len(data) > CHUNK:
            raise Refused('Invalid write chunk')
        command, _ = self.client._request(CMD_WRITE, self.handle, int64(self.offset), data)
        if command != CMD_STATUS:
            raise SFTPError('Missing WRITE acknowledgement')
        self.offset += len(data)

    def close(self):
        if not self.closed:
            self.closed = True
            checked_close(self.client, self.handle)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def remote_digest(client, path, expected, check):
    digest, size = hashlib.sha256(), 0
    before = metadata(client.lstat(path))
    if before != expected or kind(client.lstat(path)) != 'file':
        raise Refused('Remote file changed before verification')
    with Handle(client, path) as handle:
        if metadata(handle.stat()) != expected:
            raise Refused('Remote handle differs from planned path')
        while True:
            check()
            data = handle.read()
            if not data:
                break
            size += len(data)
            if size > expected[3]:
                raise Refused('Remote file grew during verification')
            digest.update(data)
        if metadata(handle.stat()) != expected:
            raise Refused('Remote handle changed during verification')
    if size != expected[3] or metadata(client.lstat(path)) != expected:
        raise Refused('Remote path changed during verification')
    return digest.hexdigest()


def upload(client, item, destination, original, *, check, progress, replace=False):
    """Exclusive part -> checked close -> remote readback -> checked rename."""
    parent = local_parent(item.source)
    fd, part, staged = None, None, None
    committed = False
    try:
        fd = os.open(posixpath.basename(item.source), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        if metadata(os.fstat(fd)) != item.metadata or not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refused('Local source changed')
        part = posixpath.join(posixpath.dirname(destination), '.cloudstick-part-' + uuid.uuid4().hex)
        digest, count = hashlib.sha256(), 0
        with Handle(client, part, writing=True) as handle:
            staged = metadata(handle.stat())
            parent_info = client.lstat(posixpath.dirname(part))
            if (staged[0] is None or stat.S_IMODE(staged[0]) != 0o600
                    or staged[1] != parent_info.st_uid or not stat.S_ISREG(staged[0])):
                raise Refused('Unsafe staged owner, permissions or type')
            while True:
                check()
                data = os.read(fd, CHUNK)
                if not data:
                    break
                if count + len(data) > item.metadata[3]:
                    raise Refused('Source grew during upload')
                handle.write(data)
                count += len(data)
                digest.update(data)
                progress('transferring', count)
            staged = metadata(handle.stat())
        if count != item.metadata[3] or metadata(os.fstat(fd)) != item.metadata:
            raise Refused('Local source changed during upload')
        if staged[3] != count:
            raise Refused('Server acknowledged an unexpected staged size')
        progress('verifying', count)
        if remote_digest(client, part, staged, check) != digest.hexdigest():
            raise Refused('Staged SHA256 readback mismatch')
        check()
        current = client.lstat(destination) if original is not None else None
        if original is not None and metadata(current) != original:
            raise Refused('Destination changed before commit')
        progress('committing', count)
        try:
            if replace:
                client.posix_rename(part, destination)
            else:
                client.rename(part, destination)  # SFTP no-clobber, never unlink old.
        except (EOFError, Interrupted, BrokenPipeError, ConnectionError, SSHException) as error:
            part = None  # Lost reply: never blindly roll back a possibly committed file.
            raise UnknownCommit('Commit outcome unknown') from error
        committed = True
        part = None
        return count, digest.hexdigest()
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent)
        if (part is not None and staged is not None and not committed
                and not getattr(client.sock, 'poisoned', False)):
            # Remove only our identifiable exclusive file, while protocol is usable.
            try:
                observed = metadata(client.lstat(part))
                if observed[:3] == staged[:3] and 0 <= observed[3] <= item.metadata[3]:
                    client.remove(part)
            except (OSError, EOFError, SSHException):
                pass


def download(client, item, destination, original, *, check, progress):
    """Held nofollow local parent; exclusive part and local SHA256 reread."""
    parent = local_write_parent(destination)
    part = '.cloudstick-part-' + uuid.uuid4().hex
    fd, owned = None, None
    count, digest = 0, hashlib.sha256()
    try:
        check()
        recheck_local_write(destination, parent)
        fd = os.open(part, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        owned = os.fstat(fd)
        if metadata(client.lstat(item.source)) != item.metadata:
            raise Refused('Remote source changed')
        with Handle(client, item.source) as handle:
            if metadata(handle.stat()) != item.metadata:
                raise Refused('Remote path/handle mismatch')
            while True:
                check()
                data = handle.read()
                if not data:
                    break
                count += len(data)
                if count > item.metadata[3]:
                    raise Refused('Remote source grew')
                digest.update(data)
                view = memoryview(data)
                while view:
                    written = os.write(fd, view)
                    if written <= 0:
                        raise OSError('Short local write')
                    view = view[written:]
                progress('transferring', count)
            if metadata(handle.stat()) != item.metadata:
                raise Refused('Remote handle changed')
        if count != item.metadata[3] or metadata(client.lstat(item.source)) != item.metadata:
            raise Refused('Remote source changed during download')
        progress('verifying', count)
        os.lseek(fd, 0, os.SEEK_SET)
        reread = hashlib.sha256()
        while True:
            check()
            data = os.read(fd, CHUNK)
            if not data:
                break
            reread.update(data)
        if reread.digest() != digest.digest():
            raise Refused('Local SHA256 reread mismatch')
        check()
        base = name(posixpath.basename(destination))
        try:
            observed = metadata(os.stat(base, dir_fd=parent, follow_symlinks=False))
        except FileNotFoundError:
            observed = None
        if observed != original:
            raise Refused('Local destination changed')
        progress('committing', count)
        check()
        recheck_local_write(destination, parent)
        current = os.stat(part, dir_fd=parent, follow_symlinks=False)
        staged = os.fstat(fd)
        for info in (current, staged):
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
                    or info.st_size != count):
                raise Refused('Unsafe local PART type, owner, mode, links or length')
        if ((current.st_dev, current.st_ino) != (owned.st_dev, owned.st_ino)
                or metadata(current) != metadata(staged)):
            raise Refused('Local PART identity changed before commit')
        if original is None:
            os.link(part, base, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
            os.unlink(part, dir_fd=parent)
        else:
            os.replace(part, base, src_dir_fd=parent, dst_dir_fd=parent)
        part = None
        return count, digest.hexdigest()
    finally:
        if fd is not None:
            os.close(fd)
        if part is not None and owned is not None:
            try:
                current = os.stat(part, dir_fd=parent, follow_symlinks=False)
                if (current.st_ino, current.st_dev) == (owned.st_ino, owned.st_dev):
                    os.unlink(part, dir_fd=parent)
            except FileNotFoundError:
                pass
        os.close(parent)

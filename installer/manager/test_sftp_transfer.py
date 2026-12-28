"""Real Paramiko SFTP wire parser over a synchronous synthetic byte stream.

No sockets/SSH proof. This exercises actual serialized requests and replies, not
SFTPClient mocks. Actual OpenSSH fixtures live separately in test_sftp_e2e.
"""
import errno
import os
import struct
import tempfile
import unittest
from pathlib import Path

import paramiko
from paramiko import (
    Message,
    SFTPAttributes,
    SFTPHandle,
    SFTPServer,
    SFTPServerInterface,
)
from paramiko.sftp import (
    CMD_CLOSE,
    CMD_EXTENDED,
    CMD_INIT,
    CMD_OPEN,
    CMD_STATUS,
    CMD_VERSION,
    CMD_WRITE,
    SFTP_FAILURE,
    SFTP_FLAG_CREATE,
    SFTP_FLAG_EXCL,
    SFTP_FLAG_WRITE,
    SFTP_OK,
    BaseSFTP,
)
from sftp_policy import Refused, local_write_parent, manifest, metadata
from sftp_transfer import CheckedClient, UnknownCommit, download, upload

ROOT = Path(__file__).resolve().parents[2]


def private_local_data(case):
    """Disposable local data only; never repair or bypass unsafe host ancestry."""
    temp = tempfile.TemporaryDirectory(prefix='.sftp-data-')
    case.addCleanup(temp.cleanup)
    root = Path(temp.name)
    try:
        fd = local_write_parent(str(root / 'probe'))
    except Refused as error:
        case.skipTest('No trusted local write ancestry in this sandbox: ' + str(error))
    else:
        os.close(fd)
    return root


class WireFS:
    """Disposable protocol fixture; uses only its own local filesystem."""
    def __init__(self, root, faults=()):
        self.root, self.faults, self.requests = Path(root), set(faults), []
        self.buffer, self.input = bytearray(), bytearray()
        self.poisoned = False
        fixture = self

        class HandleImpl(SFTPHandle):
            def stat(self):
                return SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))

            def read(self, offset, length):
                data = super().read(offset, length)
                if 'corrupt' in fixture.faults and data:
                    return b'!' + data[1:]
                return data

            def write(self, offset, data):
                return super().write(offset, data[:-1] if 'short-write' in fixture.faults else data)

        class Files(SFTPServerInterface):
            def canonicalize(self, path):
                return '/home/pi' if path == '.' else path

            def lstat(self, path):
                try:
                    result = SFTPAttributes.from_stat(fixture.path(path).lstat())
                    if path in ('/', '/home'):
                        result.st_uid, result.st_mode = 0, 0o40755
                    return result
                except OSError as e:
                    return SFTPServer.convert_errno(e.errno)

            stat = lstat

            def list_folder(self, path):
                try:
                    entries = []
                    for p in fixture.path(path).iterdir():
                        a = SFTPAttributes.from_stat(p.lstat())
                        a.filename = p.name
                        entries.append(a)
                    return entries
                except OSError as e:
                    return SFTPServer.convert_errno(e.errno)

            def open(self, path, flags, attrs):
                if 'deny' in fixture.faults:
                    return paramiko.SFTP_PERMISSION_DENIED
                try:
                    fd = os.open(fixture.path(path), flags | os.O_NOFOLLOW, attrs.st_mode or 0o600)
                    handle = HandleImpl(flags)
                    handle.readfile = os.fdopen(fd, 'wb' if flags & os.O_WRONLY else 'rb', buffering=0)
                    handle.writefile = handle.readfile
                    return handle
                except OSError as e:
                    return SFTPServer.convert_errno(e.errno)

            def mkdir(self, path, attrs):
                try:
                    fixture.path(path).mkdir(mode=attrs.st_mode or 0o700)
                    return SFTP_OK
                except OSError as e:
                    return SFTPServer.convert_errno(e.errno)

            def remove(self, path):
                fixture.path(path).unlink()
                return SFTP_OK

            def rmdir(self, path):
                try:
                    fixture.path(path).rmdir()
                    return SFTP_OK
                except OSError as e:
                    return SFTPServer.convert_errno(e.errno)

            def rename(self, old, new):
                if fixture.path(new).exists():
                    return SFTP_FAILURE
                fixture.path(old).rename(fixture.path(new))
                if 'lost-commit' in fixture.faults:
                    raise EOFError('Synthetic lost reply')
                return SFTP_OK

            def posix_rename(self, old, new):
                fixture.path(old).replace(fixture.path(new))
                if 'lost-commit' in fixture.faults:
                    raise EOFError('Synthetic lost reply')
                return SFTP_OK

        self.server = SFTPServer.__new__(SFTPServer)
        BaseSFTP.__init__(self.server)
        self.server.sock = self
        self.server.server = Files(None)
        self.server.file_table, self.server.folder_table, self.server.next_handle = {}, {}, 0
        self.server._log = lambda *args: None
        self.server._send_packet = self.reply
        self.client = CheckedClient(self)

    def path(self, remote):
        return self.root / remote.lstrip('/')

    def send(self, data):
        # Called by both client and server. Server _send_packet is redirected
        # below so that replies never re-enter the request processor.
        self.input.extend(data)
        while len(self.input) >= 4:
            length = struct.unpack('>I', self.input[:4])[0]
            if len(self.input) < length + 4:
                break
            packet = bytes(self.input[4:length + 4])
            del self.input[:length + 4]
            command, payload = packet[0], packet[1:]
            if command == CMD_INIT:
                reply = Message()
                reply.add_int(3)
                if 'no-extension' not in self.faults:
                    reply.add_string('posix-rename@openssh.com')
                    reply.add_string('1')
                self.reply(CMD_VERSION, reply)
                continue
            message = Message(payload)
            number = message.get_int()
            self.requests.append((command, Message(message.get_remainder())))
            if command == CMD_CLOSE and 'close-error' in self.faults:
                self.server._send_status(number, SFTP_FAILURE)
            elif command == CMD_WRITE and 'short-ack' in self.faults:
                m = Message()
                m.add_int(number)
                self.reply(CMD_STATUS, m)
            else:
                self.server._process(command, number, message)
        return len(data)

    def reply(self, command, message):
        data = bytes([command]) + message.asbytes()
        self.buffer.extend(struct.pack('>I', len(data)) + data)

    def recv(self, size):
        if not self.buffer:
            raise EOFError('No synthetic reply')
        data = bytes(self.buffer[:size])
        del self.buffer[:size]
        return data

    def close(self):
        for handle in self.server.file_table.values():
            handle.close()


class Transfers(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='.st-', dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source ☃ space'
        self.source.write_bytes(b'hello\x00world' * 10000)
        self.server_root = self.root / 'server'
        (self.server_root / 'home/pi/CloudStick-Transfers').mkdir(parents=True, mode=0o700)
        self.wire = WireFS(self.server_root)
        self.addCleanup(self.wire.close)
        self.client = self.wire.client
        self.target = '/home/pi/CloudStick-Transfers/file ☃'
        self.item = manifest([str(self.source)], os.lstat, os.listdir)[0][0]
        self.progress = []

    def up(self, original=None, replace=False):
        return upload(self.client, self.item, self.target, original, check=lambda: None,
                      progress=lambda *args: self.progress.append(args), replace=replace)

    def test_upload_wire_flags_close_and_readback(self):
        count, digest = self.up()
        self.assertEqual(self.wire.path(self.target).read_bytes(), self.source.read_bytes())
        self.assertEqual(count, self.source.stat().st_size)
        self.assertEqual(len(digest), 64)
        opens = [m for command, m in self.wire.requests if command == CMD_OPEN]
        self.assertTrue(opens[0].get_text().split('/')[-1].startswith('.cloudstick-part-'))
        self.assertEqual(opens[0].get_int(), SFTP_FLAG_WRITE | SFTP_FLAG_CREATE | SFTP_FLAG_EXCL)
        self.assertEqual(SFTPAttributes._from_msg(opens[0]).st_mode, 0o600)
        self.assertIn('verifying', [p[0] for p in self.progress])
        self.assertIn('committing', [p[0] for p in self.progress])
        self.assertEqual(sum(c == CMD_CLOSE for c, _ in self.wire.requests), 2)

    def test_invalid_handshake_and_oversized_packet_refused(self):
        from sftp_transfer import PACKET_LIMIT
        class BadStream:
            def __init__(self, payload):
                self.payload = bytearray(payload)
            def send(self, data):
                return len(data)
            def recv(self, size):
                result = bytes(self.payload[:size])
                del self.payload[:size]
                return result
        for payload in (struct.pack('>I', PACKET_LIMIT + 1),
                        struct.pack('>IBI', 5, CMD_VERSION, 2)):
            with self.subTest(payload=payload), self.assertRaises(paramiko.SFTPError):
                CheckedClient(BadStream(payload))

    def test_large_file_bounded_requests(self):
        self.source.write_bytes(bytes(range(256)) * 16384)
        self.item = manifest([str(self.source)], os.lstat, os.listdir)[0][0]
        self.assertEqual(self.up()[0], 4194304)
        writes = [m for c, m in self.wire.requests if c == CMD_WRITE]
        self.assertEqual(len(writes), 128)
        for request in writes:
            request.get_binary()
            request.get_int64()
            self.assertLessEqual(len(request.get_binary()), 32768)

    def test_empty_file(self):
        self.source.write_bytes(b'')
        self.item = manifest([str(self.source)], os.lstat, os.listdir)[0][0]
        self.assertEqual(self.up()[0], 0)
        self.assertEqual(self.wire.path(self.target).read_bytes(), b'')

    def test_no_clobber_preserves_old(self):
        self.wire.path(self.target).write_bytes(b'old')
        with self.assertRaises(OSError):
            self.up()
        self.assertEqual(self.wire.path(self.target).read_bytes(), b'old')
        self.assertFalse(list(self.wire.path(self.target).parent.glob('.cloudstick-part-*')))

    def test_atomic_overwrite_preserves_old_through_verification(self):
        self.wire.path(self.target).write_bytes(b'old')
        original = metadata(self.client.lstat(self.target))
        self.up(original, True)
        self.assertIn(CMD_EXTENDED, [c for c, _ in self.wire.requests])
        self.assertEqual(self.wire.path(self.target).read_bytes(), self.source.read_bytes())

    def test_corrupt_readback_never_commits(self):
        self.wire.faults.add('corrupt')
        with self.assertRaises(Refused):
            self.up()
        self.assertFalse(self.wire.path(self.target).exists())
        self.assertFalse(list(self.wire.path(self.target).parent.glob('.cloudstick-part-*')))

    def test_short_server_write_detected(self):
        self.wire.faults.add('short-write')
        with self.assertRaises(Refused):
            self.up()
        self.assertFalse(self.wire.path(self.target).exists())

    def test_short_status_ack_refused(self):
        self.wire.faults.add('short-ack')
        with self.assertRaises(paramiko.SFTPError):
            self.up()
        self.assertFalse(self.wire.path(self.target).exists())

    def test_close_failure_never_commits(self):
        self.wire.faults.add('close-error')
        with self.assertRaises(OSError):
            self.up()
        self.assertFalse(self.wire.path(self.target).exists())

    def test_permission_denial(self):
        self.wire.faults.add('deny')
        with self.assertRaises(PermissionError):
            self.up()
        self.assertFalse(self.wire.path(self.target).exists())

    def test_lost_commit_is_unknown_without_rollback(self):
        self.wire.faults.add('lost-commit')
        with self.assertRaises(UnknownCommit):
            self.up()
        self.assertTrue(self.wire.path(self.target).exists())

    def test_download_hash_reread_and_destination_protection(self):
        self.up()
        items, _ = manifest([self.target], self.client.lstat, lambda _: [])
        destination = str(private_local_data(self) / 'download')
        count, digest = download(self.client, items[0], destination, None, check=lambda: None,
                                 progress=lambda *args: None)
        self.assertEqual(count, self.source.stat().st_size)
        self.assertEqual(Path(destination).read_bytes(), self.source.read_bytes())
        self.assertEqual(len(digest), 64)
        with self.assertRaises(Refused):
            download(self.client, items[0], destination, None, check=lambda: None, progress=lambda *a: None)

    def test_cancel_upload_removes_identifiable_part(self):
        calls = 0

        def check():
            nonlocal calls
            calls += 1
            if calls == 3:
                raise OSError(errno.ECANCELED, 'Synthetic cancellation')

        with self.assertRaises(OSError):
            upload(self.client, self.item, self.target, None, check=check, progress=lambda *a: None)
        self.assertFalse(self.wire.path(self.target).exists())
        self.assertFalse(list(self.wire.path(self.target).parent.glob('.cloudstick-part-*')))

    def test_remote_change_before_download(self):
        self.up()
        item = manifest([self.target], self.client.lstat, lambda _: [])[0][0]
        self.wire.path(self.target).write_bytes(b'changed')
        output = private_local_data(self)
        with self.assertRaises(Refused):
            download(self.client, item, str(output / 'out'), None, check=lambda: None, progress=lambda *a: None)
        self.assertFalse(list(output.glob('.cloudstick-part-*')))


if __name__ == '__main__':
    unittest.main()

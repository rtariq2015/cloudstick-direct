"""Synthetic Link login regression tests. Never open a real wallet or SSH connection."""
import io
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pi_login as login
import saved_session as saved


class Login(unittest.TestCase):
    def setUp(self):
        self.target = Path(self.enterContext(tempfile.TemporaryDirectory())) / 'profile.json'
        self.profile = {'cert': 'fixture', 'token': 'b'*64, 'ip': 'fixture'}
        self.enterContext(patch.object(login.link, 'fingerprint', return_value='A'*64))
        self.store = self.enterContext(patch.object(login, 'store', return_value='fixture value'))
        self.alias = 'cloudstick-'+'a'*64
        self.pin = self.alias, self.alias+' ssh-ed25519 '+'A'*68
        login.link.save(self.target, self.profile)

    def remember(self):
        login.remember(self.target, self.profile, self.pin, 'fixture value')

    def test_opt_in_change_and_remove(self):
        self.assertFalse(login.enabled(self.target))
        self.remember()
        self.assertTrue(login.ready(self.target))
        self.assertEqual(login.password(self.target, self.profile, self.pin), b'fixture value')
        login.remember(self.target, self.profile, self.pin, 'change')
        self.store.assert_called_with('save', login.identity(self.profile, self.pin), 'change')
        for f in self.target.parent.iterdir():
            self.assertNotIn(b'fixture value', f.read_bytes())
            self.assertNotIn(b'change', f.read_bytes())
        login.forget(self.target, login.link.revision(self.target))
        self.assertFalse(login.enabled(self.target))
        self.assertTrue(self.target.exists())
        self.store.assert_called_with('forget', login.identity(self.profile, self.pin))

    def test_stale_pair_or_host_stops_before_load(self):
        self.remember()
        self.store.reset_mock()
        with self.assertRaises(login.Unavailable):
            login.password(self.target, self.profile, (self.alias, self.pin[1][:-1]+'B'))
        new = dict(self.profile, token='c'*64)
        login.link.save(self.target, new)
        with self.assertRaises(login.Unavailable):
            login.password(self.target, new, self.pin)
        with self.assertRaises(login.Unavailable):
            login.remember(self.target, new, self.pin, 'another')
        self.store.assert_not_called()

    def test_locked_or_failed_save_stays_removable_and_cannot_load(self):
        self.store.side_effect = login.Unavailable
        with self.assertRaises(login.Unavailable):
            self.remember()
        self.assertTrue(login.enabled(self.target))
        self.assertFalse(login.ready(self.target))
        self.store.reset_mock()
        with self.assertRaises(login.Unavailable):
            login.password(self.target, self.profile, self.pin)
        self.store.assert_not_called()
        self.store.side_effect = None
        login.forget(self.target, login.link.revision(self.target))
        self.assertFalse(login.enabled(self.target))

    def test_forget_is_guarded_and_removes_credentials_before_profile(self):
        self.remember()
        old = login.link.revision(self.target)
        with self.assertRaises(login.link.SavedLogin):
            login.link.forget_profile(self.target, old)
        self.store.side_effect = login.Unavailable
        with self.assertRaises(login.Unavailable):
            login.forget(self.target, old, remove_profile=True)
        self.assertTrue(self.target.exists() and login.enabled(self.target))
        self.store.side_effect = None
        login.forget(self.target, old, remove_profile=True)
        self.assertFalse(self.target.exists() or login.enabled(self.target))

    def test_unusable_input(self):
        for value in (None, '', 'a\n', 'ab\r', 'a\0b', 'ü'*128):
            self.assertFalse(login.valid(value))

    def test_reject_nonchild_and_wrong_prompt(self):
        master = Mock(pid=os.getppid())
        master.poll.return_value = None
        peer = Mock()
        peer.getsockopt.return_value = struct.pack('3i', os.getpid(), os.getuid(), 0)
        peer.recv.return_value = b'Anything else'
        with self.assertRaises(login.Unavailable):
            saved.answer(peer, master, '192.0.2.4', self.alias, b'value')
        peer.recv.return_value = f"pi@{self.alias}'s password: ".encode()
        master.pid = -1
        with self.assertRaises(login.Unavailable):
            saved.answer(peer, master, '192.0.2.4', self.alias, b'value')
        peer.sendall.assert_not_called()
        master.pid = os.getppid()
        saved.answer(peer, master, '192.0.2.4', self.alias, b'value')
        peer.sendall.assert_called_once_with(b'value')
        peer.sendall.reset_mock()
        peer.recv.return_value = b"pi@192.0.2.4's password: "
        saved.answer(peer, master, '192.0.2.4', self.alias, b'value')
        peer.sendall.assert_called_once_with(b'value')
        peer.recv.return_value = b"pi@192.0.2.5's password: "
        with self.assertRaises(login.Unavailable):
            saved.answer(peer, master, '192.0.2.4', self.alias, b'value')
        peer.sendall.assert_called_once_with(b'value')

    def test_sudo_once_on_exact_prompt_only(self):
        prompt = b'CloudStick administrator password: '
        for text, expected in [(prompt, b'fixture\n'), (prompt*2, b'fixture\n'), (b'prefix'+prompt, b'')]:
            with patch.object(saved.subprocess, 'Popen') as factory:
                proc = factory.return_value.__enter__.return_value
                proc.stdout = io.BytesIO(text+b'\r\nCLOUDSTICK USB loaded\r\n')
                proc.stdin = io.BytesIO()
                proc.wait.return_value = 0
                if text == prompt:
                    self.assertEqual(saved.session.prompt(['fake'], password=b'fixture'),
                                     (b'CLOUDSTICK USB loaded', 0))
                else:
                    with self.assertRaises(PermissionError):
                        saved.session.prompt(['fake'], password=b'fixture')
                self.assertEqual(proc.stdin.getvalue(), expected)
                self.assertNotIn('fixture', str(factory.call_args))

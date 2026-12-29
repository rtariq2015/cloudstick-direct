"""No host USB, service, root or network access."""

import contextlib
import hashlib
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import usb_watch as w

ACTIVE = w.Reading("123.usb", 12, "configured", True, False, 42)
SLEEP = replace(ACTIVE, suspended=True)
EJECT = replace(SLEEP, loaded=False)
READY = replace(ACTIVE, state="not attached")


class Detection(unittest.TestCase):
    def feed(self, rows):
        m = w.Monitor()
        return [m.observe(row, i * 0.5) for i, row in enumerate(rows)]

    def test_sleep_never_recovers(self):
        self.assertFalse(any(self.feed([ACTIVE] + [SLEEP] * 100)))
        self.assertEqual(SLEEP.status, "suspended-media-loaded")

    def test_eject_must_be_observed(self):
        self.assertFalse(any(self.feed([EJECT] * 100)))

    def test_release_with_active_host(self):
        self.assertFalse(
            any(self.feed([ACTIVE] + [replace(EJECT, suspended=False)] * 30))
        )

    def test_delay(self):
        self.assertEqual(self.feed([ACTIVE] + [EJECT] * 7), [False] * 7 + [True])

    def test_changes_restart_timer(self):
        for change in (
            ACTIVE,
            READY,
            replace(EJECT, frame=44),
            replace(EJECT, instance=15),
            replace(EJECT, suspended=False),
            replace(EJECT, controller="456.usb"),
        ):
            with self.subTest(change=change):
                self.assertFalse(
                    any(self.feed([ACTIVE] + [EJECT] * 5 + [change] + [EJECT] * 6))
                )

    def test_delay_gap(self):
        m = w.Monitor()
        m.observe(ACTIVE, 1)
        m.observe(EJECT, 1.5)
        self.assertFalse(m.observe(EJECT, 5))
        self.assertFalse(m.armed)


class Hardware(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.dev = self.root / "devices/123.usb"
        self.port = self.dev / "udc/123.usb"
        self.lun = self.dev / "gadget.0/lun0"
        self.regs = self.root / "kernel/debug/usb/123.usb/state"
        self.params = self.root / "module/g_mass_storage/parameters"
        for d in [
            self.port,
            self.lun,
            self.regs.parent,
            self.params,
            self.root / "class/udc",
            self.root / "dwc2",
        ]:
            d.mkdir(parents=True)
        (self.root / "class/udc/123.usb").symlink_to(self.port)
        (self.port / "device").symlink_to(self.dev)
        (self.dev / "driver").symlink_to(self.root / "dwc2")
        for f, v in [
            (self.port / "function", "g_mass_storage"),
            (self.port / "state", "configured"),
            (self.params / "file", "/piusb.img"),
            (self.params / "removable", "Y"),
            (self.params / "ro", "N"),
            (self.lun / "file", "/piusb.img"),
            (self.lun / "ro", "0"),
            (self.regs, "DCFG=0x00000000, DCTL=0x00000000, DSTS=0x00002a01"),
        ]:
            f.write_text(v + "\n")
        self.enterContext(patch.object(w, "SYS", self.root))

    def test_known_layout(self):
        self.assertEqual(w.read_port(), replace(SLEEP, instance=self.lun.stat().st_ino))
        (self.lun / "file").write_text("")
        self.assertFalse(w.read_port().loaded)

    def test_unknown_register(self):
        for value in ("", "DSTS=0x00000009", "DSTS=0x123"):
            self.regs.write_text(value)
            with self.assertRaises(RuntimeError):
                w.read_port()

    def test_wrong_medium(self):
        (self.lun / "file").write_text("/another.img")
        with self.assertRaises(RuntimeError):
            w.read_port()

    def test_multiple_luns(self):
        (self.lun.parent / "lun1").mkdir()
        with self.assertRaises(ValueError):
            w.read_port()

    def test_missing_media_indicator(self):
        (self.lun / "file").unlink()
        with self.assertRaises(FileNotFoundError):
            w.read_port()


class Recovery(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(patch.object(w, "restart_gadget"))
        self.port = self.enterContext(patch.object(w, "read_port"))
        self.guard = self.enterContext(
            patch.object(w, "admission", side_effect=contextlib.nullcontext)
        )
        self.enterContext(patch.object(w.time, "sleep"))

    def test_automatic(self):
        self.port.side_effect = [EJECT, READY]
        w.recover(EJECT)
        self.run.assert_called_once()

    def test_loaded_needs_operator(self):
        with self.assertRaises(RuntimeError):
            w.recover(SLEEP)
        self.run.assert_not_called()

    def test_confirmation(self):
        self.port.side_effect = [SLEEP] * 9 + [READY]
        with (
            patch.object(w.sys.stdin, "isatty", return_value=True),
            patch.object(w.sys.stdout, "isatty", return_value=True),
            patch("builtins.input", return_value="EJECTED AND UNPLUGGED"),
            patch("builtins.print"),
        ):
            w.manual()
        self.run.assert_called_once()

    def test_wrong_confirmation(self):
        self.port.return_value = SLEEP
        with (
            patch.object(w.sys.stdin, "isatty", return_value=True),
            patch.object(w.sys.stdout, "isatty", return_value=True),
            patch("builtins.input", return_value="yes"),
            patch("builtins.print"),
            self.assertRaises(RuntimeError),
        ):
            w.manual()
        self.run.assert_not_called()

    def test_busy(self):
        self.guard.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            w.recover(EJECT)
        self.run.assert_not_called()

    def test_reconnected_under_lock(self):
        self.port.return_value = ACTIVE
        with self.assertRaises(RuntimeError):
            w.recover(EJECT)
        self.run.assert_not_called()

    def test_unconfirmed_no_repeat(self):
        self.port.return_value = EJECT
        with self.assertRaises(RuntimeError):
            w.recover(EJECT)
        self.run.assert_called_once()

    def test_no_forced_restart(self):
        self.port.return_value = EJECT
        self.run.side_effect = OSError()
        with self.assertRaises(OSError):
            w.recover(EJECT)
        self.run.assert_called_once()


class JobCompletion(unittest.TestCase):
    def test_lost_client_holds_locks_through_pending_job(self):
        events = []

        @contextlib.contextmanager
        def admission():
            events.append("locked")
            try:
                yield
            finally:
                events.append("released")

        responses = iter(
            [
                OSError(),
                "Job=12\nActiveState=active\nSubState=exited",
                "Job=\nActiveState=deactivating\nSubState=stop",
                "Job=\nActiveState=active\nSubState=exited",
            ]
        )

        def fake(*argv, **kwargs):
            if "try-restart" in argv:
                self.assertEqual(
                    argv,
                    (
                        "/usr/bin/systemctl",
                        "--job-mode=fail",
                        "try-restart",
                        "cloudstick-gadget.service",
                    ),
                )
                self.assertIsNone(kwargs["timeout"])
                events.append("restart")
                raise OSError()
            self.assertIn("show", argv)
            events.append("probe")
            v = next(responses)
            if isinstance(v, OSError):
                raise v
            return v

        with (
            patch.object(w, "run", side_effect=fake),
            patch.object(w, "admission", admission),
            patch.object(w, "read_port", return_value=EJECT),
            patch.object(w.time, "sleep"),
            patch("builtins.print"),
            self.assertRaises(OSError),
        ):
            w.recover(EJECT)
        self.assertEqual(events, ["locked", "restart", *(["probe"] * 4), "released"])

    def test_terminal_failure_is_not_success(self):
        with (
            patch.object(
                w,
                "run",
                side_effect=[
                    w.subprocess.CalledProcessError(1, "systemctl"),
                    "Job=\nActiveState=failed\nSubState=failed",
                ],
            ) as run,
            self.assertRaises(w.subprocess.CalledProcessError),
        ):
            w.restart_gadget()
        self.assertEqual(run.call_count, 2)


class Guards(unittest.TestCase):
    def test_release_matches(self):
        payload = Path(__file__).resolve().parents[2] / "installer/payload"
        for path, expected in w.PINS.items():
            self.assertEqual(
                hashlib.sha256(
                    (((payload.parent / "guardian-r3/payload") if path in (w.RADIO, w.STAGE) else payload)
                     / path.relative_to("/")).read_bytes()
                ).hexdigest(),
                expected,
            )

    def test_mount_checks(self):
        for raw, backing in [
            ("/dev/loop0 vfat rw", "/piusb.img"),
            ("/dev/loop0 ext4 ro", "/piusb.img"),
            ("/dev/loop0 vfat ro", "/wrong"),
            ("/dev/sda vfat ro", "/piusb.img"),
        ]:
            with (
                patch.object(w, "trusted"),
                patch.object(w, "run", side_effect=[raw, backing]),
                self.assertRaises(RuntimeError),
            ):
                w.check_mount()

    def test_locks_and_identity(self):
        storage = Mock()
        check = Mock()
        storage.existing_locks.return_value = contextlib.nullcontext(check)
        stage = {
            "shared_operation": contextlib.nullcontext,
            "load_deps": lambda: (storage, None),
        }
        with (
            patch.object(w, "check_unit"),
            patch.object(w.runpy, "run_path", return_value=stage),
            patch.object(w, "check_mount", side_effect=[1, 2]),
            self.assertRaises(RuntimeError),
            w.admission(),
        ):
            pass
        self.assertEqual(check.call_count, 2)


class Handoff(unittest.TestCase):
    def test_recovery_waits_for_this_ejection_only(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        capture = root / 'backup'
        self.enterContext(patch.object(w, 'BACKUP_UNIT', root / 'installed'))
        guard = w.CaptureWindow()
        with patch.object(w, 'CAPTURE', capture), patch.object(w, 'RUN', root):
            guard.observe(EJECT)
            self.assertTrue(guard.ready())  # no running Filen service
            w.BACKUP_UNIT.touch()
            self.assertFalse(guard.ready())  # installed but stopped
            capture.mkdir()
            self.assertFalse(guard.ready())
            ticket = (root / 'handoff').read_text()
            (capture / 'captured').symlink_to(ticket)
            self.assertTrue(guard.ready())
            guard.observe(ACTIVE)
            guard.observe(EJECT)
            self.assertFalse(guard.ready())
            self.assertNotEqual((root / 'handoff').read_text(), ticket)

    def test_reload_excluded_by_scan(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.object(w, 'RUN', root), (root / 'handoff').open('w') as handle:
            w.fcntl.flock(handle, w.fcntl.LOCK_SH)
            with self.assertRaises(BlockingIOError), w.capture_lock():
                self.fail("reload allowed while worker held release")


class RecoveryRetry(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(w, "RUN", root))
        self.enterContext(patch.object(w, "CAPTURE", root / "no-backup"))
        self.enterContext(patch.object(w, "BACKUP_UNIT", root / "absent"))
        self.enterContext(patch.object(w, "admission", w.capture_lock))
        self.port = self.enterContext(patch.object(w, "read_port", side_effect=[EJECT, READY]))
        self.restart = self.enterContext(patch.object(w, "restart_gadget"))
        self.watcher = w.RecoveryWatch()
        self.watcher.observe(ACTIVE, 0)
        self.watcher.observe(EJECT, 0.5)
        self.handoff = self.enterContext((root / "handoff").open())
        w.fcntl.flock(self.handoff, w.fcntl.LOCK_SH)
        self.now = 0.5

    def sample(self, count, reading=EJECT):
        for _ in range(count):
            self.now += 0.5
            status = self.watcher.observe(reading, self.now)
        return status

    def test_busy_then_available(self):
        self.assertEqual(self.sample(6), "recovery-waiting")
        self.restart.assert_not_called()
        self.handoff.close()
        self.assertEqual(self.sample(6), "recovered")
        self.sample(20)
        self.restart.assert_called_once()

    def test_busy_again_no_repeated_attempts(self):
        self.assertEqual(self.sample(12), "recovery-unconfirmed")
        self.handoff.close()
        self.assertEqual(self.sample(24), "recovery-unconfirmed")
        self.restart.assert_not_called()

    def test_new_frame_expires_retry(self):
        self.sample(6)
        self.handoff.close()
        self.assertEqual(self.sample(12, replace(EJECT, frame=43)), "recovery-unconfirmed")
        self.restart.assert_not_called()

    def test_replaced_ticket(self):
        self.sample(6)
        self.handoff.close()
        (w.RUN / "handoff").write_text("different")
        self.assertEqual(self.sample(12), "recovery-unconfirmed")
        self.restart.assert_not_called()

    def test_unknown_after_dispatch_never_repeated(self):
        self.handoff.close()
        self.restart.side_effect = BlockingIOError
        self.assertEqual(self.sample(20), "recovery-unconfirmed")
        self.restart.assert_called_once()
        self.assertEqual(self.sample(1, ACTIVE), "configured")

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import radio_recovery as radio
from storage_build import STORE, guarded_storage


class Radio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.actions = []

    def tick(
        self, t, device="mmc1:0001:1", boot="a", stamp=None, enabled=True, safe=True
    ):
        with patch.object(radio.time, "monotonic", return_value=t):
            return radio.evaluate(
                self.root,
                boot,
                t,
                device,
                t * 1000000 if stamp is None else stamp,
                enabled,
                lambda *_: safe,
                lambda action, _: self.actions.append(action),
            )

    def series(self, start=300, **kwargs):
        for n in range(start, start + 301, 60):
            self.tick(n, **kwargs)

    def test_repeated_fault_and_reboot_latch(self):
        self.series()
        self.assertEqual(self.actions, ["reset"])
        self.series(660)
        self.series(1020)
        self.series(boot="b")
        self.assertEqual(self.actions, ["reset", "reboot"])

    def test_no_fault_no_action(self):
        self.series(stamp=0)
        self.series(660, stamp=0)
        self.assertFalse(self.actions)

    def test_duplicate_fault(self):
        self.series(stamp=300000000)
        self.assertFalse(self.actions)

    def test_gaps_and_reconnect(self):
        for t in (300, 360, 420, 610, 670):
            self.tick(t)
        self.tick(730, device="")
        self.tick(790)
        self.assertFalse(self.actions)

    def test_reboot_requires_new_failures(self):
        self.series()
        self.series(660, stamp=600000000)
        self.tick(1020, device="")
        self.tick(1080)
        self.assertEqual(self.actions, ["reset"])

    def test_inhibited(self):
        self.series(safe=False)
        self.assertFalse(self.actions)
        self.tick(660)
        self.series(720, enabled=False)
        self.series(1080, safe=False)
        self.assertEqual(self.actions, ["reset"])

    def test_reset_latch_survives_manual_boot(self):
        self.series()
        self.series(boot="b")
        self.assertEqual(self.actions, ["reset"])

    def test_no_action_if_write_fails(self):
        for t in range(300, 600, 60):
            self.tick(t)
        with (
            patch.object(radio, "durable", side_effect=[None, OSError]),
            self.assertRaises(OSError),
        ):
            self.tick(600)
        self.assertFalse(self.actions)

    def test_fault_filter(self):
        def event(msg):
            return json.dumps({"MESSAGE": msg, "__MONOTONIC_TIMESTAMP": "300000000"})

        self.assertFalse(radio.latest_fault(event("wlan0 link down"), 350))
        log = event("brcmfmac: brcmf_sdio_bus_rxctl: resumed on timeout")
        self.assertTrue(radio.latest_fault(log, 350))
        self.assertFalse(radio.latest_fault(log, 501))

    def test_interrupted_unbind_rebind(self):
        dev = "mmc1:0001:1"
        bus = self.root / "bus"
        (bus / dev).mkdir(parents=True)
        driver = self.root / "driver"
        driver.mkdir()
        link = bus / dev / "driver"
        link.symlink_to(driver)
        writes = []

        def write(path, name):
            writes.append((path.name, name))
            if path.name == "unbind":
                link.unlink()
                raise OSError
            link.symlink_to(driver)

        with (
            patch.object(radio, "target", return_value=dev),
            patch.object(radio, "BUS", bus),
            patch.object(radio, "DRIVER", driver),
            patch.object(Path, "write_text", write),
            self.assertRaises(OSError),
        ):
            radio.reset(self.root, dev)
        self.assertEqual(writes, [("unbind", dev), ("bind", dev)])
        self.assertFalse((self.root / "pending").exists())

    def test_bad_pending(self):
        radio.durable(self.root / "pending", {"device": "../../other"})
        with self.assertRaises(ValueError):
            radio.restore(self.root)

    def test_storage_gates(self):
        with (
            patch.object(Path, "glob", return_value=[self.root / "usb"]),
            patch.object(radio, "image_matches", return_value=True),
            patch.object(radio, "inactive", return_value=True) as idle,
        ):
            (self.root / "usb").write_text("configured")
            self.assertFalse(radio.safe("reset"))
            (self.root / "usb").write_text("not attached")
            self.assertTrue(radio.safe("reset"))
            idle.side_effect = lambda u: "filen" not in u
            self.assertFalse(radio.safe("reboot"))
            with patch.object(radio, "image_matches", return_value=False):
                self.assertFalse(radio.safe("reset"))

    def test_healthy_ticks_do_not_write(self):
        with patch.object(radio, "durable") as write:
            self.series(device="")
            write.assert_not_called()

    def test_different_outage_cannot_reboot(self):
        self.series()
        self.tick(660, device="")
        self.series(720)
        self.assertEqual(self.actions, ["reset"])

    def test_corrupt_state_stops(self):
        radio.durable(self.root / "state", {"reset": True})
        with self.assertRaises(ValueError):
            self.tick(660)
        self.assertFalse(self.actions)

    def test_pending_from_another_boot(self):
        radio.durable(self.root / "pending", {"device": "mmc1:0001:1", "boot": "old"})
        with self.assertRaises(ValueError):
            radio.restore(self.root)

    def test_recheck_blocks_wrong_device(self):
        with (
            patch.object(radio, "target", return_value="mmc2:0001:1"),
            self.assertRaises(ValueError),
        ):
            radio.reset(self.root, "mmc1:0001:1")
        self.assertFalse((self.root / "pending").exists())

    def test_failed_reset_never_reboots(self):
        for t in range(300, 600, 60):
            self.tick(t)
        with self.assertRaises(OSError):
            radio.evaluate(
                self.root,
                "a",
                600,
                "mmc1:0001:1",
                600000000,
                True,
                lambda *_: True,
                lambda *_: (_ for _ in ()).throw(OSError()),
            )
        self.series(660)
        self.series(1020)
        self.assertFalse(self.actions)
        self.assertNotIn("verified", radio.read(self.root / "state"))

    def test_old_unverified_record_never_reboots(self):
        radio.durable(
            self.root / "state",
            {
                "reset": True,
                "boot": "a",
                "device": "mmc1:0001:1",
                "last": 300,
                "floor": 0,
            },
        )
        self.series(360)
        self.assertFalse(self.actions)

    def test_failed_restore_has_bounded_durable_attempts(self):
        pending = self.root / "pending"
        radio.durable(
            pending, {"device": "mmc1:0001:1", "boot": radio.boot_id(), "attempts": 0}
        )
        with (
            patch.object(radio, "BUS", self.root),
            patch.object(Path, "write_text", side_effect=OSError) as write,
        ):
            for _ in range(2):
                with self.assertRaises(OSError):
                    radio.restore(self.root)
            with self.assertRaises(RuntimeError):
                radio.restore(self.root)
            self.assertEqual(write.call_count, 2)
            self.assertEqual(radio.read(pending)["attempts"], 2)

    def test_pending_obeys_opt_in_and_locks(self):
        radio.durable(self.root / "pending", {"device": "mmc1:0001:1"})
        with (
            patch.object(radio, "ROOT", self.root),
            patch.object(radio.os, "geteuid", return_value=0),
            patch.object(radio, "exclusive"),
            patch.object(radio, "restore") as restore,
            patch.object(radio, "admission", side_effect=BlockingIOError) as lock,
            patch.dict(radio.os.environ, GUARDIAN_DRIVER_RESET="no"),
            patch.object(
                Path,
                "stat",
                return_value=type("Info", (), {"st_uid": 0, "st_mode": 0o700}),
            ),
            patch.object(Path, "resolve", return_value=self.root),
        ):
            radio.main()
            lock.assert_not_called()
            radio.os.environ["GUARDIAN_DRIVER_RESET"] = "yes"
            with self.assertRaises(BlockingIOError):
                radio.main()
            restore.assert_not_called()

    def test_mount_identity(self):
        info = type(
            "Stat",
            (),
            {
                "st_mode": 0o100600,
                "st_uid": 0,
                "st_nlink": 1,
                "st_dev": 1,
                "st_ino": 15,
            },
        )
        with patch.object(Path, "lstat", return_value=info):
            for loop, expected in [
                ("0:1 15 1 0 0", True),
                ("0:1 16 1 0 0", False),
                ("0:1 15 0 0 0", False),
                ("0:1 15 1 1 0", False),
            ]:
                with patch.object(
                    radio, "command", side_effect=["/dev/loop1 / ro,noatime", loop]
                ):
                    self.assertEqual(radio.image_matches(), expected)

    def test_unfinished_storage_blocks(self):
        coordinator = self.root / "coordinator.py"
        coordinator.write_bytes(guarded_storage()[STORE + "coordinator.py"])
        with (
            patch.object(radio, "COORDINATOR", coordinator),
            patch.object(radio, "image_matches", return_value=True),
            patch.object(radio, "TRANSACTIONS", self.root),
        ):
            self.assertTrue(radio.storage_idle())
            for state in ["SWITCH_INTENT", "FAILED", "INVALID", "OFFLINE"]:
                radio.durable(self.root / "transaction.json", {"state": state})
                with self.assertRaises(RuntimeError):
                    radio.storage_idle()
            radio.durable(self.root / "transaction.json", {"state": "COMPLETED"})
            self.assertTrue(radio.storage_idle())

    def test_gate_refuses_missing_or_busy_participant(self):
        props = f"NeedDaemonReload=no\nLoadState=loaded\nExecCondition={radio.CONDITION}\nDropInPaths=/etc/systemd/system/test.service.d/90-radio.conf\nActiveState="
        with (
            patch.object(radio, "PARTICIPANTS", ("test",)),
            patch.object(radio, "effective_guard", return_value=True) as guard,
            patch.object(Path, "read_text", return_value=radio.DROPIN),
        ):
            for state in ("active", "activating", "deactivating", "inactive"):
                with patch.object(radio, "command", return_value=props + state):
                    self.assertEqual(radio.services_guarded(), state == "inactive")
            guard.return_value = False
            with patch.object(
                radio,
                "command",
                return_value=props.replace(radio.CONDITION, "") + "inactive",
            ):
                self.assertFalse(radio.services_guarded())

    def test_shutdown_fence_survives_uncertain_request(self):
        for error in (OSError(), radio.subprocess.TimeoutExpired("fixture", 7)):
            flag = self.root / type(error).__name__
            with (patch.object(radio, "SHUTDOWN", flag),
                  patch.object(radio, "boot_id", return_value="test"),
                  patch.object(radio.subprocess, "Popen") as launch,
                  self.assertRaises(type(error))):
                launch.return_value.wait.side_effect = error
                radio.reboot()
            self.assertTrue(flag.exists())
            launch.assert_called_once()

    def test_only_definite_non_launch_releases_own_marker(self):
        flag = self.root / "shutdown"
        with (patch.object(radio, "SHUTDOWN", flag),
              patch.object(radio, "boot_id", return_value="test"),
              patch.object(radio.subprocess, "Popen", side_effect=OSError) as launch):
            with self.assertRaises(radio.NotSubmitted):
                radio.reboot()
            self.assertFalse(flag.exists())
            flag.write_bytes(b'other request')
            with self.assertRaises(FileExistsError):
                radio.reboot()
            self.assertEqual(flag.read_bytes(), b'other request')
            launch.assert_called_once()
            flag.unlink()

            def replace(*args, **kwargs):
                flag.unlink()
                flag.write_bytes(b'replaced')
                raise OSError

            launch.side_effect = replace
            with self.assertRaises(OSError):
                radio.reboot()
            self.assertEqual(flag.read_bytes(), b'replaced')

    def test_effective_condition(self):
        args = radio.CONDITION.split()
        for path, argv, flags, ok in [
            (args[0], args, ["privileged"], True),
            (args[0], args, ["privileged", "ignore-failure"], False),
            (args[0], args, [], False),
            (args[0], args + ["extra"], ["privileged"], False),
            (args[0], [radio.CONDITION], ["privileged"], False),
            ("/usr/bin/echo", args, ["privileged"], False),
        ]:
            prop = {
                "type": "a(sasasttttuii)",
                "data": [[path, argv, flags, *([0] * 7)]],
            }
            with patch.object(radio, "command", return_value=json.dumps(prop)):
                self.assertEqual(radio.effective_guard("test-name.service"), ok)

    def test_overlay_pins(self):
        overlay = guarded_storage()
        self.assertEqual(
            {"/" + k: radio.hashlib.sha256(v).hexdigest() for k, v in overlay.items()},
            radio.GUARDED_FILES,
        )
        for manifest in (
            "backup-release-v1/backup_executor_pins.json",
            "restore-release-v1/pins.json",
        ):
            pins = json.loads(overlay[STORE + manifest])
            for k, v in pins.items():
                if STORE + k in overlay:
                    self.assertEqual(radio.GUARDED_FILES["/" + STORE + k], v)
        self.assertIn(
            radio.GUARDED_FILES["/" + STORE + "CloudStick_Storage_Stage04.py"].encode(),
            overlay[STORE + "CloudStick_Storage_Stage07.py"],
        )

    def test_missing_or_changed_guarded_file_blocks(self):
        f = self.root / "overlay"
        f.write_bytes(b"wrong")
        with patch.object(radio, "GUARDED_FILES", {str(f): "0" * 64}):
            self.assertFalse(radio.guarded_bundle())
            f.unlink()
            with self.assertRaises(FileNotFoundError):
                radio.guarded_bundle()

"""Use an extracted, verified fresh-card core and synthetic files only."""
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

CORE = os.getenv("CLOUDSTICK_TEST_CORE_TREE")


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, Path(CORE) / "payload/opt" / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(CORE, "Supply the verified, unpacked fresh-card core")
class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.reader = load("reader", "cloudstick-guardian/storage_manager.py")
        writer = self.writer = load("publisher", "cloudstick-storage/publish_backup_status.py")
        writer.ROOT = Path(self.enterContext(tempfile.TemporaryDirectory()))
        writer.TARGET = self.path = writer.ROOT / "backup-status.json"
        lstat = Path.lstat

        def owned(path):
            info = lstat(path)
            if path in (self.path, writer.ROOT):
                return SimpleNamespace(st_uid=0, st_mode=info.st_mode, st_size=info.st_size)
            return info

        self.enterContext(patch.object(Path, "lstat", owned))
        def reader_path(name):
            return self.path if name.endswith("/backup-status.json") else Path(name)

        self.enterContext(patch.object(self.reader, "Path", side_effect=reader_path))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.run_unit = self.enterContext(patch.object(self.reader, "run"))
        self.unit()
        self.rows = self.enterContext(patch.object(writer, "load_catalog", return_value=[
            {"status": "not_checked", "archive_bytes": 15, "id": "private-name"},
            {"status": "invalid", "archive_bytes": 8, "error": "private-error"},
        ]))
        writer.publish()
        self.initial = self.path.read_bytes()

    def unit(self, state="inactive", result="success"):
        self.run_unit.return_value = (0, f"LoadState=loaded\nActiveState={state}\nResult={result}")

    def check(self, state, saved=True):
        data = self.reader.backup_status()
        self.assertEqual(data["refresh_state"], state)
        self.assertIs(data["has_snapshot"], saved)
        self.assertIs(data["available"], state == "current")
        self.assertFalse(data["restore_enabled"])
        if saved:
            self.assertTrue(data["snapshot_only"])
        return data

    def test_complete_summary_without_private_names(self):
        data = self.check("current")
        self.assertEqual(data["compressed_backups"], 2)
        self.assertEqual(data["valid_inventory_entries"], 1)
        self.assertEqual(data["invalid_entries"], 1)
        self.assertEqual(data["archive_bytes"], 23)
        self.assertNotIn(b"private-", self.initial)
        timing = json.loads(self.initial)
        self.assertGreater(timing["catalog_start_monotonic_us"], 0)
        self.assertGreaterEqual(timing["catalog_ms"], 0)

    def test_refresh_failure_preserves_prior_list_then_recovers(self):
        for error in (TimeoutError, OSError):
            self.rows.side_effect = error
            with self.assertRaises(error):
                self.writer.publish()
            self.assertEqual(self.path.read_bytes(), self.initial)
        self.unit("failed", "timeout")
        self.check("failed")
        self.unit("activating")
        self.check("refreshing")
        self.rows.side_effect = None
        self.rows.return_value = []
        self.writer.publish()
        self.unit()
        self.assertEqual(self.check("current")["compressed_backups"], 0)

    def test_replace_failure_does_not_truncate_the_list(self):
        with patch.object(os, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.writer.publish()
        self.assertEqual(self.path.read_bytes(), self.initial)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_unknown_or_failed_job_never_confirms_freshness(self):
        for reply in [(1, ""), (0, "LoadState=not-found"), (0, "LoadState=loaded\nActiveState=inactive")]:
            self.run_unit.return_value = reply
            self.check("unknown")
        self.unit("inactive", "timeout")
        self.check("failed")
        self.path.unlink()
        self.check("failed", saved=False)
        self.unit()
        self.check("unavailable", saved=False)

    def test_previous_boot_never_looks_current(self):
        data = json.loads(self.initial)
        self.assertNotIn('boot_id', self.check('current'))
        self.unit("failed", "timeout")
        self.check("failed")
        self.unit()
        for boot in ("previous-boot", None):
            data['boot_id'] = boot
            self.path.write_text(json.dumps(data))
            before = self.path.read_bytes()
            self.assertEqual(self.check("previous")["compressed_backups"], 2)
            self.assertEqual(self.path.read_bytes(), before)
        self.writer.publish()
        self.check("current")

    def test_clock_cannot_make_stale_data_current(self):
        checked = json.loads(self.initial)['checked_boottime']
        for when in (checked - 1, checked + 421):
            with patch.object(self.reader.time, "clock_gettime", return_value=when):
                self.check("stale")
        with patch.object(self.reader.time, "clock_gettime", side_effect=OSError):
            self.check("unknown")
        self.assertEqual(self.path.read_bytes(), self.initial)

    def test_old_or_future_snapshot(self):
        for seconds in (-3 * 86400, -421, 30):
            changed = datetime.now(UTC) + timedelta(seconds=seconds)
            self.path.write_text(json.dumps(dict(json.loads(self.initial), updated_at=changed.isoformat())))
            self.check("stale")
        self.unit("failed", "timeout")
        self.check("failed")

    def test_invalid_snapshot_never_shows_totals(self):
        for item in [[], None, {}, {"updated_at": "2026-12-27T16:00:00"}, {"archive_bytes": -1},
                     {"invalid_entries": True}, {"updated_at": None}, {"updated_at": "invalid"}]:
            if isinstance(item, dict) and item:
                item = dict(json.loads(self.initial), **item)
            self.path.write_text(json.dumps(item))
            self.assertNotIn("compressed_backups", self.check("unavailable", saved=False))
        self.path.write_bytes(self.initial)
        self.path.chmod(self.path.stat().st_mode | 0o020)
        self.check("unavailable", saved=False)
        copy = self.path.rename(self.path.with_name("copy"))
        self.path.symlink_to(copy)
        self.check("unavailable", saved=False)

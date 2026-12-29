"""Exercise a failed setup write on temporary files with no real unit operations."""
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch


def verify(first):
    test = TestCase()
    for retain in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            tree = first.Tree(tmp, lambda: None, owner=os.getuid())
            try:
                first.claim_once(tree, "fixture")
                status = first.FirstbootStatus(tree)
                for stage in first.STATUS_STAGES[:-1]:
                    status.publish(stage)
                plan = {"schema": 3, "release": first.FRESH_RELEASE,
                        "helper": {"release": {"version": "fixture"}}}
                marker = base / first.FIRSTBOOT_STATUS / "setup-complete"
                pending = base / first.GUARDIAN_PENDING
                sync = os.fsync

                def failure(fd, marker=marker, sync=sync):
                    if marker.is_dir() and os.path.samestat(os.fstat(fd), marker.parent.stat()):
                        raise OSError("synthetic directory write failure")
                    sync(fd)

                with (patch.object(first, "unit_control") as unit,
                      patch.object(first, "check_guardian", return_value=("disabled", "inactive"))):
                    unit.return_value.side_effect = lambda *args: {
                        "is-enabled": "enabled", "is-active": "active"
                    }.get(args[0], "")
                    with patch.object(os, "fsync", side_effect=failure):
                        with (test.assertRaises(first.SetupSyncPending),
                              first.guardian_startup(tree, plan), first.ssh_startup(tree, plan, False)):
                            first.finish_setup(tree, plan, "fixture", status)
                        with test.assertRaises(OSError):
                            first.reconcile_guardian(tree)
                        test.assertTrue(pending.exists())
                        unit.return_value.assert_not_called()
                    if not retain:
                        marker.rmdir()
                    first.reconcile_guardian(tree)
                    first.reconcile_guardian(tree)
                    test.assertFalse(pending.exists())
                    starts = [c for c in unit.return_value.call_args_list if c.args[0] == "start"]
                    test.assertEqual(len(starts), int(retain))
                    test.assertTrue((base / first.STATE / "FIRSTBOOT_CLAIMED.json").exists())
            finally:
                tree.close()


if __name__ == "__main__":
    import sd_firstboot
    verify(sd_firstboot)
    print("SETUP_WRITE_GUARD_PASS")

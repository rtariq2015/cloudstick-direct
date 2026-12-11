"""One-use claim and portable-identity checks only; no actual Pi runner."""
import copy
import json
import os
import ast
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import sd_firstboot as first
from sd_install import STATE
from sd_target import SDRejected, Tree, targets
from test_sd_target import metadata


class CompletionTests(unittest.TestCase):
    def test_claim_survives_failure_and_prevents_reboot_retry(self):
        with tempfile.TemporaryDirectory() as td:
            tree = Tree(td, lambda: None)
            self.addCleanup(tree.close)
            first.claim_once(tree, "a"*64)
            record = json.loads((Path(td)/STATE/"FIRSTBOOT_CLAIMED.json").read_bytes())
            self.assertFalse(record["automatic_retry"])
            with self.assertRaises(FileExistsError):
                first.claim_once(tree, "a"*64)
            self.assertEqual(record["plan_digest"], "a"*64)

    def pi_metadata(self):
        data = metadata()
        target, = targets(data)
        data["mountinfo"] = data["mountinfo"][1:]
        for row in data["mountinfo"]:
            row["target"] = "/" if row["dev"] == "8:18" else "/boot/firmware"
        data["blockdevices"][1].update(tran="mmc", serial="Pi-MMC-identifier", wwn="different-controller")
        return target, data

    def test_same_disk_and_partition_identity_can_match_after_transfer(self):
        target, data = self.pi_metadata()
        first.portable_binding(target, data)
        # Device paths and major/minor are boot-local; stable identity persists.
        for node in data["blockdevices"][1]["children"]:
            old = node["name"]
            node["name"] = old.replace("/dev/card", "/dev/mmcblk0p")
            for row in data["mountinfo"]:
                if row["source"] == old:
                    row["source"] = node["name"]
        first.portable_binding(target, data)

    def test_reader_serial_is_not_required_as_mmc_card_identity(self):
        target, data = self.pi_metadata()
        data["blockdevices"][1]["serial"] = "different-Pi-card-CID"
        first.portable_binding(target, data)

    def test_foreign_root_partition_replaced_image_mapping_and_alias_stop(self):
        for change in (lambda d: d["blockdevices"][1]["children"][1].update(uuid="foreign"),
                       lambda d: d["blockdevices"][1]["children"][0].update(partuuid="foreign"),
                       lambda d: d["blockdevices"][1]["children"][1].update(start=8192),
                       lambda d: d["blockdevices"][1]["children"][0].update(pkname="/dev/foreign"),
                       lambda d: d["blockdevices"][1].update(size=123),
                       lambda d: d["blockdevices"][1].update(tran="usb"),
                       lambda d: d["blockdevices"][1]["children"][0].update(size=123),
                       lambda d: d["mountinfo"].append({**d["mountinfo"][1], "target": "/alias"}),
                       lambda d: d["mountinfo"].append({**d["mountinfo"][0], "target": "/boot-alias"})):
            target, data = self.pi_metadata()
            change(data)
            with self.assertRaises(SDRejected):
                first.portable_binding(target, data)

    def test_runner_rejects_workspace_before_any_pi_probe_or_effect(self):
        with patch.object(first, "collect_metadata", side_effect=AssertionError("probe forbidden")), \
             patch.object(first, "required_dependencies", side_effect=AssertionError("effect forbidden")):
            with self.assertRaises(SDRejected):
                first.run()

    def test_native_workspace_rejects_before_probe(self):
        with patch.object(first, "collect_metadata", side_effect=AssertionError("live probe")):
            with self.assertRaises(SDRejected): first.run()

    def test_image_native_receipt_binds_current_root_and_held_inode(self):
        with tempfile.TemporaryDirectory() as td:
            tree = Tree(td, lambda: None); self.addCleanup(tree.close)
            tree.new("piusb.img", b"synthetic")
            path = Path(td)/"piusb.img"; info = path.stat()
            receipt = {"image": {"inode": info.st_ino, "size": first.CAPACITY, "fat": {"synthetic": True}}}
            fd = first.open_bound_image(tree, receipt)
            self.addCleanup(os.close, fd)
            meta = SimpleNamespace(st_dev=info.st_dev, st_mode=stat.S_IFREG|0o600, st_uid=0,
                                   st_nlink=1, st_size=first.CAPACITY, st_ino=info.st_ino)
            first.verify_image_metadata(meta, receipt, {"image_identity": {"synthetic": True}},
                                        {"synthetic": True}, tree.identity[0])
            with self.assertRaises(SDRejected):
                first.verify_image_metadata(meta, receipt, {"image_identity": {"synthetic": True}},
                                            {"synthetic": True}, tree.identity[0]+1)
            path.rename(Path(td)/"old"); path.write_bytes(b"replacement")
            with self.assertRaises(SDRejected): first.recheck_image(tree, fd)

    def test_bootstrap_untrusted_imports_never_execute(self):
        # Run isolated production entry from workspace with a sentinel sibling.
        with tempfile.TemporaryDirectory() as td:
            path = Path(td); (path/"sd_firstboot.py").write_bytes(Path(first.__file__).read_bytes())
            (path/"sd_install.py").write_text("raise AssertionError('SIBLING IMPORTED')")
            result = subprocess.run([sys.executable, "-I", "-B", str(path/"sd_firstboot.py")],
                                    capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(b"SIBLING IMPORTED", result.stderr)

    def test_stage_interruption_checkpoints_and_postconditions_are_real(self):
        import local_install
        from recovery import load_checkpoint
        for boundary in ("dependencies", "tailscale", "prepare", "commission"):
            with tempfile.TemporaryDirectory() as td:
                Path(td).chmod(0o700)
                calls = []
                def step(name):
                    calls.append(name)
                    if name == boundary: raise RuntimeError("interruption")
                with self.assertRaises(RuntimeError):
                    local_install.run_checkpointed_sequence(Path(td), "QA",
                        lambda: step("dependencies"), lambda: step("tailscale"),
                        lambda folder: step("prepare"), lambda: step("commission"),
                        postconditions={n: lambda: None for n in ("dependencies", "tailscale", "prepare", "commission")})
                self.assertEqual(load_checkpoint(Path(td))["state"], "FAILED")
                self.assertEqual(load_checkpoint(Path(td))["stage"], boundary)
                with self.assertRaises(local_install.LocalInstallBlocked):
                    local_install.run_checkpointed_sequence(Path(td), "QA", *([lambda *a: None]*4))
        with tempfile.TemporaryDirectory() as td:
            Path(td).chmod(0o700)
            def failed_postcondition(): raise RuntimeError("actual postcondition failed")
            with self.assertRaises(RuntimeError):
                local_install.run_checkpointed_sequence(Path(td), "QA", *([lambda *a: None]*4),
                    postconditions={n: failed_postcondition for n in ("dependencies", "tailscale", "prepare", "commission")})
            self.assertEqual(load_checkpoint(Path(td))["state"], "FAILED")

    def test_legacy_physical_console_remains_before_shared_effects(self):
        import runpy
        import sd_install
        provision = runpy.run_path(str(sd_install.BASE / "provision.py"))
        effects = provision["commission"].__globals__
        with patch.dict(effects, {"physical_console": lambda: (_ for _ in ()).throw(RuntimeError("console required"))}), \
             patch.object(os, "geteuid", return_value=0), \
             patch.object(Path, "read_bytes", return_value=b"Raspberry Pi Zero 2 W"), \
             patch.dict(effects, {"_commission_effects": lambda *a: self.fail("effects reached")}):
            with self.assertRaisesRegex(RuntimeError, "console required"):
                provision["commission"]({})

    def test_bootstrap_inventory_mutation_rejected_before_sibling_import(self):
        import sd_install
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            for name in first.FIXED_FILES: (base/name).write_text("raise AssertionError('imported')")
            admission = {"schema": 1, "files": {n: {"mode": 0o644, "sha256": sd_install.sha((base/n).read_bytes())} for n in first.FIXED_FILES}}
            (base/"admission.json").write_text(json.dumps(admission))
            for path in base.iterdir(): path.chmod(0o644)
            original = Path.lstat
            def trusted_owner(path, *args, **kwargs):
                info = original(path, *args, **kwargs)
                attrs = {n: getattr(info, n) for n in dir(info) if n.startswith("st_")}
                attrs.update(st_uid=0, st_mode=info.st_mode & ~0o022)
                return SimpleNamespace(**attrs)
            original_fstat = os.fstat
            def root_file(fd):
                info = original_fstat(fd)
                attrs = {n: getattr(info, n) for n in dir(info) if n.startswith("st_")}
                attrs.update(st_uid=0, st_gid=0)
                return SimpleNamespace(**attrs)
            with patch.object(Path, "lstat", trusted_owner), patch.object(os, "fstat", root_file):
                first.preimport_trust(base)
                (base/"sd_provision.py").write_text("changed")
                with self.assertRaises(RuntimeError): first.preimport_trust(base)

    def test_boot_dependency_hooks_and_retained_tailscale_stop_before_subprocess(self):
        from sd_install import dpkg_trust, apt_trust
        from test_sd_install import fixture
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as bd:
            root, boot = Tree(td, lambda: None), Tree(bd, lambda: None)
            self.addCleanup(root.close)
            self.addCleanup(boot.close)
            target, = targets(metadata())
            fixture(root, boot, target)
            plan = {"snapshot": {"apt_trust": apt_trust(root), "dpkg_trust": dpkg_trust(root),
                                 "missing_packages": ["tailscale"]}}
            report = {"missing_packages": ["tailscale"], "debian_packages": [], "tailscale_setup_required": True}
            root.new("etc/dpkg/dpkg.cfg", b"pre-invoke=anything\n")
            with patch.object(first.subprocess, "run", side_effect=AssertionError("subprocess forbidden")), \
                 patch("tailscale_package.retrieve_package", side_effect=AssertionError("retrieval forbidden")), \
                 patch("dependencies.inspect_dependencies", return_value=report):
                with self.assertRaises(SDRejected):
                    first.required_dependencies(plan, root)
            (Path(td)/"etc/dpkg/dpkg.cfg").unlink()
            for name in ("var/lib/tailscale", "etc/default/tailscaled", "etc/tailscale"):
                root.new(name, b"synthetic retained authentication marker")
                # The EXISTING guard sees only the synthetic retained path.
                import tailscale_install
                real_exists = os.path.lexists
                def exists(path):
                    return real_exists(Path(td)/str(path).lstrip("/"))
                with patch.object(first.subprocess, "run", side_effect=AssertionError("subprocess forbidden")), \
                     patch("tailscale_package.retrieve_package", side_effect=AssertionError("retrieval forbidden")), \
                     patch("dependencies.inspect_dependencies", return_value=report), \
                     patch.object(tailscale_install.shutil, "which", return_value=None), \
                     patch.object(tailscale_install.os.path, "lexists", side_effect=exists):
                    with self.assertRaises(SDRejected):
                        first.required_dependencies(plan, root)
                self.assertEqual((Path(td)/name).read_bytes(), b"synthetic retained authentication marker")
                (Path(td)/name).unlink()
            self.assertFalse((Path(td)/STATE/"apt.conf").exists())



if __name__ == "__main__": unittest.main()

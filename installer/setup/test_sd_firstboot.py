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
from sd_install import FIRSTBOOT_STATUS, STATE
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

    def test_atomic_firstboot_status_preserves_recovery_and_refuses_replacement(self):
        with tempfile.TemporaryDirectory() as td:
            tree = Tree(td, lambda: None)
            try:
                status = first.FirstbootStatus(tree)
                path = Path(td) / FIRSTBOOT_STATUS / "status.json"
                with self.assertRaises(SDRejected):
                    status.publish("completed")
                status.publish("packages")
                self.assertEqual(json.loads(path.read_bytes()),
                                 {"schema": 1, "phase": "packages", "boot": status.boot_id})
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
                status.publish("commissioning")
                status.publish("recovery-required")
                self.assertEqual(json.loads(path.read_bytes())["phase"], "recovery-required")
                self.assertFalse(path.with_suffix(".json.pending").exists())
                with self.assertRaises(SDRejected):
                    status.publish("account-runtime")
                with self.assertRaises(FileExistsError):
                    first.FirstbootStatus(tree)
            finally:
                tree.close()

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
            receipt = {"image": {"inode": info.st_ino, "size": first.capacity_bytes({}), "fat": {"synthetic": True}}}
            fd = first.open_bound_image(tree, receipt)
            self.addCleanup(os.close, fd)
            meta = SimpleNamespace(st_dev=info.st_dev, st_mode=stat.S_IFREG|0o600, st_uid=0,
                                   st_nlink=1, st_size=first.capacity_bytes({}), st_ino=info.st_ino)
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


class NativePreclaimTests(unittest.TestCase):
    def prepared(self, reuse=False):
        from test_sd_install import NativeStagingTests
        case = NativeStagingTests("test_offline_only_stages_and_preserves_os_product_image")
        case.setUp()
        (case.path / "root/run").mkdir(exist_ok=True)
        self.addCleanup(case.doCleanups)
        if reuse:
            case.candidate_fixture()
        plan = case.plan()
        result = __import__("sd_install").apply_transaction(plan, case.product, case.root, case.boot)
        self.assertEqual(result["status"], "SD_OFFLINE_PREPARED")
        return case, plan

    def invoke(self, case):
        # Only platform/root/metadata/effects are simulated. Saved plan/receipt,
        # bootstrap bytes, target bindings, native guards and run ordering are real.
        from contextlib import ExitStack
        _target, data = CompletionTests().pi_metadata()
        real_read = case.root.read
        def owned(name, *args):
            raw, info = real_read(name, *args)
            attrs = {n: getattr(info, n) for n in dir(info) if n.startswith("st_")}
            attrs["st_gid"] = 0
            return raw, SimpleNamespace(**attrs)
        with ExitStack() as stack:
            for obj, attr, kw in (
                (first.os, "geteuid", {"return_value": 0}),
                (first.sys, "flags", {"new": SimpleNamespace(isolated=True)}),
                (first.platform, "machine", {"return_value": "aarch64"}),
                (first, "__file__", {"new": str(first.BOOTSTRAP_PATH / "sd_firstboot.py")}),
                (first, "preimport_trust", {}),
                (first.Path, "read_bytes", {"return_value": b"Raspberry Pi Zero 2 W"}),
                (first, "Tree", {"side_effect": [case.root, case.boot]}),
                (case.root, "close", {}), (case.boot, "close", {}),
                (case.root, "read", {"side_effect": owned}),
                (first, "collect_metadata", {"return_value": data}),
                (first, "native_detached", {}),
            ):
                stack.enter_context(patch.object(obj, attr, **kw))
            effects = {}
            for name in ("package_ready", "required_dependencies", "prepare_filen"):
                effects[name] = stack.enter_context(patch.object(first, name,
                                    side_effect=AssertionError("effect boundary: " + name)))
            effects["provisioner_import"] = stack.enter_context(patch.object(first.runpy, "run_path",
                                                 side_effect=AssertionError("account/image stage import")))
            effects["subprocess"] = stack.enter_context(patch.object(first.subprocess, "run",
                                            side_effect=AssertionError("external effect")))
            try:
                result = first.run()
            except SDRejected as error:
                return error, effects
            return result, effects

    def test_changed_card_blocks_actual_entry_before_claim_and_all_effects(self):
        scenarios = ("collision", "space", "pre-invoke", "path-exclude", "symlink",
                     "python3", "openssh-client", "extra-stage-file", "nonmerged-unit",
                     "merged-unit", "boot-temp", "partial", "trigger",
                     "reuse-python3", "reuse-openssh-client")
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                case, plan = self.prepared(scenario.startswith("reuse-"))
                # Establish the receipt is valid before introducing the defect.
                original = case.root.read
                def owned(name, *args, original=original):
                    raw, info = original(name, *args)
                    attrs = {n: getattr(info, n) for n in dir(info) if n.startswith("st_")}
                    attrs["st_gid"] = 0
                    return raw, SimpleNamespace(**attrs)
                with patch.object(case.root, "read", side_effect=owned):
                    first.verify_saved(case.root, case.boot, first.BootstrapProduct(case.root), plan,
                                       json.loads(original(STATE + "/receipt.json")[0]))
                if scenario == "collision":
                    case.root.mkdir("opt/cloudstick", 0o755)
                elif scenario in ("pre-invoke", "path-exclude"):
                    case.root.new("root/.dpkg.cfg", (scenario + "=/forbidden\n").encode())
                elif scenario == "symlink":
                    case.root.mkdir("root", 0o700)
                    (case.path/"root/root/.dpkg.cfg").symlink_to("/nonexistent")
                elif scenario in ("python3", "openssh-client", "reuse-python3", "reuse-openssh-client"):
                    package = scenario.removeprefix("reuse-")
                    path = case.path/"root/var/lib/dpkg/status"
                    path.write_bytes(b"\n\n".join(p for p in path.read_bytes().split(b"\n\n")
                                     if ("Package: " + package + "\n").encode() not in p))
                elif scenario == "extra-stage-file":
                    case.root.new(STATE + "/unapproved.json", b"{}")
                elif scenario == "nonmerged-unit":
                    case.root.new("lib/systemd/system/cloudstick-foreign.service", b"synthetic")
                elif scenario == "merged-unit":
                    case.root.new("usr/lib/systemd/system/cloudstick-foreign.service", b"synthetic")
                    (case.path/"root/lib").symlink_to("usr/lib")
                elif scenario == "boot-temp":
                    case.boot.new("config.txt.cloudstick-new", b"synthetic")
                elif scenario in ("partial", "trigger"):
                    path = case.path/"root/var/lib/dpkg/status"
                    path.write_bytes(path.read_bytes() + (b"Package: other\nStatus: install ok unpacked\n\n"
                                     if scenario == "partial" else
                                     b"Package: other\nStatus: install ok installed\nTriggers-Pending: unsafe\n\n"))
                if scenario == "space":
                    with patch.object(os, "fstatvfs", return_value=SimpleNamespace(f_bavail=1, f_frsize=4096)):
                        result, effects = self.invoke(case)
                else:
                    result, effects = self.invoke(case)
                self.assertIsInstance(result, SDRejected)
                if scenario.removeprefix("reuse-") in ("python3", "openssh-client"):
                    self.assertIn("Candidate3 prerequisite not configured", str(result))
                self.assertFalse((case.path/"root/piusb.img").exists())
                self.assertFalse((case.path/"root/var/lib/cloudstick-provision").exists())
                from test_sd_install import originals
                for name in ("passwd", "group", "shadow", "gshadow"):
                    self.assertEqual((case.path/"root/etc"/name).read_bytes(), originals()[name])
                self.assertFalse((case.path/"root"/STATE/"FIRSTBOOT_CLAIMED.json").exists())
                for effect in effects.values():
                    effect.assert_not_called()
                case.doCleanups()

    def test_valid_absent_and_exact_reuse_reach_effect_only_after_claim(self):
        for reuse in (False, True):
            with self.subTest(reuse=reuse):
                case, _ = self.prepared(reuse)
                result, effects = self.invoke(case)
                self.assertEqual(result["status"], "SD_REVIEW_REQUIRED")
                self.assertTrue((case.path/"root"/STATE/"FIRSTBOOT_CLAIMED.json").exists())
                effects["package_ready"].assert_called_once()
                for name in ("required_dependencies", "prepare_filen", "subprocess", "provisioner_import"):
                    effects[name].assert_not_called()
                case.doCleanups()

    def test_root_config_rechecked_at_package_and_dependency_boundaries(self):
        from sd_install import native_package_guard
        for reuse in (False, True):
            case, plan = self.prepared(reuse)
            case.root.new("root/.dpkg.cfg", b"pre-invoke=/forbidden\n")
            with patch.object(first, "native_detached"), \
                 patch.object(first.subprocess, "run", side_effect=AssertionError("effect")):
                with self.assertRaises(SDRejected):
                    first.package_ready(case.root, plan)
                with self.assertRaises(SDRejected):
                    first.required_dependencies(plan, case.root)
                with self.assertRaises(SDRejected):
                    native_package_guard(case.root)
            case.doCleanups()

    def test_root_config_introduced_at_artifact_and_between_apt_effects_blocks(self):
        case, plan = self.prepared()
        def changed_artifact(*args):
            case.root.new("root/.dpkg.cfg", b"path-exclude=/usr/*\n")
            return b"unused"
        with patch.object(first, "native_detached"), \
             patch.object(first, "verify_artifact", side_effect=changed_artifact), \
             patch.object(first.subprocess, "run") as effect:
            with self.assertRaises(SDRejected):
                first.package_ready(case.root, plan)
            effect.assert_not_called()
        (case.path/"root/root/.dpkg.cfg").unlink()
        report = {"missing_packages": ["curl"], "debian_packages": ["curl"],
                  "tailscale_setup_required": False}
        def apt_effect(*args, **kwargs):
            case.root.new("root/.dpkg.cfg", b"pre-invoke=/forbidden\n")
        with patch("dependencies.inspect_dependencies", return_value=report), \
             patch.object(first.subprocess, "run", side_effect=apt_effect) as effect:
            with self.assertRaises(SDRejected):
                first.required_dependencies(plan, case.root)
            self.assertEqual(effect.call_count, 1)
            self.assertEqual(effect.call_args.args[0][0], "/usr/bin/apt-get")
            self.assertEqual(effect.call_args.args[0][-1], "update")



if __name__ == "__main__": unittest.main()


class PublicPairingTests(unittest.TestCase):
    def test_os_identity_is_copied_without_comment_and_never_overwritten(self):
        import base64
        from unittest.mock import Mock
        key = b'ssh-ed25519 ' + base64.b64encode(b'\0\0\0\x0bssh-ed25519\0\0\0\x20'+bytes(range(32)))
        root = Mock()
        root.read.return_value = (key + b' comment\n', None)
        with tempfile.TemporaryDirectory() as tmp:
            volume = Tree(tmp, lambda: None, fat=True)
            self.addCleanup(volume.close)
            self.assertTrue(first.publish_pairing(root, volume))
            self.assertEqual(volume.read('CloudStick-pairing.pub')[0], key + b'\n')
            with self.assertRaises(FileExistsError):
                first.publish_pairing(root, volume)
            root.read.assert_called_with('etc/ssh/ssh_host_ed25519_key.pub', 512)

    def test_no_substitute_when_os_key_missing(self):
        from unittest.mock import Mock
        root, boot = Mock(), Mock()
        root.read.side_effect = FileNotFoundError()
        self.assertFalse(first.publish_pairing(root, boot))
        boot.new.assert_not_called()


class InitialMountTests(unittest.TestCase):
    def commission(self, *, wrong_mount=False, failed_timer=False):
        from unittest.mock import Mock

        import sd_provision

        self.steps = []
        self.cleanup = Mock()
        timer = 'cloudstick-direct-refresh.timer'
        refresh = 'cloudstick-direct-refresh.service'

        def command(*args, **kwargs):
            self.steps.append(args)
            if args[0] in ('findmnt', 'losetup'):
                self.assertNotIn(('systemctl', 'start', timer), self.steps)
                if args[0] == 'findmnt':
                    return '/dev/loop0 vfat ro,noatime'
                return '/unknown.img' if wrong_mount else '/piusb.img'
            if failed_timer and args == ('systemctl', 'start', timer):
                raise OSError('injected timer failure')

        state = {
            'ROOT': Path('/'), 'START': (refresh, timer, 'cloudstick-backup-status.service'),
            'ENABLE': (timer,), 'command': command, 'http_status': lambda port: 401 if port == 8091 else 200,
            'journal': Mock(), 'need': self.assertTrue, 'detached': lambda: self.steps.append(('detached',))
        }
        with patch.object(sd_provision.subprocess, 'run', self.cleanup), patch('builtins.print'):
            sd_provision.commission_effects(state, {}, {})

    def test_first_mount_verified_before_automatic_remounts(self):
        self.commission()
        names = [v[-1] if v[:2] == ('systemctl', 'start') else v[0] for v in self.steps]
        self.assertLess(names.index('cloudstick-direct-refresh.service'), names.index('findmnt'))
        self.assertLess(names.index('findmnt'), names.index('losetup'))
        self.assertLess(names.index('losetup'), names.index('detached'))
        self.assertLess(names.index('detached'), names.index('cloudstick-direct-refresh.timer'))
        self.assertEqual(names.count('cloudstick-direct-refresh.timer'), 1)
        self.cleanup.assert_not_called()

    def test_wrong_backing_image_never_schedules_timer(self):
        with self.assertRaisesRegex(AssertionError, 'Read-only USB mount not verified'):
            self.commission(wrong_mount=True)
        self.assertNotIn(('systemctl', 'start', 'cloudstick-direct-refresh.timer'), self.steps)
        self.assertNotIn(('systemctl', 'enable', 'cloudstick-direct-refresh.timer'), self.steps)

    def test_timer_start_failure_is_rolled_back(self):
        with self.assertRaises(OSError):
            self.commission(failed_timer=True)
        self.assertEqual(self.cleanup.call_args_list[1].args[0],
                         ['systemctl', 'stop', 'cloudstick-direct-refresh.timer'])

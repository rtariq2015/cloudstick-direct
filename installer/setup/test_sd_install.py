"""Native staging contracts on disposable trees. Historical parser failures remain frozen."""
import copy
import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import sd_install as sd
import sd_firstboot as first
from sd_target import Tree, SDRejected, canonical, targets
from test_sd_target import metadata

PACKAGE = sd.BASE.parent / "tests/fixtures/cloudstick-installer_0.6.0+candidate3_all.deb"
RELEASE = {"schema": 1, "product": "cloudstick-installer", "version": "0.6.0+candidate3",
           "architecture": "all", "source_commit": "2db303a2be9d0921957c6d18ecc0018151c66830",
           "filename": PACKAGE.name, "sha256": sd.PACKAGE_SHA, "size": sd.PACKAGE_SIZE}

def originals():
    return {"passwd": b"root:x:0:0:root:/root:/bin/bash\npi:x:1000:1000:Pi:/home/pi:/bin/bash\n",
            "group": b"root:x:0:\npi:x:1000:\n",
            "shadow": b"root:!:20000:0:99999:7:::\npi:!existing-locked:20000:0:99999:7:::\n",
            "gshadow": b"root:!::\npi:!::\n"}


def fixture(tree, boot, target):
    for name, raw in originals().items():
        tree.new("etc/" + name, raw)
    tree.new("etc/os-release", b'ID=debian\nVERSION_ID="13"\n')
    tree.new("usr/bin/dpkg", b"\x7fELF\x02\x01" + b"\0"*12 + b"\xb7\x00")
    tree.new("etc/fstab", b"PARTUUID=part1 /boot/firmware vfat defaults 0 2\nPARTUUID=part2 / ext4 defaults 0 1\n")
    tree.new("var/lib/dpkg/status", b"Package: python3\nStatus: install ok installed\nArchitecture: arm64\n\nPackage: openssh-client\nStatus: install ok installed\nArchitecture: arm64\n\n")
    for name, (uris, keyring) in sd.APT_SOURCES.items():
        uri = sorted(uris)[0]
        tree.new(name, (f"Types: deb\nURIs: {uri}\nSuites: trixie\nComponents: main\nSigned-By: {keyring}\n").encode())
        tree.new(keyring.lstrip("/"), b"synthetic OS keyring bytes, no real keys")
    boot.new("config.txt", b"arm_64bit=1\n", 0o644)
    boot.new("cmdline.txt", b"console=serial0,115200 root=PARTUUID=part2 rootfstype=ext4 rootwait\n")


class NativeStagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cloudstick-native-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        for n in ("root", "boot"):
            (self.path/n).mkdir(mode=0o700)
        self.root = Tree(str(self.path/"root"), lambda: None)
        self.boot = Tree(str(self.path/"boot"), lambda: None, fat=True)
        self.addCleanup(self.root.close)
        self.addCleanup(self.boot.close)
        self.target, = targets(metadata())
        fixture(self.root, self.boot, self.target)
        self.manifest = json.loads((sd.BASE/"manifest.json").read_bytes())
        self.space = patch.object(os, "fstatvfs", return_value=SimpleNamespace(f_bavail=100, f_frsize=1024**3))
        self.space.start()
        self.addCleanup(self.space.stop)
        files = {n: (sd.BASE/"setup"/n).read_bytes() for n in sd.BOOTSTRAP_FILES}
        self.admission = {"schema": 1, "files": {n: {"sha256": sd.sha(raw), "mode": 0o644} for n, raw in files.items()}}
        self.product_data = {"setup/"+n: raw for n, raw in files.items()}
        self.product_data["setup/sd-bootstrap-admission.json"] = canonical(self.admission)
        self.product = SimpleNamespace(read=self.product_data.__getitem__, manifest=self.manifest)
        self.request = {"target": self.target, "settings": {"release_sha256": sd.PACKAGE_SHA,
             "shared_folder": "QA", "enable_filen": False, "enable_tailscale": False,
             "filen_destination": "", "operating_mode": "preserve"}, "release": RELEASE.copy(),
             "artifact": str(PACKAGE), "credential_hashes": {"web": {"username": "synthetic",
             "salt": "a"*64, "iterations": 600000, "password_hash": "b"*64},
             "maintenance": {"salt": "c"*64, "hash": "d"*64}}, "first_boot_completion": True}

    def plan(self):
        return sd.make_plan(self.request, self.product, self.root, self.boot)["plan"]

    def test_standard_debian_log_is_data_only_and_unsafe_destinations_stop(self):
        config = b"no-debsig\nlog /var/log/dpkg.log\n"
        self.root.new("etc/dpkg/dpkg.cfg", config)
        self.root.new("var/log/dpkg.log", b"synthetic log never read")
        self.assertEqual(sd.dpkg_trust(self.root)["etc/dpkg/dpkg.cfg"], sd.sha(config))
        self.plan()
        path = self.path / "root/etc/dpkg/dpkg.cfg"
        for directive in ("log /tmp/other", "log /etc/shadow", "pre-invoke=anything",
                          "post-invoke=anything", "include /unknown"):
            path.write_text(directive + "\n")
            with self.subTest(directive=directive), self.assertRaises(SDRejected):
                sd.dpkg_trust(self.root)
        path.write_bytes(config)
        logfile = self.path / "root/var/log/dpkg.log"
        logfile.unlink()
        logfile.symlink_to("/unrelated/log")
        with self.assertRaises(SDRejected):
            sd.dpkg_trust(self.root)

    def tree_bytes(self):
        return {p.relative_to(self.path/"root").as_posix(): p.read_bytes()
                for p in (self.path/"root").rglob("*") if p.is_file() and not p.is_symlink()}

    def test_official_pgp_keyrings_bound_and_changed_bytes_detected(self):
        for name, (_uris, keyring) in sd.APT_SOURCES.items():
            pgp = keyring.removesuffix(".gpg") + ".pgp"
            source = self.path / "root" / name
            source.write_text(source.read_text().replace(keyring, pgp))
            self.root.new(pgp.lstrip("/"), b"synthetic pgp archive keyring")
        before = sd.apt_trust(self.root)
        for _uris, keyring in sd.APT_SOURCES.values():
            pgp = keyring.removesuffix(".gpg") + ".pgp"
            self.assertIn(pgp.lstrip("/"), before)
            self.assertNotIn(keyring.lstrip("/"), before)
        key = "usr/share/keyrings/debian-archive-keyring.pgp"
        (self.path / "root" / key).write_bytes(b"changed keyring")
        self.assertNotEqual(sd.apt_trust(self.root), before)

    def test_unapproved_or_symlinked_package_keyring_rejected(self):
        name = "etc/apt/sources.list.d/debian.sources"
        source = self.path / "root" / name
        original = source.read_text()
        legacy = sd.APT_SOURCES[name][1]
        source.write_text(original.replace(legacy, "/usr/share/keyrings/other.pgp"))
        with self.assertRaises(SDRejected):
            sd.apt_trust(self.root)
        pgp = legacy.removesuffix(".gpg") + ".pgp"
        source.write_text(original.replace(legacy, pgp))
        (self.path / "root" / pgp.lstrip("/")).symlink_to(legacy)
        with self.assertRaises(OSError):
            sd.apt_trust(self.root)

    def candidate_fixture(self):
        # Independent native reader, solely to construct disposable byte fixtures.
        # No custom admission parser and no archive extraction API is invoked.
        raw = subprocess.run(["/usr/bin/dpkg-deb", "--fsys-tarfile", str(PACKAGE)],
                             check=True, capture_output=True, timeout=30).stdout
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            members = {m.name.removeprefix("./"): m for m in archive.getmembers() if m.isfile()}
            self.assertEqual(set(members), set(sd.CANDIDATE3_FILES))
            for name, record in sd.CANDIDATE3_FILES.items():
                self.root.new(name, archive.extractfile(members[name]).read(), record["mode"])
        path = self.path/"root/var/lib/dpkg/status"
        path.write_bytes(path.read_bytes() + b"Package: cloudstick-installer\nStatus: install ok installed\nVersion: 0.6.0+candidate3\nArchitecture: all\n\n")
        original = self.root.read
        def owned(name, *args):
            raw, info = original(name, *args)
            if name in sd.fresh_inventory():
                attrs = {n: getattr(info, n) for n in dir(info) if n.startswith("st_")}
                attrs["st_gid"] = 0
                info = SimpleNamespace(**attrs)
            return raw, info
        mocked = patch.object(self.root, "read", side_effect=owned)
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_root_dpkg_input_blocks_staging_without_reading_or_executing(self):
        path = self.path / "root/root/.dpkg.cfg"
        path.parent.mkdir(mode=0o700)
        for raw in (b"pre-invoke=touch /forbidden\n", b"path-exclude=/usr/*\n"):
            path.write_bytes(raw)
            with self.subTest(raw=raw), self.assertRaises(SDRejected), \
                 patch.object(subprocess, "run", side_effect=AssertionError("hook executed")):
                self.plan()
            self.root.absent(sd.STATE)
            path.unlink()
        path.symlink_to("/nonexistent-dpkg-config")
        with self.assertRaises(SDRejected):
            self.plan()
        self.root.absent(sd.STATE)

    def test_fixed_prerequisites_required_for_absent_and_exact_candidate(self):
        path = self.path / "root/var/lib/dpkg/status"
        for reuse in (False, True):
            if reuse:
                self.candidate_fixture()
            saved = path.read_bytes()
            for package in (b"openssh-client", b"python3"):
                path.write_bytes(b"\n\n".join(p for p in saved.split(b"\n\n")
                                 if b"Package: " + package + b"\n" not in p))
                with self.subTest(reuse=reuse, package=package), \
                     self.assertRaisesRegex(SDRejected, "Candidate3 prerequisite not configured"):
                    self.plan()
                self.root.absent(sd.STATE)
                path.write_bytes(saved)
            self.plan()

    def test_real_package_digest_filename_and_no_parser(self):
        renamed = self.path/sd.PACKAGE_SHA
        renamed.write_bytes(PACKAGE.read_bytes())
        with patch.object(sd, "inspect_archive", side_effect=AssertionError("Retired parser")):
            self.assertEqual(sd.verify_artifact(str(renamed), RELEASE), PACKAGE.read_bytes())
            self.plan()

    def test_offline_only_stages_and_preserves_os_product_image(self):
        before = self.tree_bytes()
        plan = self.plan()
        with patch.object(subprocess, "run", side_effect=AssertionError("offline subprocess")):
            result = sd.apply_transaction(plan, self.product, self.root, self.boot)
        self.assertEqual(result["status"], "SD_OFFLINE_PREPARED")
        self.assertEqual(result["phase"], "prepared-offline")
        self.assertFalse(result["installation_performed"])
        self.assertFalse(result["receipt"]["commissioned"])
        after = self.tree_bytes()
        self.assertTrue(all(after[n] == raw for n, raw in before.items()))
        allowed = (sd.STATE+"/", sd.BOOTSTRAP+"/")
        self.assertTrue(all(n.startswith(allowed) or n == sd.UNIT_PATH for n in set(after)-set(before)))
        self.root.absent("piusb.img")
        self.root.absent("opt/cloudstick-storage")
        sd.verify_enable_link(self.root)
        self.assertEqual((self.path/"boot/config.txt.cloudstick-original").read_bytes(), b"arm_64bit=1\n")
        original_read = self.root.read
        def simulated_root(name, *args):
            raw, info = original_read(name, *args)
            attrs = {n: getattr(info, n) for n in dir(info) if n.startswith("st_")}
            attrs["st_gid"] = 0
            return raw, SimpleNamespace(**attrs)
        with patch.object(self.root, "read", side_effect=simulated_root):
            first.verify_saved(self.root, self.boot, first.BootstrapProduct(self.root), plan, result["receipt"])
        with self.assertRaises((SDRejected, FileExistsError)):
            sd.apply_transaction(plan, self.product, self.root, self.boot)

    def test_exact_reuse_zero_product_writes_and_zero_dpkg(self):
        self.candidate_fixture()
        plan = self.plan()
        before = self.tree_bytes()
        with patch.object(subprocess, "run", side_effect=AssertionError("dpkg forbidden")):
            result = sd.apply_transaction(plan, self.product, self.root, self.boot)
            with patch.object(first, "native_detached"):
                self.assertEqual(first.package_ready(self.root, plan), "REUSED_VERIFIED_CANDIDATE3")
        self.assertEqual(result["status"], "SD_OFFLINE_PREPARED")
        after = self.tree_bytes()
        self.assertTrue(all(after[n] == before[n] for n in sd.CANDIDATE3_FILES))
        self.assertEqual(after["var/lib/dpkg/status"], before["var/lib/dpkg/status"])

    def test_changed_partial_and_foreign_candidate_rejected(self):
        for mode in ("record", "file", "external"):
            if mode == "record":
                path = self.path/"root/var/lib/dpkg/status"
                saved = path.read_bytes()
                path.write_bytes(saved + b"Package: cloudstick-installer\nStatus: install ok unpacked\n\n")
            else:
                path = self.path/"root"/("usr/lib/cloudstick-installer/foreign.py" if mode == "file" else "usr/bin/cloudstick-manager")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"foreign")
            with self.subTest(mode=mode), self.assertRaises((SDRejected, FileNotFoundError)):
                self.plan()
            if mode == "record":
                path.write_bytes(saved)
            else:
                path.unlink()
                if mode == "file":
                    path.parent.rmdir()

    def test_package_and_bootstrap_mutation_and_forged_identity(self):
        plan = self.plan()
        for change in (lambda p: p.update(schema=1), lambda p: p["release"].update(sha256="f"*64),
                       lambda p: p.update(product_digest="f"*64), lambda p: p["writes"].update(accounts=["passwd"])):
            forged = copy.deepcopy(plan); change(forged)
            forged["digest"] = sd.digest({k:v for k,v in forged.items() if k != "digest"})
            with self.assertRaises(SDRejected): sd.validate_plan(forged, self.product)
        self.product_data["setup/sd_provision.py"] += b"# changed"
        with self.assertRaises(SDRejected): sd.apply_transaction(plan, self.product, self.root, self.boot)
        mutated = self.path/"mutated.deb"
        mutated.write_bytes(PACKAGE.read_bytes()[:-1]+b"!")
        with self.assertRaises(SDRejected): sd.verify_artifact(str(mutated), RELEASE)
        alias = self.path/"link.deb"; alias.symlink_to(PACKAGE)
        with self.assertRaises(OSError): sd.verify_artifact(str(alias), RELEASE)

    def test_hook_trigger_and_topology_drift_stops_before_offline_claim(self):
        for name, raw in (("etc/dpkg/dpkg.cfg", b"pre-invoke=/bad\n"),
                          ("var/lib/dpkg/triggers/Unincorp", b"pending\n")):
            self.root.new(name, raw)
            with self.subTest(name=name), self.assertRaises(SDRejected): self.plan()
            (self.path/"root"/name).unlink()
        plan = self.plan()
        self.root.recheck = lambda: (_ for _ in ()).throw(SDRejected("topology changed"))
        with self.assertRaises(SDRejected): sd.apply_transaction(plan, self.product, self.root, self.boot)
        self.root.absent(sd.STATE)

    def test_link_collision_and_interruption_keep_durable_claim(self):
        plan = self.plan()
        original = self.root.new
        def interrupted(name, *args, **kwargs):
            if name == sd.PACKAGE_PATH: raise OSError("interrupted")
            return original(name, *args, **kwargs)
        with patch.object(self.root, "new", side_effect=interrupted):
            result = sd.apply_transaction(plan, self.product, self.root, self.boot)
        self.assertEqual(result["status"], "SD_REVIEW_REQUIRED")
        self.assertTrue((self.path/"root"/sd.STATE/"CLAIMED.json").is_file())
        self.assertFalse((self.path/"root"/"piusb.img").exists())

    def test_retained_tailscale_state_and_boot_sections_preserved(self):
        self.root.mkdir("var/lib/tailscale", 0o700)
        with self.assertRaises(SDRejected): self.plan()
        text = "[cm4]\notg_mode=1\n[cm5]\ndtoverlay=dwc2,dr_mode=host\n[all]\narm_64bit=1\n"
        self.assertTrue(sd.offline_boot_config(text).startswith(text))

    def test_absent_native_package_fixed_dpkg_then_exact_postcondition(self):
        plan = self.plan()
        admitted = sd.verify_artifact(str(PACKAGE), RELEASE)
        with patch.object(first, "native_detached"), \
             patch.object(first, "inert_installer", side_effect=[None, {"verified": True}]), \
             patch.object(first, "verify_artifact", return_value=admitted) as checked, \
             patch.object(first.subprocess, "run") as run:
            self.assertEqual(first.package_ready(self.root, plan), "INSTALLED_VERIFIED_CANDIDATE3")
            self.assertEqual(run.call_args.args[0], ["/usr/bin/dpkg", "--install", "/"+sd.PACKAGE_PATH])
            self.assertEqual(run.call_count, 1)
            checked.assert_called_once_with("/"+sd.PACKAGE_PATH, RELEASE)
        with patch.object(first, "native_detached"), \
             patch.object(first, "inert_installer", side_effect=[None, None]), \
             patch.object(first, "verify_artifact", return_value=admitted), \
             patch.object(first.subprocess, "run"):
            with self.assertRaises(SDRejected): first.package_ready(self.root, plan)

    def test_absent_rejects_retained_multiarch_product_records(self):
        self.root.new("var/lib/dpkg/info/cloudstick-installer:arm64.list", b"retained metadata")
        with self.assertRaises(SDRejected): sd.inert_installer(self.root)

    def test_trigger_inventory_drift_blocks_native_dpkg(self):
        plan = self.plan()
        self.root.new("var/lib/dpkg/triggers/File", b"changed registered trigger")
        with patch.object(first, "native_detached"), \
             patch.object(first.subprocess, "run", side_effect=AssertionError("dpkg forbidden")):
            with self.assertRaises(SDRejected): first.package_ready(self.root, plan)
        self.root.new("etc/dpkg/dpkg.cfg", b"post-invoke=/bad\n")
        with self.assertRaises(SDRejected): sd.native_package_guard(self.root)

    def test_enable_link_redirection_is_rejected(self):
        parent, leaf = self.root.parent(sd.LINK_PATH, create=True)
        try: os.symlink("/hostile/unit.service", leaf, dir_fd=parent)
        finally: os.close(parent)
        with self.assertRaises(SDRejected): sd.verify_enable_link(self.root)
        with self.assertRaises(SDRejected): self.plan()

    def test_adapter_uses_checkpointed_stages_and_postconditions(self):
        import local_install
        import local_postconditions
        import sd_provision
        plan = self.plan()
        calls = []
        runner = local_install.run_checkpointed_sequence
        def synthetic_runner(directory, *args, **kwargs):
            self.assertEqual(directory, Path("/var/lib/cs-direct-installer-state"))
            return runner(self.path/"root/var/lib/cs-direct-installer-state", *args, **kwargs)
        p = {"ROOT": Path("/")}
        with patch.object(local_install, "run_checkpointed_sequence", side_effect=synthetic_runner), \
             patch.object(local_postconditions, "verify_dependencies", side_effect=lambda: calls.append("dependencies_checked")), \
             patch.object(local_postconditions, "verify_tailscale_client", side_effect=lambda: calls.append("tailscale_checked")), \
             patch.object(local_postconditions, "verify_provisioned", side_effect=lambda state,*a: calls.append(state)), \
             patch.object(sd_provision, "native_prepare", side_effect=lambda *a: calls.append("native_prepare")), \
             patch.object(sd_provision, "native_commission", side_effect=lambda *a: calls.append("native_commission")):
            value = sd_provision.provision_prepared(p, self.root, plan,
                 lambda: calls.append("dependencies"), lambda: "ACCOUNT_STILL_PENDING")
        self.assertEqual(value, "ACCOUNT_STILL_PENDING")
        self.assertEqual(calls, ["dependencies", "dependencies_checked", "tailscale_checked", "tailscale_checked",
                                "native_prepare", "PREPARED", "native_commission", "LOCAL_COMMISSIONED"])
        state = json.loads(self.root.read("var/lib/cs-direct-installer-state/checkpoint.json")[0])
        self.assertEqual(state, {"version":1,"stage":"commission","state":"COMPLETED"})

    def test_native_pi02_readiness_is_bound_to_exact_reviewed_boot_delta(self):
        import sd_provision
        from boot_readiness import assess_boot_configuration
        plan = self.plan()
        sd.apply_transaction(plan, self.product, self.root, self.boot)
        current = self.boot.read("config.txt")[0]
        self.assertFalse(assess_boot_configuration(current.decode(), True)["ready"])
        sd_provision.verify_native_boot(self.boot, plan)
        (self.path/"boot/config.txt").write_bytes(current+b"dtoverlay=dwc2,dr_mode=host\n")
        with self.assertRaises(SDRejected): sd_provision.verify_native_boot(self.boot, plan)

    @unittest.skip("Actual root/Pi effects excluded; ownership is simulated in disposable fixtures")
    def test_native_arm_root_acceptance(self): pass


if __name__ == "__main__": unittest.main()

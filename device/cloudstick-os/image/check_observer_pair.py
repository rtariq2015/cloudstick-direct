"""Offline regression. Pass a trusted built card directory and observer unit directory."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

if not __debug__ or len(sys.argv) != 3:
    raise SystemExit("Run without optimization and supply both fixture paths")
base = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(base / "product/setup"))
import sd_install as sd
from sd_target import SDRejected, Tree

product = sd.Product(Tree(str(base / "product"), lambda: None, owner=os.getuid()))
h = json.loads((base / "manager.manifest.json").read_bytes())
sd.helper_artifact(str(base / h["filename"]), h, product)
sd.bootstrap_bytes(product)
print("PACKAGE_OK", h["version"])
with tempfile.TemporaryDirectory(dir="/var/tmp") as tmp:
    t = Path(tmp)
    root = Tree(tmp, lambda: None)
    dpkg = t / "var/lib/dpkg"
    (dpkg / "info").mkdir(parents=True)
    (dpkg / "status").write_text("Package: cloudstick-first-setup\n")
    units = t / "usr/lib/systemd/system"
    units.mkdir(parents=True)
    plan = dict(
        snapshot={"inert_installer": None},
        settings={"capacity_gib": 16},
        release=sd.FRESH_RELEASE,
    )

    def check(case, valid):
        for mode in ("prepare", "native"):
            try:
                if mode == "prepare":
                    sd.fresh_paths(root, product.manifest)
                else:
                    sd.native_fresh_readiness(root, plan)
            except (SDRejected, OSError) as ex:
                if valid:
                    raise
                if case == "original":
                    assert str(ex) == "Existing CloudStick state", str(ex)
            else:
                assert valid, (case, mode)
        print(case, "PASS")

    check("blank", True)
    a, b = [units / ("cloudstick-observe." + x) for x in ("service", "timer")]
    for p in (a, b):
        shutil.copyfile(Path(sys.argv[2]) / p.name, p)
        p.chmod(0o644)
    if h["version"].endswith("42.5"):
        check("original", False)
    else:
        check("exact_pair", True)
        saved = b.read_bytes()
        b.unlink()
        check("partial", False)
        b.write_bytes(saved + b"x")
        b.chmod(0o644)
        check("changed", False)
        b.write_bytes(saved)
        b.chmod(0o666)
        check("writable", False)
        b.unlink()
        b.symlink_to(a)
        check("link", False)
        b.unlink()
        b.write_bytes(saved)
        b.chmod(0o644)
        other = units / "cloudstick-other.service"
        other.touch()
        check("extra", False)
        other.unlink()
        (t / "var/lib/cloudstick-existing").mkdir()
        check("prior_state", False)
    root.close()
product.close()

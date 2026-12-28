"""Pass a trusted card kit, unpacked candidate core, and desktop system unit directory."""
import os
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

if not __debug__ or len(sys.argv) != 4:
    raise SystemExit("Supply kit, core, and unit directory with assertions enabled")
kit, core, units = map(Path, sys.argv[1:])
sys.path.insert(0, str(kit.resolve() / "product/setup"))
import sd_provision
from sd_target import Tree

provision = runpy.run_path(str(core / "usr/lib/cloudstick-installer/provision.py"))
with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)
    parent = directory / "usr/lib/systemd/system"
    parent.mkdir(parents=True)
    tree = Tree(temp, lambda: None, owner=os.getuid())

    def check(name, wanted):
        paths = provision["collisions"](directory, {})
        try:
            accepted = not sd_provision.remaining_collisions(tree, paths)
        except (RuntimeError, OSError):
            accepted = False
        assert accepted == wanted, name
        print(name, "OK")

    check("blank", True)
    a, b = [parent / ("cloudstick-observe." + ext) for ext in ("service", "timer")]
    for file in (a, b):
        shutil.copyfile(units / file.name, file)
        file.chmod(0o644)
    check("pair", True)
    alias = directory / "lib"
    alias.symlink_to("usr/lib")
    check("merged", True)
    other = parent / "cloudstick-extra.service"
    other.touch()
    check("extra", False)
    other.unlink()
    data = a.read_bytes()
    a.write_bytes(data + b"x")
    check("changed", False)
    a.write_bytes(data)
    a.chmod(0o666)
    check("writable", False)
    a.unlink()
    check("partial", False)
    a.symlink_to(b)
    check("symlink", False)
    a.unlink()
    a.write_bytes(data)
    a.chmod(0o644)
    os.link(a, directory / "hardlink")
    check("hardlink", False)
    (directory / "hardlink").unlink()
    alias.unlink()
    (alias / "systemd/system").mkdir(parents=True)
    shutil.copyfile(a, alias / "systemd/system" / a.name)
    check("separate library", False)
    tree.close()

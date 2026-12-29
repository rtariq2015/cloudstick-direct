"""Build the virtual qualification add-on without touching host packages."""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = "usr/lib/cloudstick-first-setup"
UNIT = "cloudstick-first-setup.service"


def build(output):
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        tree = Path(temp) / "root"
        sources = {APP + "/" + name: name for name in (
            "graphical.py", "lab_display.py", "desktop_wifi.py", "wizard.py")}
        sources["usr/lib/systemd/system/" + UNIT] = UNIT
        for dest, name in sources.items():
            path = tree / dest
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((HERE / name).read_bytes())
        control = tree / "DEBIAN/control"
        control.parent.mkdir()
        control.write_text("""Package: cloudstick-first-setup-lab
Version: 0.7.0~rc21
Architecture: all
Maintainer: CloudStick Lab <qa@localhost>
Depends: python3, netsurf-gtk, xvfb, fonts-dejavu-core, cloudstick-installer (= 0.7.0~rc20)
Description: CloudStick first setup for an isolated ARM guest
""")
        for item in [tree, *tree.rglob("*")]:
            item.chmod(0o755 if item.is_dir() else 0o644)
        package = Path(temp) / "lab.deb"
        subprocess.run(["/usr/bin/dpkg-deb", "--root-owner-group", "-Zxz", "--build",
                        str(tree), str(package)], check=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin", "SOURCE_DATE_EPOCH": "1700000000"})
        output.hardlink_to(package)


if __name__ == "__main__":
    build(Path(sys.argv[1]).absolute())

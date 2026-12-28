"""Install the offline GUI add-on only inside the disposable Preview 20 ARM lab."""
import hashlib
import os
import platform
import stat
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent
PACKAGE = "cloudstick-first-setup-lab_0.7.0~rc21_all.deb"
UNIT = "cloudstick-first-setup.service"


def require(ok):
    if not ok:
        raise RuntimeError("This requires the isolated Preview 20 guest and verified offline packages.")


def check_files(base):
    for path in (base, *base.parents, base / "offline", base / "SHA256SUMS"):
        info = path.lstat()
        require(info.st_uid == 0 and not info.st_mode & 0o022 and not stat.S_ISLNK(info.st_mode))
    deps = sorted((base / "offline").glob("*.deb"))
    require(len(deps) == 97)
    paths = [*deps, base / PACKAGE]
    for path in paths:
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022)
    expected = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(base)}\n" for p in paths)
    require((base / "SHA256SUMS").read_text() == expected)
    return paths


def run(*args):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE,
                          env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root",
                               "DEBIAN_FRONTEND": "noninteractive"}).stdout.strip()


def main():
    require(os.getuid() == 0 and platform.machine() == "aarch64" and platform.node() == "virtual-zero2")
    require({path.name for path in Path("/sys/class/net").iterdir()} == {"lo"})
    require(run("/usr/bin/dpkg-query", "-W", "-f=${Status} ${Version}", "cloudstick-installer")
            == "install ok installed 0.7.0~rc20")
    paths = check_files(BASE)
    try:
        present = all(run("/usr/bin/dpkg-query", "-W", "-f=${Status}", name) == "install ok installed"
                      for name in ("netsurf-gtk", "xvfb", "xdotool", "fonts-dejavu-core"))
    except subprocess.CalledProcessError:
        present = False
    if not present:
        run("/usr/bin/dpkg", "-i", *map(str, paths[:-1]))
    run("/usr/bin/dpkg", "-i", str(paths[-1]))
    run("/usr/bin/systemctl", "daemon-reload")
    run("/usr/bin/systemctl", "enable", "--now", UNIT)
    print("Graphical setup enabled on the virtual Pi.")


if __name__ == "__main__":
    main()

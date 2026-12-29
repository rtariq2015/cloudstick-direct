"""Show a read-only APT plan on the intended ARM desktop."""
import os
import platform
import subprocess
from pathlib import Path

if __name__ == "__main__":
    if os.geteuid() == 0 or platform.machine() != "aarch64" or platform.freedesktop_os_release().get("VERSION_ID") != "13":
        raise SystemExit("Run as a regular user on the Trixie ARM64 desktop.")
    folder = Path(__file__).resolve().parent
    subprocess.run(["/usr/bin/sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=folder, check=True)
    installed = subprocess.check_output(
        ["/usr/bin/dpkg-query", "-W", "-f=${Package} ${db:Status-Status}\\n"], text=True)
    names = {row.split()[0] for row in installed.splitlines() if row.endswith(" installed")}
    if "cloudstick-first-setup" in names:
        raise SystemExit("Desktop companion already installed. Stop for review.")
    packages = [p for p in sorted((folder / "Browser").glob("*.deb"))
                if p.name.split("_")[0] not in names]
    companion, = (folder / "Pi-Desktop").glob("*.deb")
    subprocess.run(["/usr/bin/apt-get", "-s", "--no-download", "--no-remove", "--no-upgrade",
                    "--no-install-recommends", "-o", "Dir::Etc::sourcelist=/dev/null",
                    "-o", "Dir::Etc::sourceparts=-", "install", companion, *packages], check=True)

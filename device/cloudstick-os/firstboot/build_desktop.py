"""Build the Pi desktop companion without installing any packages."""
import hashlib
import runpy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = "usr/share/cloudstick-first-setup"
CONTROL = """Package: cloudstick-first-setup
Version: 0.7.0~rc25
Architecture: arm64
Section: utils
Priority: optional
Maintainer: CloudStick <build@localhost>
Depends: python3 (>= 3.11), ca-certificates, network-manager, netsurf-gtk, fonts-dejavu-core, libgtk-3-0t64, librsvg2-2
Description: CloudStick Home and guest Wi-Fi sign-in
"""


def dev19_pairing(output):
    """Keep the released Pi companion identical as the laptop gains saved login."""
    # A new checksum for the same Pi version would invalidate installed-card
    # upgrade and rollback records. Only the laptop uses the password manager.
    source = HERE / "cloudstick_link.py"
    if hashlib.sha256(source.read_bytes()).hexdigest() != "5b9165252f014f26cac87103330671b31b7f00f90dbbd4971f6930cefb6a674a":
        raise ValueError("Review the Link source before rebuilding the dev19 Pi companion")
    subprocess.run(["/usr/bin/patch", "--batch", "--fuzz=0", "--silent",
                    "--output", output, source, HERE / "dev19-pairing.patch"],
                   stdin=subprocess.DEVNULL, check=True, timeout=10)
    if hashlib.sha256(output.read_bytes()).hexdigest() != "39e5cb82c17945b6b2b7382dc92d6fbf921660100794bdbd48a81e0ba120f8a1":
        raise ValueError("Unexpected dev19 pairing module")


def dev19_history(output):
    """Keep the original event history reader in a legacy desktop rebuild."""
    subprocess.run(["/usr/bin/patch", "--batch", "--fuzz=0", "--silent",
                    "--output", output, HERE / "event_history.py", HERE / "dev19-history.patch"],
                   stdin=subprocess.DEVNULL, check=True, timeout=10)
    if hashlib.sha256(output.read_bytes()).hexdigest() != "f56a7fd2c81879d248ed3f38dd8406d1cdb6e1610b0dd89c30a7bc65dd453e76":
        raise ValueError("Unexpected dev19 history module")


def build(output, *, image=False, with_card=False):
    recovery = False
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "DEBIAN").mkdir()
        control = CONTROL.replace("~rc25", "~rc42.16~dev4") if image else CONTROL
        if with_card:
            if not image:
                raise ValueError("The card payload requires the image desktop")
            kit = runpy.run_path(str(HERE.parent / "image/bundle.py"))
            card = Path("cloudstick-card")
            old = card / kit["STAGE"]["HELPER_FILE"]
            new = card / kit["RECOVERY_HELPER"]
            if old.is_file() == new.is_file():
                raise ValueError("Expected exactly one matching helper")
            recovery = new.is_file()
            helper, digest = (new, kit["RECOVERY_SHA"]) if recovery else (old, kit["STAGE"]["HELPER_SHA256"])
            if helper.is_symlink() or hashlib.sha256(helper.read_bytes()).hexdigest() != digest:
                raise ValueError("Unexpected card helper")
            control = control.replace("~rc42.16~dev4", "~rc42.16~dev21" if recovery else "~rc42.16~dev19")
        if image:
            control = control.replace("librsvg2-2", "librsvg2-2, python3-gi, gir1.2-gtk-3.0, openssh-client, python3-tk, openssl, iproute2")
        (root / "DEBIAN/control").write_text(control)
        (root / APP).mkdir(parents=True)
        if image:
            # The Pi pairing window and Link use the same offline theme.
            theme = HERE.parent / "laptop"
            if recovery:
                shutil.copyfile(HERE.parent / "recovery/wifi_events.py", root / APP / "wifi_events.py")
            shutil.copyfile(theme / "appearance.py", root / APP / "appearance.py")
            (root / APP / "art").mkdir()
            for asset in (theme / "art").glob("*.png"):
                shutil.copyfile(asset, root / APP / "art" / asset.name)
            license_dir = root / "usr/share/doc/cloudstick-first-setup"
            license_dir.mkdir(parents=True)
            shutil.copyfile(theme / "art/LICENSE-MIT", license_dir / "copyright")
            reader = Path("cloudstick-card/product/setup/card_completion.py")
            shutil.copyfile(reader, root / APP / reader.name)
            (root / "usr/bin").mkdir(parents=True)
            shutil.copyfile(HERE / "cloudstick_mcp.py", root / "usr/bin/cloudstick-mcp")
            (root / APP / "image-edition").write_text("42\n")
            resume = root / "etc/xdg/autostart/cloudstick-direct-mcp.desktop"
            resume.parent.mkdir(parents=True)
            resume.write_text(f"""[Desktop Entry]
Type=Application
Name=CloudStick paired diagnostics
Exec=/usr/bin/python3 -ISB /{APP}/direct_server.py --resume
Terminal=false
NoDisplay=true
""")
            subprocess.run(["desktop-file-validate", resume], check=True)
            units = root / "usr/lib/systemd/system"
            units.mkdir(parents=True)
            for suffix in ("service", "timer"):
                filename = "cloudstick-observe." + suffix
                shutil.copyfile(HERE / filename, units / filename)
            for module in ("diagnostic_agent.py", "cloudstick_mcp.py", "event_history.py", "cloudstick_link.py", "link_state.py", "direct_ui.py",
                           "direct_server.py", "maintenance.py", "setup_progress.py", "setup_ui.py", "dashboard.py", "dashboard_ui.py", "recovery_tools.py", "home_updates.py", "updates_ui.py"):
                if with_card and module == "cloudstick_link.py":
                    dev19_pairing(root / APP / module)
                elif module == "event_history.py" and not recovery:
                    dev19_history(root / APP / module)
                else:
                    shutil.copyfile(HERE / module, root / APP / module)
        for name in ("graphical.py", "desktop_wifi.py", "wizard.py", "desktop_entry.py",
                     "home.py", "shell_ui.py", "cloud.svg", "hills.svg"):
            shutil.copyfile(HERE / name, root / APP / name)
        shutil.copyfile(HERE.parent / "readings.py", root / APP / "readings.py")
        shutil.copyfile(HERE.parents[2] / "installer/manager/cloudstick_status.py",
                        root / APP / "cloudstick_status.py")
        shutil.copyfile(HERE.parents[2] / "installer/setup/sd_network.py",
                        root / APP / "sd_network.py")
        for folder, filename, name, command in (
            ("usr/share/applications", "cloudstick-home", "CloudStick Home",
             f"/usr/bin/python3 -IB /{APP}/desktop_entry.py --home"),
            ("etc/xdg/autostart", "cloudstick-first-setup", "CloudStick Home", f"/usr/bin/python3 -IB /{APP}/desktop_entry.py"),
            ("usr/share/applications", "cloudstick-first-setup", "CloudStick Wi-Fi sign-in", "/usr/bin/netsurf-gtk http://neverssl.com/"),
        ):
            path = root / folder / (filename + ".desktop")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"""[Desktop Entry]
Type=Application
Name={name}
TryExec=/usr/bin/netsurf-gtk
Exec={command}
Terminal=false
Categories=Network;
""")
            subprocess.run(["desktop-file-validate", path], check=True)
        # Carry the matching kit under a separate package-owned path. The
        # updater switches it into service only inside the rollback journal.
        root.chmod(0o755)
        for path in root.rglob("*"):
            path.chmod(0o755 if path.is_dir() or path == root / "usr/bin/cloudstick-mcp" else 0o644)
        if with_card:
            card = Path("cloudstick-card")
            if card.is_symlink() or any(p.is_symlink() for p in card.rglob("*")):
                raise ValueError("Unexpected card link")
            target = root / APP / "upgrade-card"
            shutil.copytree(card, target)
            for p in [target, *target.rglob("*")]:
                executable = p.is_dir() or p.stat().st_mode & 0o111 or p in (
                    target / "connect.py", target / "stage.py")
                p.chmod(0o755 if executable else 0o644)
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build",
                        root, output], check=True)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--image"], ["--image-with-card"]):
        raise SystemExit("Use OUTPUT.deb [--image | --image-with-card]")
    build(sys.argv[1], image=bool(sys.argv[2:]), with_card=sys.argv[2:] == ["--image-with-card"])

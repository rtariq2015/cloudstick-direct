"""Unprivileged setup on the Pi display. No HTTP access to credentials."""
import ctypes as ct
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path("/usr/share/cloudstick-card")
sys.path[:0] = [str(KIT), "/usr/share/cloudstick-first-setup", str(KIT / "product/setup")]
import accounts
import sd_install
import setup_progress
import wizard

UNIT = Path("/etc/systemd/system/cloudstick-sd-finalize.service")
RECEIPT = Path("/var/lib/cloudstick-public-status/installation.json")


def status():
    if RECEIPT.exists() or UNIT.exists() or setup_progress.STATUS.exists():
        return setup_progress.installation(RECEIPT)
    if Path("/var/lib/cloudstick-sd-install").exists() or Path("/opt/cloudstick-image").exists():
        return "blocked"
    return "new"


def stage(payload):
    result = subprocess.run(["/usr/bin/pkexec", "--disable-internal-agent", str(KIT / "stage.py")],
                            input=json.dumps(payload).encode(), stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, cwd="/", check=False)
    if result.returncode == 0:
        return "Card prepared. Leave it in the Pi. Connect Wi-Fi, then restart from the desktop menu."
    if result.returncode in (126, 127):
        return "Administrator approval was cancelled or unavailable. No success confirmed."
    if result.returncode == 2:
        return "Card checks failed. Check free space, unplug USB data and confirm the pi user. Keep the card intact."
    return "Setup stopped. Preserve the card for review. Do not repeat installation."


def qr_pixels(url):
    """Render an approved Tailscale link in memory with the OS QR encoder."""
    if not (accounts.events.BROWSER.fullmatch(url) or accounts.events.FUNNEL_PERMISSION.fullmatch(url)):
        raise ValueError

    class Code(ct.Structure):
        _fields_ = [("version", ct.c_int), ("width", ct.c_int), ("data", ct.POINTER(ct.c_ubyte))]

    lib = ct.CDLL("libqrencode.so.4")
    lib.QRcode_encodeString8bit.argtypes = [ct.c_char_p, ct.c_int, ct.c_int]
    lib.QRcode_encodeString8bit.restype = ct.POINTER(Code)
    lib.QRcode_free.argtypes = [ct.POINTER(Code)]
    lib.QRcode_free.restype = None
    ptr = lib.QRcode_encodeString8bit(url.encode("ascii"), 0, 1)
    if not ptr:
        raise ValueError
    try:
        width = ptr.contents.width
        if not 21 <= width <= 177:
            raise ValueError
        return width, bytes(i & 1 for i in ptr.contents.data[:width * width])
    finally:
        lib.QRcode_free(ptr)


def folder_reply(kind, details, name):
    _, default, choices = details
    if name == default:
        return "default"
    name = name.removeprefix("/")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        raise ValueError
    # The helper validates against its full listing, including unadvertised names.
    if kind == "existing" or name in choices:
        return "use " + name
    return ("select " if len(choices) == 60 else "new ") + name


def available():
    free = shutil.disk_usage("/").free
    return [n for n in (8, 16, 24, 32)
            if sd_install.capacity_bytes({"capacity_gib": n}) + sd_install.RESERVE <= free]


def prepare(prefs, size, folder, credentials):
    if status() != "new" or wizard.read() != prefs or size not in available():
        raise ValueError
    backup = prefs["plan"] in ("backup", "both")
    return stage({"capacity_gib": size, "confirm": "prepare-current-card", "credentials": credentials,
                  "folder": folder, "filen": backup, "tailscale": prefs["plan"] in ("both", "private"),
                  "destination": "/CloudStick" if backup else ""})


if __name__ == "__main__" and os.getuid() == os.geteuid() == 1000 and sys.flags.isolated:
    os.umask(0o077)
    import setup_ui
    setup_ui.main(sys.modules[__name__])

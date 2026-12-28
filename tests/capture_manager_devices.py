"""Actual Tk/Pillow captures with disposable synthetic identities and blocked I/O.

Coordinator: authenticated Xvfb 1600x1200, using the existing environment:
  xvfb-run -s '-screen 0 1600x1200x24 -nolisten tcp' \
      .venv-devtools/bin/python -B tests/capture_manager_devices.py
No actual SSH, Avahi, Tailscale, socket or user registry access is allowed.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from datetime import UTC, datetime
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer" / "manager"))
from dashboard import Dashboard
from device_registry import Registry, fingerprint
from discovery import Candidate
from ssh_connection import IDENTITY_COMMAND, Device
from test_compatibility import fixture as compatibility_fixture
from test_device_registry import synthetic_key
from test_system_monitor import fixture as monitor_fixture

BADGE = "SYNTHETIC TEST DATA · NO LIVE DEVICE"


def capture(window, path, captures):
    window.update()
    window.after(150, window.quit)
    window.mainloop()
    window.update()
    x, y = window.winfo_rootx(), window.winfo_rooty()
    width, height = window.winfo_width(), window.winfo_height()
    ImageGrab.grab(bbox=(x, y, x+width, y+height), xdisplay=os.environ["DISPLAY"]).save(path, format="PNG")
    captures.append({"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "width": width, "height": height, "synthetic": True,
                     "captured_at_utc": datetime.now(UTC).isoformat()})


def main():
    output = ROOT / "docs" / "screenshots" / "step-148a"
    output.mkdir(parents=True, exist_ok=True)
    captures, commands = [], []
    response_state = {"failure": False, "inventory": "ABSENT"}

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Actual network or process dispatch is forbidden")

    def synthetic_ssh(argv, **kwargs):
        # This is the final process boundary: return fixtures, never execute.
        if not isinstance(argv, list) or argv[0] != "/usr/bin/ssh":
            return forbidden()
        if "StrictHostKeyChecking=yes" not in argv or "GlobalKnownHostsFile=/dev/null" not in argv:
            raise AssertionError("Capture requires enrolled pinned trust")
        trust = Path(next(value.split("=", 1)[1] for value in argv if value.startswith("UserKnownHostsFile=")))
        if not trust.is_file() or "cloudstick-enrolled ssh-ed25519 " not in trust.read_text():
            raise AssertionError("Dedicated synthetic trust file missing")
        commands.append({"kind": "mocked SSH subprocess", "strict_pinned_trust": True})
        if response_state["failure"]:
            return subprocess.CompletedProcess(argv, 255, "", "Permission denied (synthetic)")
        if argv[-1] == IDENTITY_COMMAND:
            data = {"hostname": "synthetic", "model": "Raspberry Pi Zero 2 W", "architecture": "aarch64"}
        elif "installation_paths" in argv[-1]:
            data = compatibility_fixture()
            data["installation_paths"][0] = response_state["inventory"]
        else:
            data = monitor_fixture()
        return subprocess.CompletedProcess(argv, 0, json.dumps(data), "")

    with tempfile.TemporaryDirectory(prefix="devices-capture-") as temporary, \
         patch("subprocess.run", side_effect=synthetic_ssh), \
         patch("subprocess.Popen", side_effect=forbidden), \
         patch("socket.socket", side_effect=forbidden), \
         patch("socket.getaddrinfo", side_effect=forbidden), \
         patch("discovery.discover", return_value={"status": "COMPLETED", "candidates": [Candidate("synthetic.local", "192.0.2.7", 2222)]}):
        registry = Registry(Path(temporary)/"registry")
        for name, index in (("Synthetic-A", 1), ("Synthetic-B", 2)):
            key = synthetic_key(index)
            registry.enroll(name, Device(name.lower()+".invalid"), key, fingerprint(key))
        root = tk.Tk()
        app = Dashboard(root, registry, appearance_path=Path(temporary)/"appearance.json", system_theme_resolver=lambda: "Light")
        try:
            if root.winfo_screenwidth() != 1600 or root.winfo_screenheight() != 1200:
                raise RuntimeError("Capture requires an authenticated 1600x1200 Xvfb display")
            page = app.devices_page
            app.label(app.header, BADGE, role="on_accent", surface="accent", bold=True, padx=8, pady=8).grid(
                row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0))

            def shot(name, widget=root, lower=False):
                if lower:
                    root.update()
                    app.content_canvas.yview_moveto(1)
                capture(widget, output/f"{theme.lower()}-{name}.png", captures)

            def wait():
                deadline = time.monotonic()+4
                while app.busy and time.monotonic() < deadline:
                    root.update()
                    time.sleep(.005)
                if app.busy:
                    raise RuntimeError("Synthetic job did not finish")
                root.update()

            for theme in ("Light", "Dark"):
                app.appearance_var.set(theme)
                app.change_appearance()
                root.geometry("1280x1000+0+0")
                app.show_page("Devices")
                page.tree.selection_set("Synthetic-A")
                page.selected()
                page.route_address.set("100.64.0.7")
                page.save_route()
                shot("registered-details")
                shot("registered-private-address", lower=True)
                for step in ("connection", "trust", "review"):
                    if step == "connection":
                        page.open_wizard()
                        wizard = page.wizard
                        wizard.window.geometry("660x900+80+40")
                        ttk.Label(wizard.body, text=BADGE, font=(app.font_family, 11, "bold")).pack(before=wizard.title, fill="x", pady=(0, 10))
                        wizard.vars["name"].set("Synthetic-C")
                        wizard.vars["host"].set("synthetic-c.invalid")
                        wizard.discover()
                        wait()
                        shot("guided-connection", wizard.window)
                        wizard.canvas.yview_moveto(1)
                        shot("guided-connection-fields", wizard.window)
                        wizard.advance()
                    elif step == "trust":
                        key = synthetic_key(3)
                        wizard.vars["public_key"].set(key)
                        wizard.vars["expected"].set(fingerprint(key))
                        wizard.ack.set(True)
                        wizard.preview_key()
                        shot("guided-trust", wizard.window)
                        wizard.advance()
                    else:
                        shot("guided-review", wizard.window)
                        wizard.close()
                # Reopen/close before switching themes exercises local toplevel ownership.
                page.open_wizard()
                page.wizard.close()
                page.check("connection")
                wait()
                shot("connection-result", lower=True)
                page.check("compatibility")
                wait()
                shot("compatibility-result", lower=True)
                response_state["inventory"] = "UNKNOWN"
                page.check("compatibility")
                wait()
                shot("compatibility-review", lower=True)
                response_state["inventory"] = "ABSENT"
                page.buttons[2].invoke()
                wait()
                shot("monitoring-result", lower=True)
                response_state["failure"] = True
                page.check("connection")
                wait()
                shot("authentication-error", lower=True)
                response_state["failure"] = False
                for size in ("900x700", "720x600"):
                    root.geometry(size+"+0+0")
                    app.content_canvas.yview_moveto(0)
                    page.tree.selection_set(("Synthetic-A", "Synthetic-B"))
                    page.selected()
                    shot("multiple-"+size)
                root.geometry("1280x1000+0+0")
                # Capture the existing cached native popup after dialog destruction.
                app.show_page("Devices")
                root.update()
                root.tk.call("ttk::combobox::Post", str(app.theme_control))
                try:
                    shot("cached-theme-popup")
                finally:
                    root.tk.call("ttk::combobox::Unpost", str(app.theme_control))
        finally:
            app.close()
    manifest = {"captured_at_utc": datetime.now(UTC).isoformat(), "renderer": "Actual Tk/Xvfb pixels via Pillow ImageGrab",
                "display": "1600x1200 authenticated Xvfb", "actual_network_calls": 0,
                "actual_backend_processes": 0, "synthetic_dispatches": commands, "screenshots": captures}
    evidence = ROOT / ".devtools" / "step148a" / "screenshots.json"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

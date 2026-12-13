"""Actual Tk screenshots on an isolated Xvfb display; helper-only synthetic data.

Run: xvfb-run -a python3 -B tests/capture_manager_refinement.py
No real desktop/registry, network dispatch, CLI demo flag or runtime dependency.
"""
import hashlib
import json
import os
import sys
import tempfile
import tkinter as tk
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer" / "manager"))
from dashboard import Dashboard
from device_registry import Registry, fingerprint
from ssh_connection import Device
from system_monitor import validate_report
from test_device_registry import synthetic_key
from test_system_monitor import fixture


def main():
    output = ROOT / "docs" / "screenshots" / "step-147b"
    output.mkdir(parents=True, exist_ok=True)
    captures = []
    with tempfile.TemporaryDirectory(prefix="manager-refinement-") as temporary:
        registry = Registry(Path(temporary)/"registry")
        with patch("dashboard.read_device", side_effect=AssertionError("Network forbidden")) as read, \
             patch("connection_routes.ConnectionRoutes.inspect", side_effect=AssertionError("Network forbidden")), \
             patch("dashboard.inspect_remote", side_effect=AssertionError("Network forbidden")):
            root = tk.Tk()
            app = Dashboard(root, registry, appearance_path=Path(temporary)/"appearance.json",
                            system_theme_resolver=lambda: "Light")
            try:
                for theme in ("Light", "Dark"):
                    app.appearance_var.set(theme)
                    app.change_appearance()
                    for name, width, height, page, collapsed in (
                        ("desktop",1440,900,"Overview",False),
                        ("laptop",1024,768,"Overview",False),
                        ("compact",900,700,"Overview",False),
                        ("portrait",720,900,"Overview",False),
                        ("reduced",720,600,"Overview",False),
                        ("settings",1280,860,"Settings",False),
                        ("collapsed",1280,860,"Overview",True),
                    ):
                        if app.collapsed != collapsed:
                            app.toggle_sidebar()
                        app.show_page(page)
                        capture(root, output, captures, f"{theme.lower()}-{name}", width, height, False)
                    # Show the real cached native theme popdown, including a
                    # Light->Dark transition after the Light popup was created.
                    app.show_page("Settings")
                    root.geometry("1280x860+0+0")
                    root.update()
                    root.tk.call("ttk::combobox::Post", str(app.theme_control))
                    try:
                        capture(root, output, captures, f"{theme.lower()}-theme-popup",1280,860,False)
                    finally:
                        root.tk.call("ttk::combobox::Unpost", str(app.theme_control))
                # Populated fixtures exist only in this helper and are visibly badged.
                key = synthetic_key(1)
                registry.enroll("Synthetic-Demo", Device("synthetic.invalid"), key, fingerprint(key))
                app.reload()
                app.mode.set("local")
                badge = app.label(app.header, "SYNTHETIC TEST DATA · NOT A DEVICE READING",
                                  role="on_accent", surface="accent", size=10, bold=True, padx=12, pady=8)
                badge.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(12,0))
                for theme in ("Light", "Dark"):
                    app.appearance_var.set(theme)
                    app.change_appearance()
                    if app.collapsed:
                        app.toggle_sidebar()
                    app.show_page("Overview")
                    report = validate_report(fixture())
                    report["connection_route"] = "local"
                    states = ("active", "inactive", "failed", "activating", "masked", "not-installed", "unknown", "reloading")
                    report["services"] = dict(zip(report["services"], states))
                    app.apply_report(report)
                    capture(root, output, captures, f"{theme.lower()}-synthetic-desktop",1440,900,True)
                    # Additional actual viewport captures expose every lower panel
                    # for visual review without compositing or editing pixels.
                    root.update()
                    service_fraction = (app.services_card.winfo_rooty()-app.content.winfo_rooty()) / app.content.winfo_height()
                    app.content_canvas.yview_moveto(service_fraction)
                    capture(root, output, captures, f"{theme.lower()}-synthetic-services",1440,900,True)
                    app.content_canvas.yview_moveto(1)
                    capture(root, output, captures, f"{theme.lower()}-synthetic-panels",1440,900,True)
                    app.content_canvas.yview_moveto(0)
                read.assert_not_called()
            finally:
                app.close()
    manifest = {'captured_at_utc': datetime.now(UTC).isoformat(), 'network_calls': 0, 'renderer': "Actual Tk/Xvfb application pixels via Pillow ImageGrab", 'screenshots': captures}
    evidence = ROOT / ".devtools" / "step147b" / "screenshots.json"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps(manifest, indent=2))


def capture(root, output, captures, name, width, height, synthetic):
    root.geometry(f"{width}x{height}+0+0")
    root.update()
    root.after(180, root.quit)
    root.mainloop()
    root.update()
    if (root.winfo_width(), root.winfo_height()) != (width, height):
        raise RuntimeError("Unexpected capture dimensions")
    x, y = root.winfo_rootx(), root.winfo_rooty()
    path = output/f"{name}.png"
    image = ImageGrab.grab(bbox=(x,y,x+width,y+height), xdisplay=os.environ["DISPLAY"])
    image.save(path, format="PNG")
    captures.append({'path': str(path.relative_to(ROOT)), 'width': width, 'height': height, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'synthetic': synthetic, 'captured_at_utc': datetime.now(UTC).isoformat()})


if __name__ == "__main__":
    main()

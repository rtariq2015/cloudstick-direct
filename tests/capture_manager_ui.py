"""Capture the real Tk dashboard on an isolated X display with an empty registry.

Development evidence only: no network connection, device data or generated artwork.
Run with xvfb-run; Pillow is an existing screenshot tool, not an app dependency.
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
from device_registry import Registry


def main():
    output = ROOT / "docs" / "screenshots" / "step-147"
    output.mkdir(parents=True, exist_ok=True)
    screenshots = []
    with tempfile.TemporaryDirectory(prefix="cloudstick-ui-capture-") as temporary:
        registry = Registry(Path(temporary) / "registry")
        with patch("dashboard.read_device", side_effect=AssertionError("No network in capture")) as read:
            root = tk.Tk()
            app = Dashboard(root, registry)
            try:
                for name, width, height, page in (
                    ("overview-desktop", 1280, 860, "Overview"),
                    ("overview-compact", 900, 700, "Overview"),
                    ("overview-portrait", 720, 900, "Overview"),
                    ("settings-preview", 900, 700, "Settings"),
                ):
                    app.show_page(page)
                    root.geometry(f"{width}x{height}+0+0")
                    root.update()
                    root.update_idletasks()
                    # Process scheduled layout work without modifying application state.
                    root.after(180, root.quit)
                    root.mainloop()
                    root.update()
                    actual = (root.winfo_width(), root.winfo_height())
                    if actual != (width, height):
                        raise RuntimeError(f"Unexpected screenshot geometry: {actual}")
                    x, y = root.winfo_rootx(), root.winfo_rooty()
                    path = output / f"{name}.png"
                    image = ImageGrab.grab(
                        bbox=(x, y, x + width, y + height),
                        xdisplay=os.environ["DISPLAY"],
                    )
                    image.save(path, format="PNG")
                    screenshots.append({
                        "path": str(path.relative_to(ROOT)),
                        "width": width,
                        "height": height,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "capture": "Actual running Tk application; isolated empty registry",
                        "readings": "Unavailable; no device connected or simulated readings",
                    })
                read.assert_not_called()
            finally:
                app.close()
    manifest = {
        "captured_at_utc": datetime.now(UTC).isoformat(),
        "renderer": "Tk/Xvfb, authenticated local X display, Pillow screenshot capture",
        "network_calls": 0,
        "screenshots": screenshots,
    }
    evidence = ROOT / ".devtools" / "step147" / "screenshots.json"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

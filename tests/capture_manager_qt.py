"""Actual Qt Manager screenshots with disposable synthetic state and blocked I/O.

Use the approved Qt Python on a private authenticated Xvfb or offscreen display.
This helper never opens the user's registry or a real network connection.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer" / "manager"))
from device_registry import Registry, fingerprint
from qt_dashboard import ManagerBridge, load_window
from ssh_connection import Device
from system_monitor import UNITS, validate_report
from test_device_registry import synthetic_key

BADGE = "SYNTHETIC TEST DATA · NO DEVICE CONNECTION"
SIZES = (("desktop", 1440, 900), ("standard", 1280, 900),
         ("laptop", 1024, 768), ("compact", 900, 700),
         ("portrait", 720, 900), ("reduced", 720, 600))


def find_item(window, name):
    pending = [window.contentItem()]
    while pending:
        item = pending.pop()
        if item.objectName() == name:
            return item
        pending.extend(item.childItems())
    return window.findChild(QObject, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/screenshots/qt-manager-migration")
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    QQuickStyle.setStyle("Basic")
    app = QGuiApplication([sys.argv[0]])
    app.setFont(QFont("DejaVu Sans", 10))
    app.setQuitOnLastWindowClosed(False)
    frames = []
    warnings = []
    with tempfile.TemporaryDirectory(prefix="qt-manager-captures-") as temporary:
        private = Path(temporary)
        private.chmod(0o700)
        with patch("subprocess.run", side_effect=AssertionError("Process forbidden")) as run, \
             patch("subprocess.Popen", side_effect=AssertionError("Process forbidden")) as popen, \
             patch("socket.socket", side_effect=AssertionError("Network forbidden")) as socket, \
             patch("socket.getaddrinfo", side_effect=AssertionError("Resolution forbidden")) as lookup, \
             patch("connection_routes.ConnectionRoutes.inspect", side_effect=AssertionError("Transport forbidden")) as transport:
            registry = Registry(private / "registry")
            for name, value in (("Demo-A", 1), ("Demo-B", 2)):
                key = synthetic_key(value)
                registry.enroll(name, Device(name.lower()+".invalid", "synthetic"), key, fingerprint(key))
            bridge = ManagerBridge(registry, system_theme_resolver=lambda: "Light")
            bridge.routes.register_tailscale("Demo-A", "100.64.0.7")
            bridge.reload()
            bridge.setRoute("tailscale")
            engine = QQmlApplicationEngine()
            engine.warnings.connect(lambda items: warnings.extend(item.toString() for item in items))
            window = load_window(engine, bridge)
            if window is None:
                raise RuntimeError("Actual Manager QML did not load")
            # A capture-only Qt item keeps the synthetic label visible while
            # scrolling or opening a modal. It is absent from product runtime.
            badge_component = QQmlComponent(engine)
            badge_component.setData(b'''import QtQuick
Rectangle {
    width: parent ? Math.min(340, parent.width - 8) : 340; height: 20; radius: 3
    anchors.top: parent ? parent.top : undefined
    anchors.right: parent ? parent.right : undefined; anchors.margins: 4
    z: 100000000; color: "#725100"
    Text { anchors.centerIn: parent; text: "SYNTHETIC TEST DATA - NO DEVICE CONNECTION"
        textFormat: Text.PlainText; font.pixelSize: 10; font.bold: true; color: "#ffffff" }
}''', QUrl("synthetic-capture-only.qml"))
            badge = badge_component.createWithInitialProperties({"parent": window.contentItem()})
            if badge is None:
                raise RuntimeError("Synthetic capture label did not load")
            app.processEvents()
            try:
                def mark():
                    bridge.status = BADGE + " · local fixtures only"
                    bridge.changed.emit()

                def capture(name, width=1280, height=900, page="Overview", lower=False, wizard_label=None):
                    window.setWidth(width)
                    window.setHeight(height)
                    window.setProperty("collapsed", width < 980)
                    window.setProperty("selectedPage", page)
                    mark()
                    scroll = find_item(window, "overviewScroll")
                    scroll.setProperty("contentY", 0)
                    QTest.qWait(100)
                    if lower:
                        scroll.setProperty("contentY", max(0, scroll.property("contentHeight")-scroll.property("height")))
                    if wizard_label:
                        find_item(window, "enrollmentDialog").setProperty("title", "SYNTHETIC · " + wizard_label)
                    QTest.qWait(100)
                    if warnings:
                        raise RuntimeError("QML diagnostics: " + " | ".join(warnings))
                    if (window.width(), window.height()) != (width, height):
                        raise RuntimeError("Incorrect capture viewport")
                    path = output / (name+".png")
                    pixels = window.grabWindow()
                    if pixels.isNull() or not pixels.save(str(path), "PNG"):
                        raise RuntimeError("Actual Qt capture failed")
                    frames.append({"path":str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                                   "width":width, "height":height, "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                                   "synthetic":True, "captured_at_utc":datetime.now(UTC).isoformat()})

                data = validate_report({
                    "cpu_percent":18.4, "temperature_c":43.2,
                    "memory_total":4294967296, "memory_available":2684354560,
                    "storage_total":68719476736, "storage_available":42949672960,
                    "uptime_seconds":7200, "boot_target":"multi-user.target",
                    "services":dict.fromkeys(UNITS, "active"),
                })
                data["connection_route"] = "tailscale"
                data["services"] = dict(zip(UNITS, ("active", "inactive", "failed", "activating",
                                                    "unavailable", "not-installed", "unknown", "reloading")))
                for theme in ("Light", "Dark"):
                    bridge.setAppearance(theme)
                    bridge.deliver("monitoring", "Demo-A", "tailscale", data)
                    bridge.report_receipt = "Synthetic fixture · not a measurement"
                    for label, width, height in SIZES:
                        capture(theme.lower()+"-overview-"+label, width, height)
                    capture(theme.lower()+"-overview-panels", page="Overview", lower=True)
                    capture(theme.lower()+"-devices", page="Devices")
                    capture(theme.lower()+"-devices-compact", 720, 600, page="Devices")
                    capture(theme.lower()+"-settings", page="Settings")
                    bridge.deliver("connection", "Demo-A", "tailscale", {
                        "status":"CONNECTED", "connected":True, "connection_route":"tailscale",
                        "identity":{"hostname":"demo-a.invalid", "model":"Synthetic Raspberry Pi", "architecture":"aarch64"},
                    })
                    capture(theme.lower()+"-connection-result", page="Devices", lower=True)
                    bridge.openEnrollment()
                    for key, value in {"name":"Demo-C", "host":"demo-c.invalid", "username":"synthetic",
                                       "port":"22", "tailscale":"100.64.0.9",
                                       "public_key":synthetic_key(3), "expected":fingerprint(synthetic_key(3))}.items():
                        bridge.setField(key, value)
                    capture(theme.lower()+"-enrollment-details", page="Devices", wizard_label="1. Connection details")
                    bridge.advanceEnrollment()
                    bridge.previewFingerprint()
                    capture(theme.lower()+"-enrollment-trust", 720, 600, page="Devices", wizard_label="2. Verify server identity")
                    bridge.acknowledge(True)
                    bridge.advanceEnrollment()
                    capture(theme.lower()+"-enrollment-review", page="Devices", wizard_label="3. Review and save")
                    bridge.closeEnrollment()
                    bridge.report = None
                    bridge.report_receipt = ""
                    capture(theme.lower()+"-unavailable", page="Overview")
                for mock in (run, popen, socket, lookup, transport):
                    mock.assert_not_called()
            finally:
                bridge.close()
                window.close()
                engine.deleteLater()
                QTest.qWait(20)
                if warnings:
                    raise RuntimeError("QML diagnostics on teardown")
    result = {"renderer":"Actual production Qt Manager QQuickWindow.grabWindow",
              "screenshots":frames, "qml_warnings":warnings, "network_calls":0,
              "subprocess_calls":0, "transport_calls":0,
              "data_boundary":"Temporary synthetic registry only; no patient files, credentials or real device identifiers"}
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"captured":len(frames), "qml_warnings":len(warnings), "network_calls":0}))


if __name__ == "__main__":
    main()

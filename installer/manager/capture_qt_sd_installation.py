"""Capture production QML with inert synthetic metadata only; never scans media.

Run with existing Qt runtime and QT_QPA_PLATFORM=offscreen, --output /tmp/...
No SSH, accounts, root helper, live network, or real installation operation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import threading

from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QQmlComponent

from test_qt_sd_installation import QtSDInstallationTests
from test_qt_installation import wait


def capture(output):
    output.mkdir(parents=True, exist_ok=True)
    QtSDInstallationTests.setUpClass()
    captures = []
    for theme in ("Light", "Dark"):
        for compact in (False, True):
            # A completely fresh controller, registry, QML tree and backend for
            # each viewport. Never reset production one-use flags for captures.
            fixture = QtSDInstallationTests(methodName="test_method_and_card_selection_are_explicit_offline_without_registered_device")
            fixture.setUp()
            try:
                fixture.bridge.setAppearance(theme)
                fixture.window.resize(720 if compact else 1280, 600 if compact else 860)
                component = QQmlComponent(fixture.engine)
                component.setData(b'''import QtQuick
Rectangle {
    width: 1280; height: 32; color: "#6b27a8"; z: 10000
    Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 11
           text: "SYNTHETIC ONLY - no card / Pi / root / cloud operations" }
}''', "")
                badge = component.create()
                if badge is None:
                    raise RuntimeError("Synthetic provenance badge unavailable")
                badge.setParentItem(fixture.window.contentItem())
                badge.setParent(fixture.window)
                badge.setWidth(fixture.window.width())
                fixture.synthetic.target.update(root_mount="/synthetic/test-card/root", boot_mount="/synthetic/test-card/boot")
                scroll = fixture.item("installationScroll")

                def save(stage, anchor, expected, *, fixture=fixture, scroll=scroll, theme=theme, compact=compact):
                    QCoreApplication.processEvents()
                    if fixture.controller.sd_phase != expected:
                        raise RuntimeError("Capture state does not match its label")
                    if expected == "review" and (fixture.controller.sd_receipt or "Do not retry" in fixture.controller.message):
                        raise RuntimeError("Stale failure state in plan review")
                    item = fixture.item(anchor)
                    point = item.mapToItem(scroll, 0, 0)
                    scroll.setProperty("contentY", max(0, min(point.y() + scroll.property("contentY") - 40,
                        scroll.property("contentHeight") - scroll.height())))
                    QCoreApplication.processEvents()
                    from PySide6.QtTest import QTest
                    QTest.qWait(100)
                    filename = f"{theme.lower()}-{'compact-' if compact else ''}{stage}.png"
                    path = output / filename
                    if not fixture.window.grabWindow().save(str(path), "PNG"):
                        raise RuntimeError("Offscreen capture unavailable")
                    captures.append(dict(file=filename, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                         synthetic=True, phase=stage, controller_phase=expected,
                                         eject_status=fixture.controller.eject_status,
                                         message=fixture.controller.message, theme=theme,
                                         width=fixture.window.width(), height=fixture.window.height()))

                fixture.inspected()
                save("settings", "sdUsername", "idle")
                fixture.controller.submitCredentials("synthetic-website-user", "synthetic-web-password", "synthetic-maint-password")
                fixture.click("sdToReview")
                fixture.click("sdBuildPlan")
                wait(lambda fixture=fixture: not fixture.controller.busy)
                fixture.controller.confirmSdTarget(True)
                fixture.controller.consentFirstboot(True)
                save("plan-review", "sdBuildPlan", "review")
                fixture.synthetic.finish = threading.Event()
                fixture.click("sdPrepare")
                if not compact:
                    save("progress", "sdPrepare", "applying")
                fixture.synthetic.finish.set()
                wait(lambda fixture=fixture: not fixture.controller.busy)
                save("prepared-offline", "sdPrepare", "prepared-offline")
                if not compact:
                    save("pending-boot", "sdEjectStatus", "prepared-offline")
                if fixture.warnings:
                    raise RuntimeError("QML warnings in synthetic captures")
            finally:
                fixture.doCleanups()
    (output / "captures.json").write_text(json.dumps(dict(synthetic=True,
        production_qml="installer/manager/qml/Installation.qml",
        isolation="fresh registry/controller/QML per theme/viewport; native staging states only; no automatic eject",
        source_sha256={str(path.relative_to(Path(__file__).resolve().parents[2])):
            hashlib.sha256(path.read_bytes()).hexdigest() for path in (
                Path(__file__).resolve(), Path(__file__).with_name("qt_installation.py").resolve(),
                Path(__file__).with_name("qml").joinpath("Installation.qml").resolve())}, captures=captures), indent=2) + "\n")
    return captures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(dict(synthetic=True, captures=len(capture(args.output)))))

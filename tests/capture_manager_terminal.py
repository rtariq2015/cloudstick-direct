"""Capture actual production Qt/xterm with disposable synthetic loopback SSH.

Use the approved runtime, authenticated Xvfb and a disposable HOME. Set
CLOUDSTICK_REAL_TERMINAL_QT=1; never disable the Chromium sandbox. This helper
uses QQuickWindow.grabWindow, not a browser server or mocked terminal output.
It writes only to explicitly supplied output/manifest paths. No user registry,
real agent, device measurements, successful backups or original captures used.
"""
import argparse
import hashlib
import json
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'installer' / 'manager'))

import test_qt_terminal_e2e as support


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    try:
        support.require_capability()
    except unittest.SkipTest as error:
        print(json.dumps({'status': 'BLOCKED', 'reason': str(error), 'captured': 0}))
        return 2

    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent
    from PySide6.QtTest import QTest

    output = args.output.resolve()
    # Preserve the approved historical screenshots even if given a wrong path.
    historical = (ROOT / 'docs' / 'screenshots').resolve()
    if output == historical or output.is_relative_to(historical):
        raise ValueError('Choose a new private output directory; historical captures are protected')
    if args.manifest.resolve() == output or args.manifest.resolve().suffix != '.json':
        raise ValueError('Manifest must be a separate JSON file')
    names = [f'{theme}-{width}x{height}.png' for theme in ('light', 'dark')
             for width, height in support.SIZES]
    names += ['light-empty.png', 'dark-empty.png']
    names += ['light-paste-confirmation.png', 'dark-paste-confirmation.png']
    if args.manifest.exists() or any((output / name).exists() for name in names):
        raise FileExistsError('Refusing to overwrite existing capture evidence')
    frames = []
    with support.ManagerFixture(('bash',)) as rig:
        component = QQmlComponent(rig.engine)
        # Capture-only child: always visible in pixels, including small sizes.
        component.setData(b'''import QtQuick
Rectangle {
    width: parent ? Math.min(300, parent.width - 8) : 300
    height: 26; color: "#725100"; radius: 4; z: 100000000
    anchors.top: parent ? parent.top : undefined
    anchors.right: parent ? parent.right : undefined; anchors.margins: 4
    Text { anchors.centerIn: parent; text: "SYNTHETIC LOCAL SSH TEST"
        textFormat: Text.PlainText; color: "white"; font.pixelSize: 12; font.bold: true }
}''', QUrl.fromLocalFile(str(Path(__file__).resolve())))
        badge = component.createWithInitialProperties({'parent': rig.window.contentItem()})
        if badge is None:
            raise RuntimeError('Capture-only synthetic watermark did not load')
        # Keep Python ownership until engine/view destruction in the shared harness.
        rig.capture_badge = badge
        rig.capture_component = component

        def capture(name, width, height, theme, state):
            rig.bridge.setAppearance(theme)
            rig.window.setWidth(width)
            rig.window.setHeight(height)
            rig.window.setProperty('collapsed', width < 980)
            QTest.qWait(250)
            if rig.warnings:
                raise RuntimeError('Production QML diagnostics; capture not accepted')
            if (rig.window.width(), rig.window.height()) != (width, height):
                raise RuntimeError('Actual viewport dimensions differ from requested size')
            if state == 'connected-fixture':
                rig.wait_text('SYNTHETIC LOCAL SSH TEST')
                if rig.controller.panes[0].revoked:
                    raise RuntimeError('Synthetic session unexpectedly revoked')
            image = rig.window.grabWindow()
            if image.isNull() or (image.width(), image.height()) != (width, height):
                raise RuntimeError('Actual Qt capture missing or pixel dimensions differ')
            output.mkdir(parents=True, exist_ok=True)
            path = output / name
            if not image.save(str(path), 'PNG'):
                raise RuntimeError('Could not save actual Qt pixels')
            frames.append({
                'file': name, 'dimensions': {'width': image.width(), 'height': image.height()},
                'captureUTC': datetime.now(UTC).isoformat(),
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'theme': theme, 'state': state, 'synthetic': True,
                'scope': 'Disposable loopback SSH/Bash; no real device or metrics',
            })

        for theme in ('Light', 'Dark'):
            capture(f'{theme.lower()}-empty.png', 1280, 860, theme, 'no-session')
        rig.connect()
        # Literal typed shell command over actual xterm/OpenSSH, never exec/probe.
        rig.type("printf '\\nSYNTHETIC LOCAL SSH TEST\\nDisposable Bash shell only.\\n'")
        rig.key(support.Qt.Key_Return)
        rig.wait_text('Disposable Bash shell only.')
        for theme in ('Light', 'Dark'):
            for width, height in support.SIZES:
                capture(f'{theme.lower()}-{width}x{height}.png', width, height,
                        theme, 'connected-fixture')
        for theme in ('Light', 'Dark'):
            rig.bridge.setAppearance(theme)
            rig.window.setWidth(720)
            rig.window.setHeight(600)
            rig.app.clipboard().setText('SYNTHETIC-CANCEL-ONLY\n')
            rig.action('Paste')
            support.until(lambda: rig.controller.panes[0].state['pastePending'])
            capture(f'{theme.lower()}-paste-confirmation.png', 720, 600,
                    theme, 'paste-confirmation')
            rig.action('Cancel')
            support.until(lambda: not rig.controller.panes[0].state['pastePending'])
        rig.disconnect()

    # Publish a successful manifest only after SSH, helpers, trust and Qt cleanup.
    result = {
        'status': 'CAPTURED', 'captureUTC': datetime.now(UTC).isoformat(),
        'renderer': 'Production Manager/load_window + actual xterm + QQuickWindow.grabWindow',
        'syntheticScope': 'Generated keys/new agent/disposable registry and loopback Bash SSH only',
        'watermark': support.BADGE, 'frames': frames, 'count': len(frames),
        'authenticationEvidence': 'unconfirmed (product status; fixture is independently observed)',
        'externalDeviceConnections': 0, 'execRequests': 0, 'forwardRequests': 0,
        'cleanupVerified': True, 'qmlWarnings': 0,
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    with args.manifest.open('x') as handle:
        handle.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': 'CAPTURED', 'captured': len(frames)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

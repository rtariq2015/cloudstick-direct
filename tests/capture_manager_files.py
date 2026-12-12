"""Actual production Qt pixels with A's disposable loopback SFTP fixture only.

Run with the approved Python, CLOUDSTICK_REAL_FILES_QT=1, private HOME/TMPDIR,
cleared agent/registry overrides and existing authenticated Xvfb. Root coordinator
owns execution/review. No fabricated readings, AI images or production data.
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
import test_qt_files_e2e as support


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--manifest', required=True, type=Path)
    args = parser.parse_args()
    try:
        support.require_capability()
    except unittest.SkipTest as error:
        print(json.dumps(dict(status='UNVERIFIED', captured=0, reason=str(error))))
        return 2
    from PySide6.QtCore import QPointF, QUrl
    from PySide6.QtQml import QQmlComponent
    from PySide6.QtTest import QTest

    output, manifest = args.output.resolve(), args.manifest.resolve()
    if output.exists() or manifest.exists():
        raise FileExistsError('Choose new capture evidence paths; never overwrite')
    if output.is_relative_to(ROOT / 'docs') or manifest.is_relative_to(ROOT / 'docs'):
        raise ValueError('Use a private new evidence directory; coordinator publishes reviewed captures')
    frames = []
    with support.FilesFixture() as rig:
        component = QQmlComponent(rig.engine)
        component.setData(b'''import QtQuick
Rectangle {
    width: parent ? Math.min(310, parent.width - 8) : 310
    height: 28; color: "#725100"; radius: 4; z: 100000000
    anchors.top: parent ? parent.top : undefined
    anchors.right: parent ? parent.right : undefined; anchors.margins: 4
    Text { anchors.centerIn: parent; text: "SYNTHETIC LOCAL SFTP TEST"
        textFormat: Text.PlainText; color: "white"; font.pixelSize: 12; font.bold: true }
}''', QUrl.fromLocalFile(str(Path(__file__).resolve())))
        badge = component.createWithInitialProperties({'parent': rig.window.contentItem()})
        if badge is None:
            raise RuntimeError('Synthetic fixture watermark did not load')
        rig.capture_component, rig.capture_badge = component, badge
        def capture(name, theme='Light', width=1280, height=900, target=None):
            rig.bridge.setAppearance(theme)
            rig.window.setWidth(width)
            rig.window.setHeight(height)
            rig.window.setProperty('collapsed', width < 980)
            QTest.qWait(80)
            scroll = rig.find('filesScroll')
            scroll.setProperty('contentY', 0)
            if target:
                point = rig.find(target).mapToItem(scroll, QPointF(0, 0))
                scroll.setProperty('contentY', max(0, min(point.y(), scroll.property('contentHeight') - scroll.height())))
            QTest.qWait(100)
            if rig.warnings:
                raise RuntimeError('QML diagnostics; captures are not qualified')
            image = rig.window.grabWindow()
            if image.isNull() or (image.width(), image.height()) != (width, height):
                raise RuntimeError('Actual window pixels/dimensions unavailable')
            output.mkdir(parents=True, mode=0o700, exist_ok=True)
            path = output / (name + '.png')
            if path.exists() or not image.save(str(path), 'PNG'):
                raise RuntimeError('Refused duplicate or failed actual capture')
            frames.append(dict(file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                               theme=theme, width=width, height=height,
                               captured_at=datetime.now(UTC).isoformat(),
                               state=name, synthetic=True, focus=target))
        rig.find('filesStartFolder').setProperty('text', rig.fixture.remote_home)
        for theme in ('Light', 'Dark'):
            capture(theme.lower() + '-disconnected', theme)
            capture(theme.lower() + '-start-folder-720x600', theme, 720, 600, 'filesStartFolder')
        rig.connect(rig.fixture.remote_home)
        rig.click('filesAuthorize')
        support.until(lambda: bool(rig.controller.plan))
        for theme in ('Light', 'Dark'):
            capture(theme.lower() + '-workspace-confirmation', theme, 720, 600)
        rig.confirm()
        support.until(lambda: rig.controller.writable)
        rig.controller.navigate('remote', rig.controller.workspace)
        support.until(lambda: not rig.controller.panes['remote']['loading'])
        workspace, received = rig.transfer_pair()
        # These assertions precede every successful completed-transfer capture.
        if ((workspace / 'upload.txt').read_bytes() != rig.payload or (received / 'upload.txt').read_bytes() != rig.payload or
                (workspace / 'folder/nested.txt').read_bytes() != b'SYNTHETIC nested\n' or
                (received / 'folder/nested.txt').read_bytes() != b'SYNTHETIC nested\n' or
                not (workspace / 'folder/empty').is_dir() or not (received / 'folder/empty').is_dir()):
            raise RuntimeError('Actual bidirectional transfer bytes not verified')
        rig.refresh('local')
        rig.refresh('remote')
        for theme in ('Light', 'Dark'):
            for width, height in support.SIZES:
                capture(f'{theme.lower()}-{width}x{height}-local', theme, width, height)
                if width < 1000:
                    capture(f'{theme.lower()}-{width}x{height}-remote', theme, width, height, 'remotePane')
                capture(f'{theme.lower()}-{width}x{height}-queue', theme, width, height, 'filesQueueTitle')
        rig.controller.navigate('local', str(rig.local))
        support.until(lambda: not rig.controller.local_busy)
        rig.select('local', 'upload.txt')
        rig.plan('upload', conflict='replace')
        for theme in ('Light', 'Dark'):
            capture(theme.lower() + '-overwrite-confirmation', theme, 720, 600)
        rig.controller.dismissPlan()
        # An actual backend refusal, never a fabricated display error.
        rig.controller.navigate('remote', '/nonexistent-synthetic')
        support.until(lambda: not rig.controller.panes['remote']['loading'])
        for theme in ('Light', 'Dark'):
            capture(theme.lower() + '-actual-error', theme, 720, 600)
        rig.controller.navigate('remote', rig.controller.workspace)
        support.until(lambda: not rig.controller.panes['remote']['loading'])
        rig.fixture.faults.add('stall-read')
        rig.select('remote', 'upload.txt')
        fresh = rig.local / 'cancelled-destination'
        fresh.mkdir()
        rig.controller.navigate('local', str(fresh))
        support.until(lambda: not rig.controller.local_busy)
        rig.plan('download')
        job_id = rig.enqueue_confirm()
        for theme in ('Light', 'Dark'):
            capture(theme.lower() + '-actual-active-queue', theme, 720, 600, 'filesQueueTitle')
        rig.controller.cancel(job_id)
        support.until(lambda: rig.controller.jobs[job_id]['state'] in ('cancelled', 'failed', 'unknown'))
        capture('light-cancelled-queue', 'Light', 720, 600, 'filesQueueTitle')
    # Write successful manifest only after all fixture/Qt cleanup completed.
    manifest.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    manifest.write_text(json.dumps(dict(status='CAPTURED', watermark=support.BADGE,
        renderer='Production Manager/load_window + native Files.qml + QQuickWindow.grabWindow',
        scope='Synthetic disposable localhost Qt/OpenSSH/SFTP only; no hardware acceptance',
        captured_at=datetime.now(UTC).isoformat(), frames=frames, count=len(frames)), indent=2) + '\n')
    print(json.dumps(dict(status='CAPTURED', count=len(frames))))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

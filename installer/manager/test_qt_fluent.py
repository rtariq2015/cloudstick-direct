"""Actual Fluent QML with disposable registry/transport doubles only."""
import unittest

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QGuiApplication, QColor
from PySide6.QtQml import QQmlEngine, QQmlExpression
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

import test_qt_installation as legacy
import test_qt_sd_installation as sd


class FluentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        QQuickStyle.setStyle('FluentWinUI3')
        legacy.APP = QGuiApplication.instance() or QGuiApplication([])
        legacy.APP.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.f = sd.QtSDInstallationTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def expression(self, obj, text):
        q = QQmlExpression(QQmlEngine.contextForObject(obj), obj, text)
        value = q.evaluate()[0]
        self.assertFalse(q.hasError(), q.error().toString())
        return value

    def test_rendered_primary_foreground_is_valid_and_contrasting_in_both_themes(self):
        self.f.window.setProperty('selectedPage', 'Home')
        button = next(i for i in legacy.items(self.f.window.contentItem())
                      if i.property('text') == 'Get started' and i.property('emphasis') is True)
        for theme, expected in [('Light', '#ffffff'), ('Dark', '#102536')]:
            self.f.bridge.setAppearance(theme)
            QTest.qWait(130)  # Finish only the declared 100ms presentation animation.
            label = button.property('contentItem')
            self.assertEqual(label.property('color'), QColor(expected))
            self.assertTrue(label.property('color').isValid())
            image = self.f.window.grabWindow()
            ratio = image.width() / self.f.window.width()
            point = label.mapToItem(self.f.window.contentItem(), 0, 0)
            hits = sum(image.pixelColor(x, y) == QColor(expected)
                       for x in range(int(point.x()*ratio), int((point.x()+label.width())*ratio))
                       for y in range(int(point.y()*ratio), int((point.y()+label.height())*ratio)))
            self.assertGreater(hits, 4, 'Foreground must actually appear in captured pixels')

    def test_compact_keyboard_focus_keeps_credentials_in_view(self):
        self.f.window.resize(720, 600)
        self.f.inspected()
        username = self.f.item('sdUsername')
        username.forceActiveFocus()
        QCoreApplication.processEvents()
        self.assertTrue(username.hasActiveFocus())
        self.assertEqual(self.expression(username, 'background.border.width'), 2)
        QTest.keyClick(self.f.window, Qt.Key_Tab)
        QTest.qWait(20)
        field = self.f.item('sdPassword')
        self.assertTrue(field.hasActiveFocus())
        body = self.f.item('installationScroll')
        point = field.mapToItem(body, 0, 0)
        self.assertGreaterEqual(point.y(), 0)
        self.assertLessEqual(point.y()+field.height(), body.height())
        self.assertNotIn('sd-apply', [a for a, _ in self.f.synthetic.calls])

    def test_stepper_has_one_numbering_scheme_and_current_stage(self):
        self.f.inspected()
        self.assertIn('3 of 5', self.f.item('installStepTitle').property('text'))
        buttons = [i for i in legacy.items(self.f.window.contentItem())
                   if i.property('text') == 'Settings' and i.property('emphasis') is not None]
        self.assertTrue(any(i.property('emphasis') is True for i in buttons))
        self.assertFalse(any(i.property('text') == '2 · Settings'
                             for i in legacy.items(self.f.window.contentItem())))

    def test_browsing_all_pages_is_offline_and_never_installs_or_checks_devices(self):
        for theme in ['Light', 'Dark']:
            self.f.bridge.setAppearance(theme)
            for name in ['Home','Overview','Devices','Installation','Backup','Files','Services','Terminal','Diagnostics','Updates','Settings']:
                self.f.window.setProperty('selectedPage', name)
                QCoreApplication.processEvents()
                self.assertEqual(self.f.window.property('selectedPage'), name)
        self.assertEqual(self.f.synthetic.calls, [])
        self.assertFalse(self.f.bridge.busy)
        self.assertEqual(self.f.warnings, [])

    def test_diagnostic_summary_export_and_selection_invalidation(self):
        import setup_diagnostics
        import test_setup_diagnostics
        self.f.window.setProperty('selectedPage', 'Diagnostics')
        self.f.bridge.deliver('diagnostics', self.f.bridge.name(), 'local',
                              setup_diagnostics.validate_report(test_setup_diagnostics.fixture()))
        QCoreApplication.processEvents()
        state = self.f.bridge.state
        self.assertNotIn('could not complete', self.f.bridge.result)
        self.assertTrue(state['canExportDiagnostics'])
        self.assertEqual(len(state['diagnosticRows']), 10)
        self.f.bridge.exportDiagnostics()
        self.assertEqual(len(list(self.f.bridge.registry.directory.glob('cloudstick-support-*.json'))), 1)
        self.f.bridge.invalidate()
        self.assertFalse(self.f.bridge.state['canExportDiagnostics'])
        self.assertEqual(self.f.bridge.state['diagnosticRows'], [])
        self.assertEqual(self.f.warnings, [])


if __name__ == '__main__':
    unittest.main()

"""Production GUI wiring from one release to approved synthetic card preparation."""
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QObject, QCoreApplication, Qt
from PySide6.QtTest import QTest

import test_qt_installation as legacy
import test_qt_sd_installation as sd
from test_qt_updates import Client


class ProductFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sd.QtSDInstallationTests.setUpClass()

    def setUp(self):
        self.f=sd.QtSDInstallationTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.updates=self.f.bridge.update_controller
        self.updates.client_factory=Client
        self.updates.version_reader=lambda:'0.7.0~rc2'
        self.updates.compare=lambda a,b:False
        self.updates.compatibility_reader=Mock(return_value=True)

    def button(self,name):
        return next(i for i in legacy.items(self.f.window.contentItem()) if i.objectName()==name and i.isVisible())

    def download(self):
        self.button('checkProductRelease').clicked.emit();legacy.wait(lambda:not self.updates.busy)
        self.button('downloadProductRelease').clicked.emit();legacy.wait(lambda:not self.updates.busy)

    def test_one_product_through_protected_review_and_synthetic_preparation(self):
        self.assertFalse(self.f.item('installationWorkspace').property('advancedPackage'))
        self.assertFalse(self.f.item('installReleaseSelection').isVisible())
        self.button('startSdSetup').clicked.emit()
        legacy.wait(lambda: not self.updates.busy)
        self.assertTrue(self.updates.state['canUse'])
        self.assertTrue(self.f.controller.state['verified'])
        self.assertIsNotNone(self.f.controller.product_bundle)
        self.assertEqual(self.f.controller.step, 1)
        QCoreApplication.processEvents()
        self.f.click('sdScan');legacy.wait(lambda:not self.f.controller.busy)
        self.f.controller.selectCard(self.f.synthetic.target['id'])
        self.f.click('sdInspect');legacy.wait(lambda:not self.f.controller.busy)
        self.f.click('sdToSettings')
        self.f.controller.submitCredentials('synthetic','synthetic-web-password','synthetic-maint-password')
        self.f.click('sdToReview');self.f.click('sdBuildPlan');legacy.wait(lambda:not self.f.controller.busy)
        self.assertTrue(self.f.controller.state['sd']['planReady'],self.f.controller.message)
        self.assertEqual(self.f.controller.sd_plan['schema'],3)
        self.assertFalse(self.f.controller.state['sd']['canApply'])
        self.f.controller.confirmSdTarget(True)
        self.assertFalse(self.f.controller.state['sd']['canApply'])
        self.f.controller.consentFirstboot(True)
        self.f.click('sdPrepare');legacy.wait(lambda:not self.f.controller.busy)
        self.assertEqual(self.f.controller.state['sd']['phase'],'prepared-offline')
        self.assertFalse(self.f.controller.sd_receipt['commissioned'])
        self.assertEqual([a for a,_ in self.f.synthetic.calls].count('sd-apply'),1)
        self.assertEqual(self.f.warnings,[])

    def test_actual_update_dialog_cancels_and_rejects_changed_approval_identity(self):
        self.updates.version_reader=lambda:'0.7.0~rc1'
        self.updates.compare=lambda a,b:True
        self.f.window.setProperty('selectedPage','Updates');QCoreApplication.processEvents()
        self.download()
        button=self.button('approveLaptopUpdate')
        with patch.object(self.updates,'start') as start:
            button.clicked.emit();QCoreApplication.processEvents()
            dialog=next(d for d in self.f.window.findChildren(QObject,'laptopUpdateConsent') if d.property('visible'))
            before=dialog.property('identity');dialog.reject();start.assert_not_called()
            button.clicked.emit();QCoreApplication.processEvents()
            self.updates.descriptor['manifest_sha256']='changed'
            dialog.accept();start.assert_not_called()
            self.updates.descriptor['manifest_sha256']=before
            button.clicked.emit();QCoreApplication.processEvents();dialog.accept()
            self.assertEqual(start.call_args.args[0],'install')
            start.assert_called_once()
        self.assertEqual(self.f.warnings,[])

    def test_pending_laptop_recovery_overrides_setup_and_blocks_device_dispatch(self):
        self.updates.recovery=True;self.updates.changed.emit();QCoreApplication.processEvents()
        self.assertTrue(self.f.window.property('updateBlocked'))
        self.f.window.setProperty('selectedPage','Installation');QCoreApplication.processEvents()
        self.assertEqual(self.f.window.property('selectedPage'),'Updates')
        self.assertFalse(self.f.item('installationWorkspace').isEnabled())
        before=list(self.f.synthetic.calls)
        self.f.controller.start('sd-discover',{})
        self.assertFalse(self.f.controller.busy)
        self.assertEqual(self.f.synthetic.calls,before)
        terminal=self.f.bridge.terminal_controller
        with patch.object(terminal,'factory') as factory:
            terminal.connectTailscale('synthetic','local',self.f.bridge.authentication)
            factory.assert_not_called()
        files=self.f.bridge.files_controller
        with patch.object(files,'factory') as factory:
            files.connectDevice('synthetic','local',self.f.bridge.authentication,'/synthetic')
            factory.assert_not_called()
        self.updates.recovery=False;self.updates.changed.emit()
        self.f.window.setProperty('selectedPage','Installation');QCoreApplication.processEvents()
        self.assertEqual(self.f.window.property('selectedPage'),'Installation')
        self.assertTrue(self.f.item('installationWorkspace').isEnabled())
        self.assertEqual(self.f.warnings,[])

    def test_compact_keyboard_focus_reveals_update_preferences(self):
        self.f.window.resize(720,600)
        self.f.window.setProperty('selectedPage','Updates');QCoreApplication.processEvents()
        self.f.item('updatePreferences').setProperty('expanded', True)
        QCoreApplication.processEvents()
        first=self.button('automaticProductChecks');last=self.button('automaticProductDownloads')
        first.forceActiveFocus();QTest.keyClick(self.f.window,Qt.Key_Tab);QTest.qWait(30)
        self.assertTrue(last.hasActiveFocus())
        viewport=self.f.item('overviewScroll')
        point=last.mapToItem(viewport,0,0)
        self.assertGreaterEqual(point.y(),0)
        self.assertLessEqual(point.y()+last.height(),viewport.height())

    def test_compact_start_and_next_action_are_visible(self):
        self.f.window.resize(720,600);QCoreApplication.processEvents()
        self.f.item('installationWorkspace').setProperty('sdSection', 2)
        button = self.button('startSdSetup')
        point = button.mapToItem(self.f.window.contentItem(), 0, 0)
        self.assertGreaterEqual(point.y(), 0)
        self.assertLessEqual(point.y() + button.height(), 600)
        button.clicked.emit()
        legacy.wait(lambda: not self.updates.busy)
        button = self.button('sdScan')
        button.forceActiveFocus()
        QTest.qWait(30)
        viewport = self.f.item('installationWorkspace')
        point = button.mapToItem(viewport, 0, 0)
        self.assertGreaterEqual(point.y(), 0)
        self.assertLessEqual(point.y() + button.height(), viewport.height())


if __name__=='__main__':unittest.main()

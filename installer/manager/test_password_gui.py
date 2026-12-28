"""Actual Tk tests; run under coordinator's authenticated disposable Xvfb display."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard import Dashboard
from device_integration import Completion
from device_registry import Registry, fingerprint
from ssh_auth import KEY, PASSWORD
from ssh_askpass import PasswordDialog, presentation_text
from ssh_connection import Device
from test_device_registry import synthetic_key


class PasswordGUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.display_probe = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest("Authenticated Tk display unavailable; coordinator must run GUI tests") from error
        cls.display_probe.destroy()

    def setUp(self):
        self.root = tk.Tk()
        self.app = None
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.finish)

    def finish(self):
        if self.app:
            self.app.close()
        else:
            self.root.destroy()
        self.temp.cleanup()

    def dashboard(self):
        registry = Registry(Path(self.temp.name)/"registry")
        for name, value in (("One", 1), ("Two", 2)):
            key = synthetic_key(value)
            registry.enroll(name, Device(name.lower()+".invalid"), key, fingerprint(key))
        self.app = Dashboard(self.root, registry, system_theme_resolver=lambda: "Light")
        self.root.update()
        return self.app

    def test_masked_input_keyboard_cancel_empty_and_bounds(self):
        dialog = PasswordDialog(self.root)
        self.assertTrue(dialog.entry.cget("show"))
        dialog.submit()
        self.assertFalse(dialog.accepted)
        dialog.entry.insert(0, "synthetic-only")
        dialog.submit()
        self.assertTrue(dialog.accepted)
        dialog.cancel()
        self.assertFalse(dialog.accepted)
        self.assertEqual(dialog.entry.get(), "")
        dialog.entry.insert(0, "a"*1025)
        self.assertEqual(dialog.entry.get(), "")
        self.assertTrue(self.root.bind("<Return>"))
        self.assertTrue(self.root.bind("<Escape>"))

    def test_prompt_timeout_and_parent_loss_clear_input(self):
        callbacks = []
        with patch.object(self.root, "after", side_effect=lambda delay, callback: callbacks.append((delay, callback))):
            dialog = PasswordDialog(self.root)
        dialog.entry.insert(0, "synthetic-only")
        next(callback for delay, callback in callbacks if delay == 60000)()
        self.assertEqual(dialog.entry.get(), "")
        dialog.entry.insert(0, "synthetic-only")
        with patch("ssh_askpass.os.getppid", return_value=1):
            dialog.check_parent()
        self.assertEqual(dialog.entry.get(), "")
        self.assertFalse(dialog.accepted)

    def test_website_prompt_distinguishes_pi_and_browser_password(self):
        label = presentation_text("website", "TestPi")
        self.assertIn("TestPi", label)
        self.assertIn("website password later in the browser", label)
        self.assertNotIn("bad", presentation_text("website", "bad\nname"))
        dialog = PasswordDialog(self.root, purpose="website", device="TestPi")
        self.root.update_idletasks()
        self.assertLess(self.root.winfo_reqwidth(), 500)
        self.assertLess(self.root.winfo_reqheight(), 340)
        self.assertEqual(dialog.entry.cget("show"), "•")

    def test_prompt_themes_and_compact_size_no_server_prompt(self):
        for dark in (False, True):
            window = tk.Toplevel(self.root)
            dialog = PasswordDialog(window, dark)
            window.update_idletasks()
            self.assertLess(window.winfo_reqwidth(), 500)
            self.assertLess(window.winfo_reqheight(), 300)
            self.assertEqual(window.cget("background"), "#182536" if dark else "#ffffff")
            self.assertEqual(dialog.entry.cget("show"), "•")
            window.destroy()

    def test_shared_session_selection_no_network_and_both_themes(self):
        with patch("subprocess.Popen", side_effect=AssertionError("No process on selection")) as process, patch("subprocess.run", side_effect=AssertionError("No network on selection")) as run:
            app = self.dashboard()
            self.assertEqual(app.authentication.get(), KEY)
            self.assertEqual(app.auth_choice.cget("textvariable"), app.devices_page.auth_choice.cget("textvariable"))
            for theme in ("Dark", "Light"):
                app.appearance_var.set(theme)
                app.change_appearance()
                for size in ("760x700", "1280x900"):
                    self.root.geometry(size)
                    app.authentication.set(PASSWORD)
                    app.show_page("Devices")
                    self.root.update()
                    self.assertEqual(app.devices_page.auth_choice.get(), PASSWORD)
                    app.show_page("Overview")
                    self.root.update()
                    self.assertEqual(app.auth_choice.get(), PASSWORD)
                    self.assertLess(app.auth_choice.winfo_reqwidth(), 400)
                    app.authentication.set(KEY)
            process.assert_not_called()
            run.assert_not_called()

    def pending(self, action):
        app = self.app
        # Freeze work rather than launching it; exercise real completion validity.
        with patch("device_integration.threading.Thread") as thread:
            action()
        self.assertIsNotNone(app.jobs.pending)
        return app.jobs.pending[0], thread.call_args.kwargs["target"]

    def test_stale_auth_device_route_results_discarded_and_prompt_cancelled(self):
        app = self.dashboard()
        for change in (lambda: app.authentication.set(KEY), lambda: app.device.set("Two"), lambda: app.mode.set("local")):
            app.device.set("One")
            app.mode.set("automatic")
            app.authentication.set(PASSWORD)
            token, _ = self.pending(app.refresh)
            session = app.password_session
            change()
            self.assertTrue(session.cancelled)
            with patch.object(app, "apply_report") as apply:
                app.jobs.complete(Completion(token, {"status": "MONITORING_COMPLETE"}))
                apply.assert_not_called()
            self.assertFalse(app.busy)

    def test_route_storage_change_discards_queued_result(self):
        app = self.dashboard()
        token, _ = self.pending(app.refresh)
        app.routes.register_tailscale(app.device.get(), "100.64.0.1")
        with patch.object(app, "apply_report") as apply:
            app.jobs.complete(Completion(token, {"status": "MONITORING_COMPLETE"}))
            apply.assert_not_called()

    def test_password_actions_pass_selected_probe_session(self):
        app = self.dashboard()
        app.authentication.set(PASSWORD)
        for action in (app.refresh, lambda: app.devices_page.check("connection"), lambda: app.devices_page.check("compatibility")):
            token, work = self.pending(action)
            with patch.object(app.routes, "inspect", return_value={"status": "AUTHENTICATION_REQUIRED"}) as inspect:
                work()
                self.assertEqual(inspect.call_args.kwargs["authentication"], PASSWORD)
                self.assertIs(inspect.call_args.kwargs["password_session"], app.password_session)
            app.jobs.complete(Completion(token, {"status": "AUTHENTICATION_REQUIRED"}))

    def test_password_enrollment_and_route_save_remain_offline(self):
        app = self.dashboard()
        app.authentication.set(PASSWORD)
        with patch("subprocess.run", side_effect=AssertionError("Offline enrollment")) as run, patch("subprocess.Popen", side_effect=AssertionError("Offline enrollment")) as popen:
            app.devices_page.open_wizard()
            wizard = app.devices_page.wizard
            key = synthetic_key(3)
            for name, value in (("name", "Three"), ("host", "three.invalid"), ("public_key", key), ("expected", fingerprint(key))):
                wizard.vars[name].set(value)
            wizard.ack.set(True)
            for _ in range(3):
                wizard.advance()
            self.assertTrue(wizard.closed)
            app.devices_page.route_address.set("100.64.0.3")
            app.devices_page.save_route()
            self.assertEqual(app.routes.get_tailscale("Three"), "100.64.0.3")
            self.assertEqual(app.authentication.get(), PASSWORD)
            run.assert_not_called()
            popen.assert_not_called()

    def test_close_cancels_pending_password_session(self):
        app = self.dashboard()
        app.authentication.set(PASSWORD)
        self.pending(app.refresh)
        session = app.password_session
        app.close()
        self.assertTrue(session.cancelled)
        self.assertTrue(app.closed)


if __name__ == "__main__":
    unittest.main(verbosity=2)

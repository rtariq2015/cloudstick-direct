"""Synthetic integration with real private storage; no SSH or Avahi execution.

python3 -B test_device_integration.py --non-gui
xvfb-run -a python3 -B test_device_integration.py  # includes actual Tk cases
"""
import json
import queue
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import compatibility
import discovery
from connection_routes import ConnectionRoutes
from dashboard import Dashboard
from device_integration import (
    Completion,
    FormError,
    UIJobs,
    connection_details,
    identity_context,
    message,
    prepare_enrollment,
    read_enrollment_key,
    save_enrollment,
)
from device_registry import EnrollmentBlocked, Registry, fingerprint
from ssh_connection import Device, inspect_device
from test_compatibility import fixture as compatibility_fixture
from test_device_registry import synthetic_key
from test_system_monitor import fixture as monitor_fixture

IDENTITY = {"hostname": "synthetic", "model": "Raspberry Pi Zero 2 W", "architecture": "aarch64"}


class StorageFixture:
    def storage(self):
        self.temp = tempfile.TemporaryDirectory(prefix="devices-test-")
        self.addCleanup(self.temp.cleanup)
        self.registry = Registry(Path(self.temp.name)/"registry")
        self.routes = ConnectionRoutes(self.registry)

    def draft(self, name="Synthetic", host="synthetic.invalid", value=1, tailscale=""):
        key = synthetic_key(value)
        return prepare_enrollment(name, host, "pi", "22", tailscale, key, fingerprint(key), True)

    def enroll(self, name="Synthetic", host="synthetic.invalid", value=1, tailscale=""):
        draft = self.draft(name, host, value, tailscale)
        self.assertTrue(save_enrollment(self.registry, self.routes, draft)[0])
        return draft


class EnrollmentTests(StorageFixture, unittest.TestCase):
    def setUp(self):
        self.storage()
        self.block = patch("subprocess.run", side_effect=AssertionError("No live subprocess"))
        self.dispatch = self.block.start()
        self.addCleanup(self.block.stop)

    def tearDown(self):
        self.dispatch.assert_not_called()

    def test_manual_persistent_registration_defaults_no_probe(self):
        draft = self.enroll()
        self.assertEqual(draft.device, Device("synthetic.invalid"))
        second = Registry(self.registry.directory)
        self.assertEqual(second.names(), ["Synthetic"])
        self.assertEqual(second.get("Synthetic")["fingerprint"], draft.expected)

    def test_enrollment_key_lookup_is_bounded_and_rejects_ambiguous_results(self):
        endpoint = Device("100.64.0.9", "pi", 2222)
        key = synthetic_key()
        line = f"[100.64.0.9]:2222 {key}\n"
        with patch("device_integration.run_bounded_probe") as probe:
            probe.return_value = subprocess.CompletedProcess([], 0, "# SSH\n" + line + line, "")
            self.assertEqual(read_enrollment_key(endpoint), key)
            probe.assert_called_once_with(
                ["/usr/bin/ssh-keyscan", "-4", "-T", "4", "-p", "2222", "-t", "ed25519", "100.64.0.9"],
                timeout=6, output_limit=8192)
            probe.return_value = subprocess.CompletedProcess([], 0, line + "other " + synthetic_key(2), "")
            self.assertEqual(read_enrollment_key(endpoint), "")

    def test_verified_enrollment_keeps_both_addresses_atomic(self):
        self.enroll(tailscale="100.64.0.7")
        key = synthetic_key(2)
        with self.assertRaises(EnrollmentBlocked):
            self.registry.enroll("Second", Device("different.invalid"), key, fingerprint(key),
                                 private_address="100.64.0.7")
        self.assertEqual(self.registry.names(), ["Synthetic"])
        self.assertEqual(self.routes.get_tailscale("Synthetic"), "100.64.0.7")

        self.enroll(name="Second", host="different.invalid", value=2)
        with self.assertRaises(EnrollmentBlocked):
            self.routes.find_enrollment(Device("different.invalid"), "100.64.0.7")

    def test_independent_ack_required_no_registration(self):
        key = synthetic_key()
        with self.assertRaisesRegex(FormError, "independent"):
            prepare_enrollment("A", "a.invalid", "pi", "22", "", key, fingerprint(key), False)
        self.assertEqual(self.registry.names(), [])

    def test_mismatch_invalid_key_no_input_echo(self):
        for key, expected in ((synthetic_key(), fingerprint(synthetic_key(2))), ("PRIVATE SECRET", "SECRET")):
            with self.subTest(key_valid=key.startswith("ssh-")):
                with self.assertRaises(FormError) as error:
                    prepare_enrollment("A", "a.invalid", "pi", "22", "", key, expected, True)
                self.assertNotIn("SECRET", str(error.exception))
        self.assertEqual(self.registry.names(), [])

    def test_non_ascii_fingerprint_rejected_as_field_error(self):
        with self.assertRaisesRegex(FormError, "Expected fingerprint"):
            prepare_enrollment("A", "a.invalid", "pi", "22", "", synthetic_key(), "SHA256:é", True)
        self.assertEqual(self.registry.names(), [])

    def test_invalid_ports_bounded(self):
        for port in ("0", "65536", "-1", "22.0", "", " 22", "999999999999"):
            with self.subTest(port=port), self.assertRaisesRegex(FormError, "SSH port"):
                connection_details("A", "a.invalid", "pi", port)
        self.assertEqual(connection_details("A", "a.invalid", "pi", "2222")[1].port, 2222)

    def test_invalid_address_username_name(self):
        for args, field in ((("bad name", "a.invalid", "pi"), "Name"),
                            (("A", "a.invalid;secret", "pi"), "Address"),
                            (("A", "a.invalid", "root;secret"), "SSH username")):
            with self.subTest(field=field), self.assertRaisesRegex(FormError, field):
                connection_details(*args)

    def test_optional_private_address_prevalidated(self):
        for address in ("192.0.2.1", "https://a.invalid", "bad.ts.net", "synthetic.invalid"):
            with self.subTest(address=address), self.assertRaises(FormError):
                self.draft(tailscale=address)
        self.assertEqual(self.registry.names(), [])

    def test_private_magicdns_and_ip_persist_unverified(self):
        self.enroll(tailscale="100.64.0.7")
        self.assertEqual(self.routes.get_tailscale("Synthetic"), "100.64.0.7")
        result = self.routes.register_tailscale("Synthetic", "synthetic.testnet.ts.net")
        self.assertEqual(result["status"], "ROUTE_SAVED_UNVERIFIED")

    def test_partial_failure_retains_registration_retry_route_only(self):
        draft = self.draft(tailscale="100.64.0.7")
        with patch.object(self.routes, "register_tailscale", side_effect=OSError("PRIVATE")):
            saved, text = save_enrollment(self.registry, self.routes, draft)
        self.assertTrue(saved)
        self.assertIn("NOT saved", text)
        self.assertNotIn("PRIVATE", text)
        self.assertEqual(self.registry.names(), [draft.name])
        self.assertIsNone(self.routes.get_tailscale(draft.name))
        self.routes.register_tailscale(draft.name, draft.tailscale)
        self.assertEqual(self.routes.get_tailscale(draft.name), draft.tailscale)

    def test_duplicate_name_endpoint_key_rejected(self):
        self.enroll()
        for draft in (self.draft(value=2, host="other.invalid"), self.draft("Other", value=2),
                      self.draft("Other", "other.invalid")):
            saved, text = save_enrollment(self.registry, self.routes, draft)
            self.assertFalse(saved)
            self.assertIn("not saved", text)
        self.assertEqual(self.registry.names(), ["Synthetic"])

    def test_discovered_candidate_only_validated_target(self):
        candidate = discovery.Candidate("synthetic.local", "192.0.2.7", 2222)
        device = discovery.select_candidate(candidate, "operator")
        self.assertFalse(candidate.verified)
        self.assertEqual(device, Device("synthetic.local", "operator", 2222))
        self.assertEqual(self.registry.names(), [])

    def test_plain_failure_messages_do_not_echo_stderr(self):
        for status in ("AUTHENTICATION_REQUIRED", "HOST_IDENTITY_REJECTED", "CONNECTION_TIMEOUT", "SSH_ERROR"):
            text = message({"status": status, "stderr": "SECRET"})
            self.assertNotIn("SECRET", text)
            self.assertTrue(text)

    def test_identity_context_captures_saved_address_and_key(self):
        draft = self.enroll()
        before = identity_context(self.registry, self.routes, draft.name, "automatic")
        self.routes.register_tailscale(draft.name, "100.64.0.7")
        after = identity_context(self.registry, self.routes, draft.name, "automatic")
        self.assertNotEqual(before, after)
        self.assertIn(draft.expected, after)


class BackendIntegrationTests(StorageFixture, unittest.TestCase):
    def setUp(self):
        self.storage()
        self.enroll(tailscale="100.64.0.7")
        self.commands = []

    def response(self, argv, **kwargs):
        self.commands.append(argv)
        self.assertEqual(argv[0], "/usr/bin/ssh")
        self.assertIn("StrictHostKeyChecking=yes", argv)
        self.assertIn("GlobalKnownHostsFile=/dev/null", argv)
        self.assertIn("HostKeyAlias=cloudstick-enrolled", argv)
        self.assertIn("PasswordAuthentication=no", argv)
        trust = Path(next(a.split("=", 1)[1] for a in argv if a.startswith("UserKnownHostsFile=")))
        self.assertTrue(trust.is_file())
        self.assertEqual(trust.stat().st_mode & 0o777, 0o600)
        self.assertIn(synthetic_key(), trust.read_text())
        self.assertFalse(kwargs.get("shell", False))
        if argv[-1] == __import__("ssh_connection").IDENTITY_COMMAND:
            data = IDENTITY
        elif "installation_paths" in argv[-1]:
            data = compatibility_fixture()
        else:
            data = monitor_fixture()
        return subprocess.CompletedProcess(argv, 0, json.dumps(data), "")

    def test_connection_uses_temporary_pinned_file_deleted_after(self):
        with patch("ssh_connection.run_bounded_probe", side_effect=self.response):
            report = self.routes.inspect("Synthetic", inspect_device)
        self.assertTrue(report["connected"])
        trust = Path(next(a.split("=", 1)[1] for a in self.commands[0] if a.startswith("UserKnownHostsFile=")))
        self.assertFalse(trust.exists())

    def test_real_compatibility_and_monitor_dispatch(self):
        from dashboard import read_device
        with (patch("compatibility.run_bounded_probe", side_effect=self.response),
              patch("system_monitor.run_bounded_probe", side_effect=self.response)):
            report = self.routes.inspect("Synthetic", compatibility.inspect_remote)
            monitor = read_device(self.routes, "Synthetic", "tailscale")
        self.assertEqual(report["status"], "PRELIMINARY_COMPATIBLE")
        self.assertFalse(report["installation_authorized"])
        self.assertNotIn("os_version", report)
        self.assertEqual(monitor["cpu_percent"], 18.5)
        self.assertEqual(monitor["connection_route"], "tailscale")

    def test_auth_and_identity_never_fallback(self):
        for stderr, status in (("Permission denied", "AUTHENTICATION_REQUIRED"),
                               ("Host key verification failed", "HOST_IDENTITY_REJECTED")):
            with self.subTest(status=status), patch("ssh_connection.run_bounded_probe", return_value=subprocess.CompletedProcess([], 255, "", stderr)) as run:
                result = self.routes.inspect("Synthetic", inspect_device)
                self.assertEqual(result["status"], status)
                run.assert_called_once()

    def test_transient_local_failure_falls_back_pinned(self):
        def dispatch(argv, **kwargs):
            if argv[-2].endswith("@synthetic.invalid"):
                self.response(argv, **kwargs)  # also verify local pin
                return subprocess.CompletedProcess(argv, 255, "", "Connection refused")
            return self.response(argv, **kwargs)
        with patch("ssh_connection.run_bounded_probe", side_effect=dispatch):
            result = self.routes.inspect("Synthetic", inspect_device)
        self.assertEqual(result["connection_route"], "tailscale")
        self.assertEqual(len(result["connection_attempts"]), 2)

    def test_unknown_inventory_and_existing_installation_review(self):
        for state, status in (("UNKNOWN", "INVENTORY_REVIEW_REQUIRED"), ("PRESENT", "EXISTING_INSTALLATION_REVIEW")):
            data = compatibility_fixture()
            data["installation_paths"][0] = state
            with self.subTest(state=state), patch("compatibility.run_bounded_probe", return_value=subprocess.CompletedProcess([], 0, json.dumps(data), "")):
                result = self.routes.inspect("Synthetic", compatibility.inspect_remote)
            self.assertEqual(result["status"], status)
            self.assertFalse(result["installation_authorized"])


class UIJobsTests(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(busy=False, closed=False, results=queue.Queue(), update_job_controls=Mock())
        self.jobs = UIJobs(self.app)

    def finish(self):
        result = self.app.results.get(timeout=2)
        self.assertIsInstance(result, Completion)
        self.jobs.complete(result)

    def test_worker_queue_main_thread_delivery_one_slot(self):
        main = threading.get_ident()
        worker = []
        delivered = []
        def work():
            worker.append(threading.get_ident())
            return {"status": "CONNECTED"}
        self.assertTrue(self.jobs.start(work, lambda r: delivered.append((threading.get_ident(), r))))
        self.assertFalse(self.jobs.start(work, Mock()))
        self.assertEqual(delivered, [])
        self.finish()
        self.assertNotEqual(worker, [main])
        self.assertEqual(delivered[0][0], main)
        self.assertFalse(self.app.busy)

    def test_stale_and_closed_results_discarded(self):
        for closed in (False, True):
            self.app.closed = False
            deliver = Mock()
            self.jobs.start(dict, deliver, lambda: False)
            self.app.closed = closed
            self.finish()
            deliver.assert_not_called()

    def test_error_safe_no_exception_leak(self):
        delivered = []
        self.jobs.start(Mock(side_effect=RuntimeError("SECRET")), delivered.append)
        self.finish()
        self.assertEqual(delivered, [{"status": "CHECK_UNAVAILABLE"}])

    def test_foreign_token_cannot_release_slot(self):
        with patch("device_integration.threading.Thread"):
            self.jobs.start(dict, Mock())
        self.jobs.complete(Completion(object(), {}))
        self.assertTrue(self.app.busy)


class DevicesTkTests(StorageFixture, unittest.TestCase):
    def setUp(self):
        self.storage()
        self.block = patch("subprocess.run", side_effect=AssertionError("Live backend dispatch forbidden"))
        self.dispatch = self.block.start()
        self.addCleanup(self.block.stop)
        self.root = tk.Tk()
        self.app = Dashboard(self.root, self.registry, system_theme_resolver=lambda: "Light")
        self.page = self.app.devices_page
        self.addCleanup(self.app.close)
        self.app.show_page("Devices")
        self.root.update()

    def pump(self):
        deadline = time.monotonic()+3
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.005)
        self.root.update()
        self.assertFalse(self.app.busy)

    def wizard(self):
        self.page.open_wizard()
        self.root.update()
        return self.page.wizard

    def fill(self, wizard, draft=None):
        d = draft or self.draft()
        for key, value in (("name", d.name), ("host", d.device.host), ("username", d.device.username),
                           ("port", str(d.device.port)), ("tailscale", d.tailscale),
                           ("public_key", d.public_key), ("expected", d.expected)):
            wizard.vars[key].set(value)
        wizard.ack.set(True)
        return d

    def select(self, name="Synthetic"):
        self.app.reload()
        self.page.tree.selection_set(name)
        self.page.selected()
        self.root.update()

    def test_manual_guided_flow_saves_without_network(self):
        wizard = self.wizard()
        self.fill(wizard)
        self.assertEqual(wizard.vars["username"].get(), "pi")
        wizard.advance()
        self.assertEqual(wizard.step, 1)
        wizard.advance()
        self.assertEqual(wizard.step, 2)
        self.assertIn("not tested", wizard.review.get())
        wizard.advance()
        self.assertTrue(wizard.closed)
        self.assertEqual(self.registry.names(), ["Synthetic"])
        self.assertEqual(self.page.selection, ("Synthetic",))
        self.dispatch.assert_not_called()

    def test_ack_mismatch_preview_never_fills_expected(self):
        wizard = self.wizard()
        self.fill(wizard)
        wizard.vars["expected"].set("")
        wizard.preview_key()
        self.assertEqual(wizard.vars["expected"].get(), "")
        wizard.advance()
        wizard.advance()
        self.assertEqual(wizard.step, 1)
        self.assertIn("fingerprint", wizard.feedback.get())
        wizard.vars["expected"].set(fingerprint(synthetic_key()))
        wizard.ack.set(False)
        wizard.advance()
        self.assertEqual(wizard.step, 1)
        self.assertEqual(self.registry.names(), [])
        self.dispatch.assert_not_called()

    def test_discovery_explicit_only_candidate_not_identity(self):
        with patch("discovery.discover", return_value={"status": "COMPLETED", "candidates": [discovery.Candidate("synthetic.local", "192.0.2.7", 2222)]}) as discover:
            wizard = self.wizard()
            discover.assert_not_called()
            wizard.discover_button.invoke()
            self.pump()
            discover.assert_called_once()
            wizard.candidate_tree.selection_set("0")
            wizard.use_button.invoke()
            self.assertEqual(wizard.vars["host"].get(), "synthetic.local")
            self.assertEqual(wizard.vars["port"].get(), "2222")
            self.assertEqual(wizard.vars["expected"].get(), "")
            self.assertIn("untrusted", wizard.feedback.get())
            wizard.vars["name"].set("Discovered")
            wizard.vars["public_key"].set(synthetic_key())
            wizard.vars["expected"].set(fingerprint(synthetic_key()))
            wizard.ack.set(True)
            for _ in range(3):
                wizard.advance()
        record = self.registry.get("Discovered")
        self.assertEqual((record["host"], record["port"]), ("synthetic.local", 2222))
        self.dispatch.assert_not_called()

    def test_discovery_missing_timeout_empty_manual_fallback(self):
        wizard = self.wizard()
        for status in ("DISCOVERY_TOOL_MISSING", "DISCOVERY_TIMEOUT", "DISCOVERY_UNAVAILABLE", "DISCOVERY_ERROR", "COMPLETED"):
            with self.subTest(status=status), patch("discovery.discover", return_value={"status": status, "candidates": []}):
                wizard.discover()
                self.pump()
                self.assertIn("manually", wizard.feedback.get())
                self.assertEqual(len(wizard.candidate_tree.get_children()), 0)

    def test_duplicate_save_stays_open_no_network(self):
        self.enroll()
        wizard = self.wizard()
        self.fill(wizard)
        for _ in range(3):
            wizard.advance()
        self.assertFalse(wizard.closed)
        self.assertIn("not saved", wizard.feedback.get())
        self.assertEqual(len(self.registry.names()), 1)
        self.dispatch.assert_not_called()

    def test_partial_route_save_retry_from_registered_details(self):
        wizard = self.wizard()
        self.fill(wizard, self.draft(tailscale="100.64.0.7"))
        wizard.advance()
        wizard.advance()
        with patch.object(self.app.routes, "register_tailscale", side_effect=OSError("secret")):
            wizard.advance()
        self.assertTrue(wizard.closed)
        self.assertIn("NOT saved", self.page.result.get())
        self.page.route_address.set("100.64.0.7")
        self.page.save_route_button.invoke()
        self.assertIn("unverified", self.page.result.get())
        self.assertEqual(self.app.routes.get_tailscale("Synthetic"), "100.64.0.7")
        self.dispatch.assert_not_called()

    def test_real_pinned_connection_and_compatibility_rendered(self):
        self.enroll()
        self.select()
        with patch("ssh_connection.run_bounded_probe", return_value=subprocess.CompletedProcess([], 0, json.dumps(IDENTITY), "")):
            self.page.buttons[0].invoke()
            self.pump()
        self.assertIn("Raspberry Pi Zero 2 W", self.page.result.get())
        self.assertIn("manager receipt", self.page.result.get())
        self.assertIn("not live", self.page.tree.item("Synthetic", "values")[1])
        with patch("compatibility.run_bounded_probe", return_value=subprocess.CompletedProcess([], 0, json.dumps(compatibility_fixture()), "")):
            self.page.buttons[1].invoke()
            self.pump()
        text = self.page.result.get()
        self.assertIn("Preliminary compatibility checks passed", text)
        self.assertIn("ARM64: Passed", text)
        self.assertIn("text: Unavailable", text)
        self.assertNotIn("Architecture: aarch64", text)

    def test_actual_monitoring_reuses_overview_values_receipt_errors_clear(self):
        self.enroll()
        self.select()
        with patch("system_monitor.run_bounded_probe", return_value=subprocess.CompletedProcess([], 0, json.dumps(monitor_fixture()), "")):
            self.page.buttons[2].invoke()
            self.pump()
        self.assertEqual(self.app.values[0].get(), "18.5%")
        self.assertIn("18.5%", self.page.result.get())
        self.assertIn(self.app.receipt.get(), self.page.result.get())
        with patch("system_monitor.run_bounded_probe", return_value=subprocess.CompletedProcess([], 255, "", "Permission denied SECRET")):
            self.page.buttons[2].invoke()
            self.pump()
        self.assertIn("authentication failed", self.page.result.get())
        self.assertNotIn("SECRET", self.page.result.get())
        self.assertEqual(self.app.values[0].get(), "Unavailable")

    def test_multiple_selection_disables_checks_and_survives_reload(self):
        self.enroll()
        self.enroll("Second", "second.invalid", 2)
        self.select()
        self.page.tree.selection_set(("Synthetic", "Second"))
        self.page.selected()
        self.app.reload()
        self.root.update()
        self.assertEqual(set(self.page.tree.selection()), {"Synthetic", "Second"})
        self.assertEqual(str(self.page.buttons[0]["state"]), "disabled")
        self.assertEqual(str(self.app.refresh_button["state"]), "disabled")
        self.page.check("connection")
        self.app.refresh()
        self.dispatch.assert_not_called()

    def test_selection_route_and_return_discard_stale_completion(self):
        self.enroll()
        self.select()
        for change in (lambda: self.app.mode.set("local"), lambda: self.app.device.set("")):
            with patch("device_integration.threading.Thread") as thread:
                self.page.check("connection")
                run = thread.call_args.kwargs["target"]
            change()
            run()
            self.pump()
            self.assertNotIn("test succeeded", self.page.result.get())
            self.select()

    def test_shared_busy_slot_prevents_cross_page_requests_and_route_edits(self):
        self.enroll()
        self.select()
        with patch("device_integration.threading.Thread") as thread:
            self.app.refresh()
            self.page.check("connection")
            self.page.open_wizard()
            self.assertIsNone(self.page.wizard)
            self.assertEqual(str(self.page.save_route_button["state"]), "disabled")
            thread.assert_called_once()
        self.dispatch.assert_not_called()

    def test_close_discovery_reopen_ignores_old_dialog_result(self):
        wizard = self.wizard()
        with patch("device_integration.threading.Thread") as thread:
            wizard.discover()
            run = thread.call_args.kwargs["target"]
        wizard.close()
        with patch("discovery.discover", return_value={"status": "COMPLETED", "candidates": []}):
            run()
        self.pump()
        reopened = self.wizard()
        self.assertEqual(reopened.feedback.get(), "")
        self.assertIsNot(reopened, wizard)

    def test_direct_dialog_destruction_discards_pending_discovery(self):
        wizard = self.wizard()
        with patch("device_integration.threading.Thread") as thread:
            wizard.discover()
            run = thread.call_args.kwargs["target"]
        wizard.window.destroy()
        self.assertTrue(wizard.closed)
        self.assertIsNone(self.page.wizard)
        with patch("discovery.discover", return_value={"status": "COMPLETED", "candidates": []}):
            run()
        self.pump()
        self.assertEqual(self.wizard().feedback.get(), "")

    def test_light_dark_open_close_reopen_dialog_theme_survives(self):
        painted = len(self.app.painted)
        for theme in ("Dark", "Light", "Dark"):
            wizard = self.wizard()
            self.app.appearance_var.set(theme)
            self.app.change_appearance()
            self.root.update()
            self.assertEqual(wizard.canvas["background"], self.app.tokens["bg"])
            self.assertEqual(self.app.style.lookup("Device.TEntry", "fieldbackground"), self.app.tokens["surface"])
            wizard.close()
            self.app.show_page("Settings")
            self.root.update()
            self.assertTrue(self.app.settings_theme.winfo_exists())
        self.assertEqual(len(self.app.painted), painted)
        self.dispatch.assert_not_called()

    def test_cached_popups_resize_keyboard_and_no_navigation_network(self):
        for dimensions in ("900x700", "720x600"):
            self.root.geometry(dimensions)
            self.root.update()
            self.assertLessEqual(self.page.tree.winfo_rootx()+self.page.tree.winfo_width(), self.root.winfo_rootx()+self.root.winfo_width())
        wizard = self.wizard()
        wizard.window.geometry("440x400")
        self.root.update()
        self.fill(wizard)
        wizard.next.focus_force()
        wizard.next.event_generate("<KeyPress-space>")
        wizard.next.event_generate("<KeyRelease-space>")
        self.root.after(180, self.root.quit)
        self.root.mainloop()
        self.assertEqual(wizard.step, 1)
        wizard.close()
        for theme in ("Light", "Dark"):
            self.app.appearance_var.set(theme)
            self.app.change_appearance()
            self.root.tk.call("ttk::combobox::Post", str(self.app.theme_control))
            self.root.update()
            self.root.tk.call("ttk::combobox::Unpost", str(self.app.theme_control))
        for page in ("Overview", "Devices", "Settings", "Devices"):
            self.app.show_page(page)
        self.dispatch.assert_not_called()

    def test_close_cancels_queue_poll_does_not_deliver_after_destroy(self):
        self.enroll()
        self.select()
        with patch("device_integration.threading.Thread") as thread:
            self.page.check("connection")
            run = thread.call_args.kwargs["target"]
        poll = self.app.poll_id
        self.app.close()
        self.assertNotIn(poll, self.root.tk.call("after", "info"))
        # The queued bounded worker may finish after closure; no Tk delivery.
        with patch("ssh_connection.run_bounded_probe", return_value=subprocess.CompletedProcess([], 0, json.dumps(IDENTITY), "")):
            run()
        self.app.poll()
        self.assertTrue(self.app.closed)


if __name__ == "__main__":
    non_gui = "--non-gui" in sys.argv
    if non_gui:
        sys.argv.remove("--non-gui")
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(case)
                                   for case in (EnrollmentTests, BackendIntegrationTests, UIJobsTests))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(not result.wasSuccessful())
    unittest.main(verbosity=2)

"""Step147B synthetic appearance and real Tk regressions. Never contact a device."""
import json
import stat
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from appearance import (
    CHOICES,
    DARK,
    LIGHT,
    Appearance,
    service_presentation,
    system_theme,
)
from dashboard import SERVICE_LABELS, Dashboard
from dashboard_ui import PAGES
from device_registry import Registry, fingerprint
from ssh_connection import Device
from system_monitor import validate_report
from test_device_registry import synthetic_key
from test_system_monitor import fixture


def contrast(first, second):
    def luminance(color):
        channels = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
        values = [x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in channels]
        return sum(x*w for x, w in zip(values, (.2126, .7152, .0722)))
    a, b = sorted((luminance(first), luminance(second)))
    return (b+.05)/(a+.05)


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"app"/"appearance.json"

    def test_default_and_injected_system_resolution(self):
        app = Appearance(self.path, lambda: "Dark")
        self.assertEqual(app.choice, "Follow system")
        self.assertEqual(app.resolve(), "Dark")
        app.resolver = lambda: "unsupported"
        self.assertEqual(app.resolve(), "Light")

    def test_persists_only_appearance_with_private_mode(self):
        app = Appearance(self.path)
        for choice in CHOICES:
            with self.subTest(choice=choice):
                self.assertTrue(app.save(choice))
                self.assertEqual(json.loads(self.path.read_text()), {"appearance": choice})
                self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
                self.assertEqual(Appearance(self.path).choice, choice)
        self.assertEqual(list(self.path.parent.glob(".appearance-*")), [])

    def test_invalid_and_oversized_preferences_fail_safe(self):
        self.path.parent.mkdir()
        for data in ('{', '[]', '{"appearance": "Neon"}', '{"appearance": []}', 'x'*257):
            self.path.write_text(data)
            self.assertEqual(Appearance(self.path, lambda: "Light").choice, "Follow system")

    def test_symlink_not_read_and_target_not_written(self):
        self.path.parent.mkdir()
        target = self.path.parent/"other"
        target.write_text('{"appearance": "Dark"}')
        self.path.symlink_to(target)
        app = Appearance(self.path, lambda: "Light")
        self.assertEqual(app.choice, "Follow system")
        self.assertTrue(app.save("Light"))
        self.assertEqual(target.read_text(), '{"appearance": "Dark"}')
        self.assertFalse(self.path.is_symlink())

    def test_atomic_failure_preserves_previous_file(self):
        app = Appearance(self.path)
        app.save("Light")
        with patch("appearance.os.replace", side_effect=OSError("fixture")):
            self.assertFalse(app.save("Dark"))
        self.assertEqual(json.loads(self.path.read_text()), {"appearance": "Light"})
        self.assertIn("could not be saved", app.error)
        self.assertEqual(list(self.path.parent.glob(".appearance-*")), [])

    def test_system_read_is_bounded_and_only_reads_existing_gsettings(self):
        with patch("appearance.shutil.which", return_value="/usr/bin/gsettings"), patch("appearance.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "'prefer-dark'\n"
            self.assertEqual(system_theme(), "Dark")
            self.assertEqual(run.call_args.args[0][1], "get")
            self.assertEqual(run.call_args.kwargs["timeout"], .5)
            run.side_effect = OSError()
            self.assertEqual(system_theme(), "Light")
        with patch("appearance.shutil.which", return_value=None), patch("appearance.subprocess.run") as run:
            self.assertEqual(system_theme(), "Light")
            run.assert_not_called()

    def test_resolver_failure_falls_back(self):
        def failure():
            raise OSError("fixture")
        self.assertEqual(Appearance(self.path, failure).resolve(), "Light")

    def test_meaningful_text_contrast_in_both_palettes(self):
        for theme in (LIGHT, DARK):
            for fg in ("ink", "muted", "success", "danger", "warning", "purple", "transition"):
                for bg in ("surface", "raised"):
                    with self.subTest(theme=theme["bg"], fg=fg, bg=bg):
                        self.assertGreaterEqual(contrast(theme[fg], theme[bg]), 4.5)
            for fg, bg in (("muted", "bg"), ("ink", "bg"), ("nav_text", "navy"),
                           ("nav_text", "nav_selected"), ("on_accent", "accent")):
                self.assertGreaterEqual(contrast(theme[fg], theme[bg]), 4.5)

    def test_disabled_text_is_evaluated_separately(self):
        for theme in (LIGHT, DARK):
            self.assertGreaterEqual(contrast(theme["disabled"], theme["disabled_bg"]), 3)

    def test_service_mapping_retains_neutral_unknown(self):
        expected = {"active": "Running", "running": "Running", "inactive": "Stopped",
                    "activating": "Starting", "deactivating": "Stopping", "stopping": "Stopping", "reloading": "Reloading",
                    "masked": "Masked", "failed": "Failed", "not-installed": "Not installed",
                    "unavailable": "Unavailable", "unknown": "Unknown", "unsupported": "Unknown"}
        for raw, label in expected.items():
            self.assertEqual(service_presentation(raw)[0], label)
        self.assertEqual(service_presentation("unsupported")[1], "unknown")
        self.assertEqual(service_presentation("reloading")[1], "transition")


class RefinementTkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.registry = Registry(Path(self.temp.name)/"registry")
        self.preference = Path(self.temp.name)/"appearance.json"
        self.system = "Light"
        self.network = patch("dashboard.read_device", side_effect=AssertionError("Network forbidden"))
        self.read = self.network.start()
        self.addCleanup(self.network.stop)
        self.root = tk.Tk()
        self.app = Dashboard(self.root, self.registry, appearance_path=self.preference,
                             system_theme_resolver=lambda: self.system)
        self.addCleanup(self.app.close)
        self.resize(1280, 860)

    def resize(self, width, height):
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.update()
        self.root.update_idletasks()

    def theme(self, choice):
        self.app.appearance_var.set(choice)
        self.app.change_appearance()
        self.root.update()

    def report(self):
        return dict(validate_report(fixture()), connection_route="local")

    def enroll(self, name, number):
        key = synthetic_key(number)
        self.registry.enroll(name, Device(name.lower()+".local"), key, fingerprint(key))
        self.app.reload()

    def test_both_themes_render_same_widget_tree(self):
        original = self.app.services
        for choice, palette in (("Dark", DARK), ("Light", LIGHT)):
            self.theme(choice)
            self.assertEqual(self.app.theme, choice)
            self.assertEqual(self.app.content_canvas["background"], palette["bg"])
            self.assertEqual(self.app.style.lookup("Treeview", "background"), palette["surface"])
            self.assertIs(self.app.services, original)
        self.read.assert_not_called()

    def test_native_cached_popups_follow_theme_in_both_directions(self):
        self.enroll("Fixture", 1)
        for name, page in (("theme_control", "Overview"), ("settings_theme", "Settings"),
                           ("devices", "Overview"), ("route", "Overview")):
            combo = getattr(self.app, name)
            self.app.show_page(page)
            self.root.update()
            original = combo.get()
            cached = None
            for choice, palette in (("Light", LIGHT), ("Dark", DARK), ("Light", LIGHT)):
                self.theme(choice)
                self.root.tk.call("ttk::combobox::Post", str(combo))
                self.root.update()
                popup = self.root.tk.call("ttk::combobox::PopdownWindow", str(combo))
                pending, listboxes = [popup], []
                while pending:
                    widget = pending.pop()
                    if self.root.tk.call("winfo", "class", widget) == "Listbox":
                        listboxes.append(widget)
                    pending.extend(self.root.tk.splitlist(self.root.tk.call("winfo", "children", widget)))
                self.assertEqual(len(listboxes), 1)
                box = listboxes[0]
                self.assertTrue(int(self.root.tk.call("winfo", "ismapped", box)))
                if cached is not None:
                    self.assertEqual(box, cached)
                cached = box
                for option, role in (("background", "surface"), ("foreground", "ink"),
                                     ("selectbackground", "accent"), ("selectforeground", "on_accent")):
                    self.assertEqual(str(self.root.tk.call(box, "cget", "-"+option)), palette[role])
                self.assertIn("readonly", combo.state())
                self.assertTrue(self.root.tk.call("bind", "ComboboxListbox", "<Return>"))
                self.assertTrue(self.root.tk.call("bind", "ComboboxListbox", "<Escape>"))
                self.root.tk.call("event", "generate", box, "<Escape>")
                self.root.update()
                self.assertFalse(int(self.root.tk.call("winfo", "ismapped", box)))
                if name in ("devices", "route"):
                    self.assertEqual(combo.get(), original)
            # Native Return commits selection and closes the original popup.
            self.root.tk.call("ttk::combobox::Post", str(combo))
            self.root.update()
            self.root.tk.call(box, "selection", "clear", 0, "end")
            self.root.tk.call(box, "selection", "set", 0)
            self.root.tk.call(box, "activate", 0)
            self.root.tk.call("event", "generate", box, "<Return>")
            self.root.update()
            self.assertEqual(combo.current(), 0)
            self.assertIn("readonly", combo.state())
            self.assertFalse(int(self.root.tk.call("winfo", "ismapped", box)))
        self.read.assert_not_called()

    def test_real_control_state_maps_use_current_palette(self):
        for choice, palette in (("Light", LIGHT), ("Dark", DARK)):
            self.theme(choice)
            for widget in (self.app.theme_control, self.app.settings_theme, self.app.devices,
                           self.app.route, self.app.content_scrollbar, self.app.nav_scrollbar):
                combo = isinstance(widget, ttk.Combobox)
                style = "TCombobox" if combo else "Vertical.TScrollbar"
                for state in ((), ("active",), ("pressed",), ("disabled",), ("readonly", "active")):
                    widget.state(("!active", "!pressed", "!disabled", "!readonly", "!focus"))
                    widget.state(state)
                    actual = widget.state()
                    disabled = "disabled" in state
                    background = ("disabled_bg" if disabled else "hover" if "active" in state or "pressed" in state else "surface") if combo else (
                        "raised" if disabled else "accent" if "pressed" in state else "hover" if "active" in state else "border")
                    expected = {"background": background, "arrowcolor": "disabled" if disabled and combo else "muted",
                                "bordercolor": "border" if combo else "bg"}
                    expected.update({"fieldbackground": "disabled_bg" if disabled else "surface",
                                     "foreground": "disabled" if disabled else "ink"} if combo else {"troughcolor": "bg"})
                    for option, role in expected.items():
                        with self.subTest(theme=choice, widget=str(widget), state=state, option=option):
                            self.assertEqual(self.app.style.lookup(style, option, actual), palette[role])
                widget.state(("!active", "!pressed", "!disabled", "!readonly"))
                if combo:
                    widget.state(("readonly",))
        self.read.assert_not_called()

    def test_secondary_action_surfaces_and_focus_feedback(self):
        for choice, palette in (("Light", LIGHT), ("Dark", DARK)):
            self.theme(choice)
            for button in (self.app.reload_button, *self.app.action_buttons):
                for state, role in (((), "raised"), (("active",), "hover"),
                                    (("pressed",), "border"), (("disabled",), "disabled_bg")):
                    button.state(("!active", "!pressed", "!disabled", "!focus"))
                    button.state(state)
                    self.assertEqual(self.app.style.lookup("TButton", "background", button.state()), palette[role])
                button.state(("!disabled", "focus"))
                self.assertEqual(self.app.style.lookup("TButton", "bordercolor", button.state()), palette["accent"])
                button.state(("!focus",))
            self.assertEqual(self.app.style.lookup("Accent.TButton", "background"), palette["accent"])
        self.read.assert_not_called()

    def test_settings_and_header_share_persisted_selector(self):
        self.assertEqual(self.app.header_title.cget("text"), "CloudStick Direct Manager")
        self.app.show_page("Settings")
        self.root.update()
        self.assertTrue(self.app.settings.winfo_ismapped())
        self.assertFalse(self.app.placeholder.winfo_ismapped())
        self.app.settings_theme.set("Dark")
        self.app.settings_theme.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(self.app.theme_control.get(), "Dark")
        self.assertEqual(Appearance(self.preference).choice, "Dark")
        self.read.assert_not_called()

    def test_follow_system_on_selection_and_focus_only(self):
        self.system = "Dark"
        self.theme("Follow system")
        self.assertEqual(self.app.theme, "Dark")
        self.system = "Light"
        self.root.update()
        self.assertEqual(self.app.theme, "Dark")
        self.root.event_generate("<FocusIn>")
        self.root.update()
        self.assertEqual(self.app.theme, "Light")
        self.theme("Dark")
        self.root.event_generate("<FocusIn>")
        self.assertEqual(self.app.theme, "Dark")
        self.read.assert_not_called()

    def test_theme_preserves_selection_route_report_status_and_inflight(self):
        self.enroll("Fixture", 1)
        self.app.mode.set("local")
        self.app.apply_report(self.report())
        self.app.show_page("Settings")
        self.app.busy = True
        self.app.request = ("Fixture", "local")
        self.app.refresh_button.configure(state="disabled")
        expected = (self.app.device.get(), self.app.mode.get(), self.app.status.get(),
                    self.app.receipt.get(), tuple(v.get() for v in self.app.values),
                    self.app.services.get_children(), self.app.poll_id, self.app.request)
        for choice in ("Dark", "Light", "Follow system"):
            self.theme(choice)
            actual = (self.app.device.get(), self.app.mode.get(), self.app.status.get(),
                      self.app.receipt.get(), tuple(v.get() for v in self.app.values),
                      self.app.services.get_children(), self.app.poll_id, self.app.request)
            self.assertEqual(actual, expected)
            self.assertEqual(self.app.current_page, "Settings")
            self.assertTrue(self.app.busy)
            self.assertEqual(str(self.app.refresh_button["state"]), "disabled")
        self.read.assert_not_called()

    def test_all_six_sizes_both_themes_and_sidebar_modes(self):
        for choice in ("Light", "Dark"):
            self.theme(choice)
            for width, height in ((1440,900), (1280,860), (1024,768), (900,700), (720,900), (720,600)):
                for collapsed in (False, True):
                    with self.subTest(theme=choice, size=(width,height), collapsed=collapsed):
                        if self.app.collapsed != collapsed:
                            self.app.toggle_sidebar()
                        self.resize(width, height)
                        for widget in (self.app.devices, self.app.route, self.app.refresh_button,
                                       self.app.reload_button, self.app.services, *self.app.metric_cards,
                                       self.app.theme_control, self.app.collapse_button):
                            left = widget.winfo_rootx()-self.root.winfo_rootx()
                            self.assertGreaterEqual(left, 0)
                            self.assertLessEqual(left+widget.winfo_width(), width)
                        for widget in (self.app.devices, self.app.route, self.app.refresh_button,
                                       self.app.reload_button, self.app.theme_control, *self.app.action_buttons):
                            self.assertGreaterEqual(widget.winfo_height(), 38)
                        self.assertLessEqual(self.app.nav_footer.winfo_rooty()+self.app.nav_footer.winfo_height(),
                                             self.root.winfo_rooty()+height)
                        canvas = self.app.content_canvas
                        canvas.yview_moveto(1)
                        self.root.update()
                        self.assertAlmostEqual(canvas.yview()[1], 1, places=2)
                        canvas.yview_moveto(0)
        self.read.assert_not_called()

    def test_collapsed_hover_focus_tooltips_and_arrow_navigation(self):
        self.app.toggle_sidebar()
        self.root.update()
        for page in PAGES:
            button, tip = self.app.nav_buttons[page], self.app.tooltips[page]
            button.event_generate("<Enter>")
            self.root.update()
            self.assertIsNotNone(tip.window)
            self.assertEqual(tip.window.winfo_children()[0]["text"], page)
            button.event_generate("<Leave>")
            self.assertIsNone(tip.window)
        button = self.app.nav_buttons["Overview"]
        button.focus_force()
        self.root.update()
        self.assertIsNotNone(self.app.tooltips["Overview"].window)
        button.event_generate("<Down>")
        self.root.update()
        self.assertEqual(self.root.focus_get(), self.app.nav_buttons["Devices"])
        self.assertIsNotNone(self.app.tooltips["Devices"].window)
        self.app.nav_buttons["Devices"].event_generate("<Return>")
        self.assertEqual(self.app.current_page, "Devices")
        self.app.toggle_sidebar()
        self.root.update()
        self.assertEqual(self.app.nav_buttons["Devices"]["text"], "Devices")
        self.assertTrue(all(tip.window is None for tip in self.app.tooltips.values()))
        self.read.assert_not_called()

    def test_tab_reaches_navigation_and_scrolled_content_controls(self):
        self.resize(720, 600)
        button = self.app.nav_buttons["Overview"]
        button.focus_force()
        self.root.update()
        button.event_generate("<Tab>")
        self.root.update()
        self.assertEqual(self.root.focus_get(), self.app.nav_buttons["Devices"])
        self.app.action_buttons[-1].focus_force()
        self.root.update()
        widget = self.app.action_buttons[-1]
        top = widget.winfo_rooty()-self.app.content_canvas.winfo_rooty()
        self.assertGreaterEqual(top, -1)
        self.assertLessEqual(top+widget.winfo_height(), self.app.content_canvas.winfo_height()+1)

    def test_service_labels_raw_states_and_contrast_both_themes(self):
        for choice in ("Light", "Dark"):
            self.theme(choice)
            for states in (("active", "inactive", "failed", "activating", "deactivating", "masked", "unknown", "not-installed"),
                           ("running", "stopping", "unavailable", "unsupported", "maintenance", "reloading", "masked", "inactive")):
                report = self.report()
                report["services"] = dict(zip(SERVICE_LABELS, states))
                self.app.apply_report(report)
                for row, raw in zip(self.app.services.get_children(), states):
                    values = self.app.services.item(row, "values")
                    label, tag = service_presentation(raw)
                    self.assertEqual(values[1:], (raw, label))
                    self.assertEqual(self.app.services.item(row, "tags"), (tag,))
                    color = self.app.services.tag_configure(tag, "foreground")
                    self.assertGreaterEqual(contrast(str(color), self.app.tokens["surface"]), 4.5)

    def test_receipt_system_fields_and_clearing_new_panels(self):
        self.app.apply_report(self.report())
        self.assertEqual(self.app.connection_state.get(), "Last successful read")
        self.assertIn("local manager receipt (UTC)", self.app.receipt.get())
        self.assertEqual(self.app.info_values["boot_target"].get(), "multi-user.target")
        self.assertEqual(self.app.info_values["storage_total"].get(), "40.00 GiB")
        self.assertIn("not virtual USB", self.app.detail.get())
        for trigger in (lambda: self.app.apply_report({"status": "CONNECTION_TIMEOUT"}),
                        lambda: self.app.mode.set("local")):
            self.app.apply_report(self.report())
            trigger()
            self.assertEqual(self.app.connection_state.get(), "No reading")
            self.assertIn("Unavailable", self.app.receipt.get())
            self.assertTrue(all(v.get() == "Unavailable" for v in self.app.info_values.values()))
            self.assertEqual([float(b["value"]) for b in self.app.metric_bars], [0,0,0])
        self.read.assert_not_called()

    def test_absent_optional_information_and_sensors_are_unavailable(self):
        report = self.report()
        for key in ("boot_target", "uptime_seconds", "memory_total", "storage_total"):
            report.pop(key)
        report["cpu_percent"] = report["temperature_c"] = None
        self.app.apply_report(report)
        self.assertTrue(all(v.get() == "Unavailable" for v in self.app.info_values.values()))
        self.assertEqual(self.app.display_values[0].get(), "—")
        self.assertEqual(self.app.display_values[3].get(), "—")
        self.assertEqual(float(self.app.metric_bars[0]["value"]), 0)

    def test_registry_names_only_and_no_fake_activity(self):
        self.assertIn("No registered devices. Open Devices to add one.", self.app.managed_names.get())
        self.enroll("RealRegistryName", 1)
        self.enroll("Second", 2)
        self.assertEqual(self.app.managed_names.get().splitlines(), self.registry.names())
        self.assertFalse(self.app.busy)
        self.assertIn("Unavailable", self.app.receipt.get())
        self.read.assert_not_called()

    def test_single_request_result_after_theme_change_and_stale_result(self):
        self.enroll("First", 1)
        self.enroll("Second", 2)
        self.app.device.set("First")
        with patch("dashboard.threading.Thread") as thread:
            self.app.refresh()
            self.theme("Dark")
            self.app.refresh()
            thread.assert_called_once()
        self.app.device.set("Second")
        self.app.results.put((("First", "automatic"), self.report()))
        self.root.after_cancel(self.app.poll_id)
        self.app.poll()
        self.assertFalse(self.app.busy)
        self.assertEqual(self.app.connection_state.get(), "No reading")
        self.assertTrue(all(v.get() == "Unavailable" for v in self.app.values))
        self.read.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)

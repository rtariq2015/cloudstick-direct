"""Real-widget presentation regressions; all device data uses explicit fixtures."""

import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from dashboard import SERVICE_LABELS, Dashboard
from dashboard_ui import PAGES
from device_registry import Registry
from system_monitor import validate_report
from test_system_monitor import fixture


class DashboardLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.registry = Registry(Path(self.temporary.name) / "registry")
        self.read = patch("dashboard.read_device")
        self.network = self.read.start()
        self.addCleanup(self.read.stop)
        self.root = tk.Tk()
        self.app = Dashboard(self.root, self.registry)
        self.addCleanup(self.app.close)
        self.resize(1280, 860)

    def resize(self, width, height):
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.update()
        self.root.after(20, self.root.quit)
        self.root.mainloop()
        self.root.update()

    def report(self):
        return dict(validate_report(fixture()), connection_route="local")

    def bars(self):
        return [float(bar["value"]) for bar in self.app.metric_bars]

    def assert_inside_window(self, widget):
        left = widget.winfo_rootx() - self.root.winfo_rootx()
        self.assertGreaterEqual(left, 0)
        self.assertLessEqual(left + widget.winfo_width(), self.root.winfo_width())

    def test_wide_metrics_share_one_row(self):
        cards = self.app.metric_cards
        self.assertEqual(len({card.winfo_y() for card in cards}), 1)
        self.assertEqual(len({card.winfo_x() for card in cards}), 4)

    def test_compact_metrics_reflow_into_two_rows(self):
        self.resize(900, 700)
        cards = self.app.metric_cards
        self.assertEqual(cards[0].winfo_y(), cards[1].winfo_y())
        self.assertEqual(cards[2].winfo_y(), cards[3].winfo_y())
        self.assertGreater(cards[2].winfo_y(), cards[0].winfo_y())

    def test_portrait_controls_remain_within_window(self):
        self.resize(720, 900)
        for widget in (self.app.devices, self.app.route, self.app.refresh_button,
                       self.app.reload_button, *self.app.metric_cards):
            with self.subTest(widget=widget.winfo_class()):
                self.assert_inside_window(widget)

    def test_minimum_size_has_no_horizontal_content_overflow(self):
        self.resize(720, 600)
        for widget in (self.app.content_canvas, self.app.controls,
                       self.app.status_label, self.app.services):
            self.assert_inside_window(widget)
        self.assertGreaterEqual(self.app.content_canvas.winfo_width(), 500)

    def test_reduced_height_content_can_scroll_to_footer(self):
        self.resize(900, 700)
        canvas = self.app.content_canvas
        self.assertLess(canvas.yview()[1], 1)
        canvas.yview_moveto(1)
        self.root.update()
        self.assertAlmostEqual(canvas.yview()[1], 1, places=2)
        self.assertLessEqual(self.app.footer.winfo_rooty() + self.app.footer.winfo_height(),
                             canvas.winfo_rooty() + canvas.winfo_height() + 2)

    def test_mouse_wheel_over_card_scrolls_main_content(self):
        self.resize(900, 700)
        before = self.app.content_canvas.yview()
        self.app.metric_cards[0].event_generate("<MouseWheel>", delta=-120)
        self.root.update()
        self.assertGreater(self.app.content_canvas.yview()[0], before[0])

    def test_navigation_wheel_does_not_scroll_main_content(self):
        self.resize(720, 600)
        before = self.app.content_canvas.yview()
        self.app.nav_canvas.event_generate("<MouseWheel>", delta=-120)
        self.root.update()
        self.assertEqual(self.app.content_canvas.yview(), before)

    def test_service_table_wheel_does_not_double_scroll_page(self):
        self.resize(900, 700)
        before = self.app.content_canvas.yview()
        self.app.services.event_generate("<MouseWheel>", delta=-120)
        self.root.update()
        self.assertEqual(self.app.content_canvas.yview(), before)

    def test_required_navigation_entries_are_present(self):
        self.assertEqual(tuple(self.app.nav_buttons), PAGES)
        self.assertEqual(len(PAGES), 10)

    def test_future_sections_are_honest_and_never_connect(self):
        for page in (name for name in PAGES[1:] if name not in ("Settings", "Devices")):
            with self.subTest(page=page):
                self.app.nav_buttons[page].invoke()
                self.root.update()
                self.assertEqual(self.app.current_page, page)
                self.assertTrue(self.app.placeholder.winfo_ismapped())
                self.assertIn(page, self.app.placeholder_detail["text"])
                self.assertIn("not implemented", self.app.subtitle["text"])
        self.network.assert_not_called()

    def test_return_to_overview_preserves_last_read_snapshot(self):
        self.app.apply_report(self.report())
        expected = [value.get() for value in self.app.values]
        self.app.show_page("Settings")
        self.app.show_page("Overview")
        self.root.update()
        self.assertTrue(self.app.overview.winfo_ismapped())
        self.assertFalse(self.app.placeholder.winfo_ismapped())
        self.assertEqual([value.get() for value in self.app.values], expected)
        self.network.assert_not_called()

    def test_empty_metrics_have_no_fake_zero_reading(self):
        self.assertEqual(self.bars(), [0, 0, 0])
        self.assertTrue(all(value.get() == "Unavailable" for value in self.app.values))
        self.assertTrue(all(value.get() == "—" for value in self.app.display_values))
        self.assertTrue(all("Unavailable" in note.get() for note in self.app.metric_notes))

    def test_progress_bars_match_validated_monitoring_values(self):
        self.app.apply_report(self.report())
        self.assertEqual(self.bars(), [18.5, 50, 25])
        self.assertEqual([v.get() for v in self.app.display_values],
                         ["18.5%", "50.0%", "25.0%", "43.0 C"])

    def test_missing_cpu_sensor_does_not_show_zero_percent(self):
        report = self.report()
        report["cpu_percent"] = None
        self.app.apply_report(report)
        self.assertEqual(self.bars(), [0, 50, 25])
        self.assertEqual(self.app.values[0].get(), "Unavailable")
        self.assertEqual(self.app.display_values[0].get(), "—")
        self.assertIn("Unavailable", self.app.metric_notes[0].get())

    def test_failed_refresh_clears_bars_and_service_health(self):
        self.app.apply_report(self.report())
        self.app.apply_report({"status": "CONNECTION_TIMEOUT"})
        self.assertEqual(self.bars(), [0, 0, 0])
        self.assertTrue(all(v.get() == "—" for v in self.app.display_values))
        for item in self.app.services.get_children():
            self.assertEqual(self.app.services.item(item, "tags"), ("unknown",))

    def test_route_selection_clears_visual_snapshot(self):
        self.app.apply_report(self.report())
        self.app.mode.set("tailscale")
        self.assertEqual(self.bars(), [0, 0, 0])
        self.assertTrue(all(v.get() == "—" for v in self.app.display_values))

    def test_service_states_keep_exact_text_and_semantic_colors(self):
        report = self.report()
        states = ("active", "inactive", "failed", "not-installed", "masked",
                  "unknown", "activating", "maintenance")
        report["services"] = dict(zip(SERVICE_LABELS, states))
        self.app.apply_report(report)
        rows = self.app.services.get_children()
        for item, state in zip(rows, states):
            self.assertEqual(self.app.services.item(item, "values")[1], state)
        # Stopped and unknown share the neutral tone; text retains their distinction.
        self.assertEqual(len(self.app.service_colors), 7)
        self.assertEqual(self.app.services.item(rows[0], "tags"), ("active",))
        self.assertEqual(self.app.services.item(rows[2], "tags"), ("failed",))
        self.assertEqual(self.app.services.item(rows[4], "tags"), ("masked",))

    def test_status_identifies_a_snapshot_not_a_live_connection(self):
        self.app.apply_report(self.report())
        self.assertIn("Last-read", self.app.status.get())
        self.assertIn("Refresh for a new reading", self.app.status.get())
        self.assertNotIn("connected", self.app.status.get().lower())

    def test_controls_are_large_enough_for_remote_pointer_use(self):
        self.resize(900, 700)
        for widget in (self.app.devices, self.app.route, self.app.refresh_button,
                       self.app.reload_button, self.app.nav_buttons["Overview"]):
            self.assertGreaterEqual(widget.winfo_height(), 38)

    def test_navigation_is_keyboard_operable(self):
        button = self.app.nav_buttons["Settings"]
        button.focus_force()
        self.root.update()
        self.assertEqual(self.root.focus_get(), button)
        button.event_generate("<KeyPress-space>")
        button.event_generate("<KeyRelease-space>")
        # Tk's Button class schedules keyboard invocation after its press animation.
        self.root.after(180, self.root.quit)
        self.root.mainloop()
        self.root.update()
        self.assertEqual(self.app.current_page, "Settings")
        self.network.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)

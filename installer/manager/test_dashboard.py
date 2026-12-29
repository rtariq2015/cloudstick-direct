import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from dashboard import Dashboard, measurements, read_device, SERVICE_LABELS
from device_registry import Registry, fingerprint
from ssh_connection import Device
from test_device_registry import synthetic_key
from test_system_monitor import fixture
from system_monitor import validate_report


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.registry=Registry(Path(self.temp.name)/"registry")
        self.root=tk.Tk()
        self.addCleanup(self.finish)
        self.app=None

    def finish(self):
        if self.app is not None:
            self.app.close()
        else:
            self.root.destroy()

    def enroll(self,name="Test",value=1):
        key=synthetic_key(value)
        self.registry.enroll(name,Device(name.lower()+".local"),key,fingerprint(key))

    def open(self):
        self.app=Dashboard(self.root,self.registry)
        return self.app

    def report(self):
        return dict(validate_report(fixture()),connection_route="local")

    def test_empty_registry_no_network(self):
        with patch("dashboard.read_device") as read:
            app=self.open()
            self.assertFalse(app.device.get())
            self.assertEqual(str(app.refresh_button["state"]),"disabled")
            read.assert_not_called()

    def test_enrolled_device_no_automatic_probe(self):
        self.enroll()
        with patch("dashboard.read_device") as read:
            app=self.open()
            self.assertEqual(app.device.get(),"Test")
            read.assert_not_called()

    def test_real_report_rendered(self):
        self.enroll()
        app=self.open()
        app.apply_report(self.report())
        self.assertEqual([v.get() for v in app.values],["18.5%","50.0%","25.0%","43.0 C"])
        self.assertEqual(len(app.services.get_children()),len(SERVICE_LABELS))

    def test_failure_clears_readings(self):
        app=self.open()
        app.apply_report(self.report())
        app.apply_report({"status":"CONNECTION_TIMEOUT"})
        self.assertTrue(all(v.get()=="Unavailable" for v in app.values))

    def test_route_change_clears_readings(self):
        app=self.open()
        app.apply_report(self.report())
        app.mode.set("local")
        self.assertEqual(app.values[0].get(),"Unavailable")

    def test_stale_other_device_result_ignored(self):
        self.enroll("First",1)
        self.enroll("Second",2)
        app=self.open()
        app.device.set("Second")
        app.results.put((("First","automatic"),self.report()))
        self.root.after_cancel(app.poll_id)
        app.poll()
        self.assertEqual(app.values[0].get(),"Unavailable")

    def test_only_one_request(self):
        self.enroll()
        app=self.open()
        with patch("dashboard.threading.Thread") as thread:
            app.refresh()
            app.refresh()
            thread.assert_called_once()
            self.assertTrue(app.busy)

    def test_real_backend_dispatch(self):
        routes=Mock()
        read_device(routes,"Test","local")
        from system_monitor import inspect_remote
        routes.inspect.assert_called_once_with("Test",inspect_remote,mode="local")

    def test_unavailable_measurements(self):
        self.assertEqual(measurements({"status":"SSH_ERROR"}),("Unavailable",)*4)
        r=self.report()
        r["cpu_percent"]=None
        r["temperature_c"]=None
        self.assertEqual(measurements(r)[0],"Unavailable")
        self.assertEqual(measurements(r)[3],"Unavailable")

    def test_service_inventory_consistent(self):
        from system_monitor import UNITS
        self.assertEqual(set(SERVICE_LABELS),UNITS)


if __name__=="__main__":
    unittest.main(verbosity=2)

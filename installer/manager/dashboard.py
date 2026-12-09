"""Laptop dashboard backed by enrolled devices and actual SSH monitoring.

No automatic network connection, installation, service mutation or root access.
Only one read-only monitoring request can be active at a time.
"""
import os
import queue
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from appearance import Appearance, service_presentation, system_theme
from connection_routes import ConnectionRoutes
from dashboard_ui import DashboardUI
from device_registry import Registry
from system_monitor import inspect_remote

SERVICE_LABELS = {
    "cloudstick-direct-ui.service": "CloudStick website",
    "cloudstick-gadget.service": "USB gadget",
    "cloudstick-filen-usb.service": "Filen backup service",
    "cloudstick-direct-refresh.timer": "USB refresh timer",
    "cloudstick-guardian.timer": "Guardian timer",
    "cloudstick-maintenance.socket": "Maintenance socket",
    "tailscaled.service": "Tailscale",
    "ssh.service": "SSH",
}


def read_device(routes, name, mode):
    return routes.inspect(name, inspect_remote, mode=mode)


def measurements(report):
    if report.get("status") != "MONITORING_COMPLETE":
        return ("Unavailable",) * 4
    cpu=report["cpu_percent"]
    temp=report["temperature_c"]
    return (
        "Unavailable" if cpu is None else f"{cpu:.1f}%",
        f"{report['memory_used_percent']:.1f}%",
        f"{report['storage_used_percent']:.1f}%",
        "Unavailable" if temp is None else f"{temp:.1f} C",
    )


class Dashboard(DashboardUI):
    def __init__(self, root, registry, *, appearance_path=None, system_theme_resolver=system_theme):
        self.root=root
        self.registry=registry
        self.appearance=Appearance(
            appearance_path if appearance_path is not None else registry.directory / "appearance.json",
            system_theme_resolver,
        )
        self.routes=ConnectionRoutes(registry)
        self.results=queue.Queue()
        self.busy=False
        self.closed=False
        self.request=None
        self.poll_id=None
        self.build_ui()
        self.reload()
        self.clear_report()
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.poll_id=root.after(100,self.poll)

    def reload(self):
        names=self.registry.names()
        self.devices.configure(values=names)
        self.update_managed_devices(names)
        if self.device.get() not in names:
            self.device.set(names[0] if names else "")
        if not names:
            self.status.set("No enrolled devices. Enrollment integration is pending.")
        if not self.busy:
            self.refresh_button.configure(state="normal" if names else "disabled")

    def clear_report(self):
        # Can be called during initial widget construction.
        if not hasattr(self,"services"):
            return
        self.update_metric_bars()
        self.clear_snapshot_details()
        for value in self.values:
            value.set("Unavailable")
        for item in self.services.get_children():
            self.services.delete(item)
        for unit,label in SERVICE_LABELS.items():
            self.services.insert("","end",values=(label,"Unknown","Unknown"),tags=("unknown",))
        self.detail.set("Boot target and uptime unavailable.")

    def selection_changed(self,*unused):
        self.clear_report()
        self.status.set("Selection changed. Refresh to retrieve current readings.")

    def refresh(self):
        if self.busy or not self.device.get():
            return
        name,mode=self.device.get(),self.mode.get()
        self.request=(name,mode)
        self.busy=True
        self.clear_report()
        self.refresh_button.configure(state="disabled")
        self.status.set("Retrieving read-only status for "+name+" ...")
        def task():
            try:
                report=read_device(self.routes,name,mode)
            except Exception:
                report={"status":"MONITORING_UNAVAILABLE"}
            self.results.put(((name,mode),report))
        threading.Thread(target=task,daemon=True).start()

    def apply_report(self,report):
        self.clear_report()
        if report.get("status")!="MONITORING_COMPLETE":
            self.status.set("Status unavailable: "+str(report.get("status","UNKNOWN")))
            return
        self.update_metric_bars(report)
        for var,value in zip(self.values,measurements(report)):
            var.set(value)
        for item in self.services.get_children():
            self.services.delete(item)
        for unit,label in SERVICE_LABELS.items():
            state=report["services"][unit]
            health,tag=service_presentation(state)
            self.services.insert("","end",values=(label,state,health),tags=(tag,))
        self.show_snapshot_details(report, datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"))
        self.detail.set("Last-read system fields. System disk is the root filesystem, not virtual USB capacity.")
        self.status.set("Last-read result received via "+report.get("connection_route","unknown")+
                        ". Refresh for a new reading.")

    def poll(self):
        if self.closed:
            return
        try:
            request,report=self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy=False
            self.refresh_button.configure(state="normal" if self.device.get() else "disabled")
            if request==(self.device.get(),self.mode.get()):
                self.apply_report(report)
            else:
                self.clear_report()
                self.status.set("Selection changed. Refresh the selected device.")
        self.poll_id=self.root.after(100,self.poll)

    def close(self):
        self.closed=True
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
        self.root.destroy()


def main():
    if os.geteuid()==0:
        raise SystemExit("Run the manager as your regular laptop user.")
    import tkinter as tk
    from tkinter import messagebox
    root=tk.Tk()
    try:
        Dashboard(root,Registry(Path.home()/".cloudstick-manager"))
    except Exception:
        messagebox.showerror("Manager unavailable","Cannot open the private device registry.")
        root.destroy()
        return 1
    root.mainloop()
    return 0


if __name__=="__main__":
    raise SystemExit(main())

#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/orca/workspaces/cloudstick-direct/unified-installer"
test "$(id -u)" != 0
test "$(git branch --show-current)" = rtariq2015/cloudstick-direct-manager
test "$(git rev-parse HEAD)" = ed5200f6a2d08eb637044863b734715c20739672
test -z "$(git status --porcelain)"
LOGDIR="$HOME/CloudStick-Development-Logs"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/step-146-$(date +%Y%m%d-%H%M%S).log"
echo "STEP 146: Graphical manager dashboard"
run_step() (
set -euo pipefail
cat > installer/manager/dashboard.py <<'PY'
"""Laptop dashboard backed by enrolled devices and actual SSH monitoring.

No automatic network connection, installation, service mutation or root access.
Only one read-only monitoring request can be active at a time.
"""
import os
import queue
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from device_registry import Registry
from connection_routes import ConnectionRoutes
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


class Dashboard:
    def __init__(self, root, registry):
        import tkinter as tk
        from tkinter import ttk
        self.root=root
        self.registry=registry
        self.routes=ConnectionRoutes(registry)
        self.results=queue.Queue()
        self.busy=False
        self.closed=False
        self.request=None
        self.poll_id=None
        root.title("CloudStick Direct Manager")
        root.geometry("960x680")
        root.minsize(760,580)
        root.configure(bg="#f1f5f9")
        style=ttk.Style(root)
        style.theme_use("clam")
        style.configure("TButton",padding=8)
        style.configure("Treeview",rowheight=28)
        header=tk.Frame(root,bg="#172b4d")
        header.pack(fill="x")
        tk.Label(header,text="CloudStick Direct Manager",font=("Sans",23,"bold"),
                 fg="white",bg="#172b4d").pack(anchor="w",padx=24,pady=(18,4))
        tk.Label(header,text="Device overview | Development candidate",
                 fg="#cbd5e1",bg="#172b4d").pack(anchor="w",padx=24,pady=(0,18))
        body=ttk.Frame(root,padding=20)
        body.pack(fill="both",expand=True)
        controls=ttk.Frame(body)
        controls.pack(fill="x")
        self.device=tk.StringVar()
        self.mode=tk.StringVar(value="automatic")
        self.status=tk.StringVar(value="Select an enrolled device and refresh.")
        ttk.Label(controls,text="Device").pack(side="left")
        self.devices=ttk.Combobox(controls,textvariable=self.device,state="readonly",width=24)
        self.devices.pack(side="left",padx=8)
        ttk.Label(controls,text="Route").pack(side="left")
        self.route=ttk.Combobox(controls,textvariable=self.mode,state="readonly",
                               values=("automatic","local","tailscale"),width=12)
        self.route.pack(side="left",padx=8)
        self.refresh_button=ttk.Button(controls,text="Refresh status",command=self.refresh)
        self.refresh_button.pack(side="left",padx=5)
        ttk.Button(controls,text="Reload devices",command=self.reload).pack(side="left")
        self.device.trace_add("write",self.selection_changed)
        self.mode.trace_add("write",self.selection_changed)
        ttk.Label(body,textvariable=self.status,wraplength=830).pack(anchor="w",pady=12)
        cards=ttk.Frame(body)
        cards.pack(fill="x")
        self.values=[]
        for i,label in enumerate(("CPU","Memory used","System disk used","Temperature")):
            frame=ttk.LabelFrame(cards,text=label,padding=12)
            frame.grid(row=0,column=i,sticky="nsew",padx=4)
            cards.columnconfigure(i,weight=1)
            value=tk.StringVar(value="Unavailable")
            self.values.append(value)
            ttk.Label(frame,textvariable=value,font=("Sans",16,"bold")).pack()
        ttk.Label(body,text="Service status",font=("Sans",14,"bold")).pack(anchor="w",pady=(16,5))
        self.services=ttk.Treeview(body,columns=("service","state"),show="headings",height=8)
        self.services.heading("service",text="Service")
        self.services.heading("state",text="State")
        self.services.column("service",width=430)
        self.services.column("state",width=180)
        self.services.pack(fill="both",expand=True)
        self.detail=tk.StringVar(value="Boot target and uptime unavailable.")
        ttk.Label(body,textvariable=self.detail).pack(anchor="w",pady=8)
        ttk.Label(body,text="Read-only status. No automatic connections or installation.",
                  wraplength=830).pack(anchor="w")
        self.reload()
        self.clear_report()
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.poll_id=root.after(100,self.poll)

    def reload(self):
        names=self.registry.names()
        self.devices.configure(values=names)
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
        for value in self.values:
            value.set("Unavailable")
        for item in self.services.get_children():
            self.services.delete(item)
        for unit,label in SERVICE_LABELS.items():
            self.services.insert("","end",values=(label,"Unknown"))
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
        for var,value in zip(self.values,measurements(report)):
            var.set(value)
        for item in self.services.get_children():
            self.services.delete(item)
        for unit,label in SERVICE_LABELS.items():
            self.services.insert("","end",values=(label,report["services"][unit]))
        self.detail.set("Boot target: "+report["boot_target"]+
                        " | Uptime seconds: "+str(report["uptime_seconds"]))
        self.status.set("Status received via "+report.get("connection_route","unknown")+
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
PY
cat > installer/manager/test_dashboard.py <<'PY'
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
PY
python3 -B - <<'PY'
from pathlib import Path
p=Path("installer/setup/test_all.sh")
s=p.read_text()
marker='echo "===== GIT VALIDATION ====="'
assert s.count(marker)==1
p.write_text(s.replace(marker,'echo "===== GRAPHICAL MANAGER DASHBOARD ====="\nrun_gui_test python3 -B installer/manager/test_dashboard.py\n\n'+marker))
PY
xvfb-run -a python3 -B installer/manager/test_dashboard.py
CLOUDSTICK_REQUIRE_FULL=1 bash installer/setup/test_all.sh
WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT
HOME="$WORK" bash installer/packaging/build_deb.sh
PACKAGE="$WORK/CloudStick-Builds/cloudstick-installer_0.5.0~dev1_all.deb"
python3 -B installer/packaging/verify_deb.py "$PACKAGE"
python3 -B installer/agent/test_installer_preflight.py "$PACKAGE"
python3 -B - <<'PY'
import json
from pathlib import Path
Path("docs/MANAGER-DASHBOARD.json").write_text(json.dumps({
    "step":146,"baseline_commit":"ed5200f6a2d08eb637044863b734715c20739672",
    "new_tests":10,"real_tk_dashboard":True,"registry_monitor_integration":True,
    "no_automatic_network_connection":True,"mock_transport_gui_tests":True,
    "live_device_monitoring_tested":False,"enrollment_gui_complete":False,
    "remote_installation_enabled":False,"installation_performed":False,
    "production_qualified":False
},indent=2)+"\n")
PY
cat >> installer/setup/PROGRESS.md <<'EOF'

## Step 146 - Graphical manager dashboard

- Actual Tk laptop dashboard uses enrolled device registry and pinned SSH monitor.
- Explicit refresh, one background read-only request, no fabricated readings.
- CPU, memory, system disk, temperature, boot target, uptime and service states.
- Stale other-device results discarded; failures clear previous readings.
- Ten graphical/fixture tests and package preflight; no live Pi connections.
- Launch from source with python3 -B installer/manager/dashboard.py.
- Enrollment UI, session controls and installation workflow remain pending.
- No production changes.
EOF
git add installer/manager/dashboard.py installer/manager/test_dashboard.py installer/setup/test_all.sh installer/setup/PROGRESS.md docs/MANAGER-DASHBOARD.json
git diff --cached --check
git commit -m "Integrate real graphical manager dashboard with enrolled device monitoring"
if ! git push; then exit 75; fi
)
set +e
run_step >"$LOG" 2>&1
RESULT=$?
set -e
if [ "$RESULT" -eq 0 ]; then
    echo "STEP 146 COMPLETE"
    git log -1 --oneline
    echo "Working Pi: Untouched"
elif [ "$RESULT" -eq 75 ]; then
    echo "STEP 146 TESTS PASSED; PUSH PENDING"
    echo "Run git push when connectivity returns."
    git log -1 --oneline
else
    echo "STEP 146 FAILED"
    tail -n 40 "$LOG"
fi
echo "Full log: $LOG"
exit "$RESULT"

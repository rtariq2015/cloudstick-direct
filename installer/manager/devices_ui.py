"""Devices page and guided, offline enrollment using existing backend contracts."""
import tkinter as tk
from tkinter import ttk

import compatibility
import discovery
from connection_routes import validate_tailscale_address
from device_integration import (
    LOCAL_ERRORS,
    FormError,
    connection_details,
    identity_context,
    message,
    prepare_enrollment,
    receipt,
    save_enrollment,
)
from device_registry import fingerprint
from ssh_connection import inspect_device
from ssh_auth import CHOICES, KEY

CHECK_LABELS = {
    "supported_hardware": "Raspberry Pi Zero 2 W",
    "supported_architecture": "ARM64",
    "supported_os_version": "Debian / Raspberry Pi OS 13",
    "sufficient_storage": "Enough free system storage",
    "pi_account_matches": "Required pi account",
    "systemd_running": "systemd running",
    "fresh_installation_candidate": "No existing installation found",
}


def configure_device_styles(app):
    t, s = app.tokens, app.style
    for style in ("Device.TEntry",):
        s.configure(style, padding=10, fieldbackground=t["surface"], foreground=t["ink"],
                    insertcolor=t["ink"], bordercolor=t["border"])
        s.map(style, fieldbackground=[("disabled", t["disabled_bg"]), ("!disabled", t["surface"])],
              foreground=[("disabled", t["disabled"]), ("!disabled", t["ink"])],
              bordercolor=[("focus", t["accent"]), ("!focus", t["border"])])
    for kind in ("TCheckbutton", "TRadiobutton"):
        s.configure("Device."+kind, padding=(8, 10), background=t["bg"], foreground=t["ink"],
                    indicatorbackground=t["surface"], indicatorforeground=t["accent"])
        s.map("Device."+kind, background=[("active", t["bg"])],
              foreground=[("disabled", t["disabled"]), ("!disabled", t["ink"])],
              indicatorbackground=[("selected", t["accent"]), ("!selected", t["surface"])])


class DevicesPage:
    def __init__(self, app):
        self.app = app
        self.frame = ttk.Frame(app.content)
        self.wizard = None
        self.syncing = False
        self.selection = ()
        self.result = tk.StringVar(value="Select one device for a read-only check. Registered does not mean connected.")
        self.details = tk.StringVar(value="No device selected.")
        self.route_address = tk.StringVar()
        self.last_tests = {}
        self.private_tests = {}
        self.buttons = []
        self.add_button = ttk.Button(self.frame, text="Add Device", style="Accent.TButton", command=self.open_wizard)
        self.add_button.pack(anchor="w", pady=(0, 10))
        table = ttk.Frame(self.frame)
        table.pack(fill="x")
        self.tree = ttk.Treeview(table, columns=("name", "state"), show="headings", selectmode="extended", height=5)
        self.tree.heading("name", text="Registered device", anchor="w")
        self.tree.heading("state", text="Last connection test", anchor="w")
        self.tree.column("name", width=180, minwidth=100)
        self.tree.column("state", width=240, minwidth=120)
        self.tree.pack(side="left", fill="x", expand=True)
        ttk.Scrollbar(table, orient="vertical", command=self.tree.yview).pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=lambda first, last: self.scroll_set(first, last, table))
        self.tree.bind("<<TreeviewSelect>>", self.selected)
        ttk.Label(self.frame, text="Ctrl / Shift selects several devices. Checks require exactly one selection.",
                  style="Muted.TLabel", wraplength=400).pack(fill="x", pady=(8, 12))
        self.details_label = ttk.Label(self.frame, textvariable=self.details, wraplength=400)
        self.details_label.pack(fill="x", pady=(0, 12))
        ttk.Label(self.frame, text="Connection route", style="Muted.TLabel").pack(anchor="w")
        modes = ttk.Frame(self.frame)
        modes.pack(fill="x")
        for mode, title in (("automatic", "Automatic"), ("local", "Local"), ("tailscale", "Private Tailscale")):
            ttk.Radiobutton(modes, text=title, value=mode, variable=app.mode,
                            style="Device.TRadiobutton").pack(anchor="w")
        ttk.Label(self.frame, text="SSH sign-in · shared with Overview · session only", style="Muted.TLabel").pack(anchor="w", pady=(8, 0))
        self.auth_choice = ttk.Combobox(self.frame, textvariable=app.authentication, state="readonly", values=CHOICES, width=30)
        self.auth_choice.pack(anchor="w", pady=(4, 4))
        ttk.Label(self.frame, text="Password is asked only for an explicit check and never saved. One prompt per route (at most two); up to 60 extra seconds per route. Existing devices need no re-registration.",
                  style="Muted.TLabel", wraplength=400).pack(fill="x", pady=(0, 8))
        for title, command in (("Test connection", lambda: self.check("connection")),
                               ("Check compatibility", lambda: self.check("compatibility")),
                               ("Refresh monitoring", app.refresh)):
            button = ttk.Button(self.frame, text=title, command=command)
            button.pack(fill="x", pady=3)
            self.buttons.append(button)
        ttk.Button(self.frame, text="View services on Overview", command=lambda: app.show_page("Overview")).pack(fill="x", pady=3)
        ttk.Label(self.frame, text="Optional private Tailscale address", style="Muted.TLabel").pack(anchor="w", pady=(14, 4))
        self.address_entry = ttk.Entry(self.frame, textvariable=self.route_address, style="Device.TEntry")
        self.address_entry.pack(fill="x")
        self.save_route_button = ttk.Button(self.frame, text="Save private address", command=self.save_route)
        self.save_route_button.pack(fill="x", pady=(6, 4))
        ttk.Label(self.frame, text="Saving an address does not connect or configure Tailscale. A saved address remains unverified until an explicit test.",
                  style="Muted.TLabel", wraplength=400).pack(fill="x")
        self.result_label = ttk.Label(self.frame, textvariable=self.result, wraplength=400, justify="left")
        self.result_label.pack(fill="x", pady=(16, 8))
        self.frame.bind("<Configure>", self.resize)
        configure_device_styles(app)
        self.restyle()

    @staticmethod
    def scroll_set(first, last, table):
        for child in table.winfo_children():
            if isinstance(child, ttk.Scrollbar):
                child.set(first, last)

    def resize(self, event):
        for label in self.frame.winfo_children():
            if isinstance(label, ttk.Label):
                label.configure(wraplength=max(160, event.width-8))

    def restyle(self):
        configure_device_styles(self.app)
        for tag, role in (("unverified", "muted"), ("success", "success"), ("failure", "danger")):
            self.tree.tag_configure(tag, foreground=self.app.tokens[role])
        if self.wizard is not None:
            self.wizard.restyle()

    def reload(self):
        names = self.app.registry.names()
        selected = tuple(name for name in self.tree.selection() if name in names)
        if not self.tree.get_children() and self.app.device.get() in names:
            selected = (self.app.device.get(),)
        self.syncing = True
        try:
            self.tree.delete(*self.tree.get_children())
            for name in names:
                text, tag = self.last_tests.get(name, ("Registered · not tested", "unverified"))
                self.tree.insert("", "end", iid=name, values=(name, text), tags=(tag,))
            self.tree.selection_set(selected)
        finally:
            self.syncing = False
        self.selected()

    def selected(self, _event=None):
        if self.syncing:
            return
        selected = tuple(self.tree.selection())
        if selected == self.selection:
            self.controls()
            return
        self.selection = selected
        self.app.selection_epoch += 1
        self.result.set("Selection changed. Start an explicit check to retrieve a new result.")
        self.syncing = True
        try:
            self.app.device.set(selected[0] if len(selected) == 1 else "")
        finally:
            self.syncing = False
        self.show_details()
        self.controls()

    def overview_changed(self):
        if self.syncing:
            return
        name = self.app.device.get()
        if name and self.tree.exists(name):
            self.tree.selection_set(name)
        elif not name:
            self.tree.selection_set(())
        self.selection = tuple(self.tree.selection())
        self.result.set("Selection or route changed. Start an explicit check for new results.")
        self.show_details()
        self.controls()

    def show_details(self):
        if len(self.selection) != 1:
            self.details.set("Select exactly one device for details and read-only checks." if self.selection else "No device selected. Add a device to get started.")
            self.route_address.set("")
            return
        try:
            name = self.selection[0]
            record = self.app.registry.get(name)
            address = self.app.routes.get_tailscale(name)
            self.route_address.set(address or "")
            self.details.set(f"{name} · registered, not a live connection\n"
                             f"Local: {record['username']}@{record['host']} · SSH port {record['port']}\n"
                             f"Pinned host fingerprint: {record['fingerprint']}\n"
                             f"Private address: {address or 'Not saved'} · "
                             + self.private_tests.get((name, address), "saved / unverified" if address else "Unavailable"))
        except LOCAL_ERRORS:
            self.details.set("Registered device details are unavailable. Check private device storage.")

    def controls(self):
        enabled = len(self.selection) == 1 and not self.app.busy
        for button in (*self.buttons, self.save_route_button):
            button.configure(state="normal" if enabled else "disabled")
        self.address_entry.configure(state="normal" if enabled else "disabled")
        self.add_button.configure(state="disabled" if self.app.busy else "normal")
        if self.wizard:
            self.wizard.controls()

    def open_wizard(self):
        if self.app.busy:
            return
        if self.wizard is None:
            self.wizard = EnrollmentWizard(self)
        else:
            self.wizard.window.lift()

    def save_route(self):
        if self.app.busy or len(self.selection) != 1:
            return
        try:
            address = validate_tailscale_address(self.route_address.get())
            self.app.routes.register_tailscale(self.selection[0], address)
        except LOCAL_ERRORS:
            self.result.set("Private address was not saved. Use a distinct 100.64.0.0/10 address or full MagicDNS name; check private storage.")
            return
        self.app.selection_changed()
        self.last_tests.pop(self.selection[0], None)
        self.private_tests.pop((self.selection[0], address), None)
        self.reload()
        self.show_details()
        self.result.set("Private address saved · unverified. No connection was made. Use Test connection with the private route selected.")

    def check(self, kind):
        if self.app.busy or len(self.selection) != 1:
            return
        app = self.app
        name, mode, epoch = self.selection[0], app.mode.get(), app.selection_epoch
        try:
            context = identity_context(app.registry, app.routes, name, mode)
        except LOCAL_ERRORS:
            self.result.set("Registered device details are unavailable. No connection was made.")
            return
        authentication = app.authentication.get()
        session = app.new_password_session()
        probe = inspect_device if kind == "connection" else compatibility.inspect_remote
        self.result.set(f"Checking {name} · {mode}. No remote changes requested.")
        # Route writes are disabled until completion; registry identity is immutable here.
        work = (lambda: app.routes.inspect(name, probe, mode=mode)) if authentication == KEY else (
            lambda: app.routes.inspect(name, probe, mode=mode, authentication=authentication, password_session=session))
        app.jobs.start(work,
                       lambda report: self.show_result(kind, name, mode, report),
                       lambda: not app.closed and epoch == app.selection_epoch and self.selection == (name,) and app.mode.get() == mode and authentication == app.authentication.get() and app.context_matches(context))

    def show_result(self, kind, name, mode, report):
        route = report.get("connection_route", "Unavailable")
        lines = [f"{name} · requested {mode} · observed route: {route}",
                 f"Last {kind} check received: {receipt()} (manager receipt)", message(report)]
        if kind == "connection":
            ok = report.get("status") == "CONNECTED" and report.get("connected") is True
            self.last_tests[name] = ("Last test succeeded · not live" if ok else "Last test failed", "success" if ok else "failure")
            if self.tree.exists(name):
                text, tag = self.last_tests[name]
                self.tree.item(name, values=(name, text), tags=(tag,))
            if route == "tailscale":
                address = self.app.routes.get_tailscale(name)
                self.private_tests[(name, address)] = ("Last test succeeded" if ok else "Last test failed") + " · " + receipt() + " · not live"
                self.show_details()
            identity = report.get("identity", {})
            for key, label in (("hostname", "Observed hostname"), ("model", "Hardware"), ("architecture", "Architecture")):
                lines.append(f"{label}: {identity.get(key, 'Unavailable')}")
        else:
            for key, label in (("hardware", "Hardware"), ("kernel", "Kernel"),
                               ("available_storage", "Free system storage (bytes)"),
                               ("available_memory", "Available memory (bytes)"),
                               ("usb_controller_available", "USB controller available")):
                lines.append(f"{label}: {report.get(key, 'Unavailable')}")
            checks = report.get("checks", {})
            lines.extend(f"{label}: " + ("Passed" if checks[key] is True else "Needs review")
                         if key in checks else f"{label}: Unavailable" for key, label in CHECK_LABELS.items())
            lines.append("OS version / architecture text: Unavailable in this assessment. No installation is authorized.")
        self.result.set("\n".join(lines))

    def monitoring_result(self, report):
        if len(self.selection) != 1 or self.selection[0] != self.app.device.get():
            return
        lines = [f"{self.app.device.get()} · requested {self.app.mode.get()} · observed route: {report.get('connection_route', 'Unavailable')}", message(report)]
        if report.get("status") == "MONITORING_COMPLETE":
            lines.extend((self.app.receipt.get(),
                          " · ".join(f"{label}: {value.get()}" for label, value in zip(
                              ("CPU", "RAM", "System disk", "Temperature"), self.app.values)),
                          "Last successful snapshot, not live. View services on Overview."))
        else:
            lines.append(f"Check received: {receipt()} (manager receipt). Readings unavailable.")
        self.result.set("\n".join(lines))

    def close(self):
        if self.wizard:
            self.wizard.close()


class EnrollmentWizard:
    def __init__(self, page):
        self.page, self.app = page, page.app
        self.closed = False
        self.step = 0
        self.draft = None
        self.window = tk.Toplevel(self.app.root)
        self.window.title("Add Device")
        self.window.transient(self.app.root)
        width = min(660, max(440, self.app.root.winfo_width()-48))
        height = min(650, max(400, self.app.root.winfo_height()-48))
        self.window.geometry(f"{width}x{height}")
        self.window.minsize(440, 400)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda event: self.close())
        self.window.bind("<Destroy>", self.destroyed, add="+")
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(self.window, highlightthickness=0, width=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(self.window, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.body = ttk.Frame(self.canvas, padding=20)
        self.body_window = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.body.bind("<Configure>", lambda event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.resize)
        self.window.bind("<FocusIn>", self.reveal_focus, add="+")
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.window.bind(event, self.scroll)
        self.vars = {key: tk.StringVar(value=value) for key, value in (
            ("name", ""), ("host", ""), ("username", "pi"), ("port", "22"),
            ("tailscale", ""), ("public_key", ""), ("expected", ""))}
        self.ack = tk.BooleanVar(value=False)
        self.feedback = tk.StringVar()
        self.preview = tk.StringVar(value="Derived fingerprint preview: Unavailable")
        self.candidates = []
        self.pages = []
        self.title = ttk.Label(self.body, font=(self.app.font_family, 18, "bold"))
        self.title.pack(anchor="w", pady=(0, 12))
        self.content = ttk.Frame(self.body)
        self.content.pack(fill="x")
        self.build_details()
        self.build_trust()
        self.build_review()
        self.feedback_label = ttk.Label(self.body, textvariable=self.feedback, wraplength=570, justify="left")
        self.feedback_label.pack(fill="x", pady=12)
        nav = ttk.Frame(self.body)
        nav.pack(fill="x")
        self.back = ttk.Button(nav, text="Back", command=self.previous)
        self.back.pack(side="left")
        self.next = ttk.Button(nav, text="Next", style="Accent.TButton", command=self.advance)
        self.next.pack(side="right")
        ttk.Button(nav, text="Close", command=self.close).pack(side="right", padx=8)
        self.restyle()
        self.show_step()

    def paragraph(self, parent, text=None, variable=None):
        label = ttk.Label(parent, text=text, textvariable=variable, wraplength=570, justify="left")
        label.pack(fill="x", pady=(4, 10))
        return label

    def entry(self, parent, key, title):
        ttk.Label(parent, text=title).pack(anchor="w", pady=(8, 4))
        entry = ttk.Entry(parent, textvariable=self.vars[key], style="Device.TEntry")
        entry.pack(fill="x")
        return entry

    def build_details(self):
        frame = ttk.Frame(self.content)
        self.pages.append(frame)
        self.paragraph(frame, "Enter the device address and SSH account. Choose SSH key or Password on Devices or Overview before an explicit check. Password is asked when connecting and never saved; this manager does not configure keys or unlock an SSH agent. Registration is offline and still requires independent server identity verification.")
        self.discover_button = ttk.Button(frame, text="Find local SSH services", command=self.discover)
        self.discover_button.pack(fill="x", pady=6)
        self.paragraph(frame, "Discovery finds untrusted SSH services, not confirmed Raspberry Pis. You can always enter an address manually.")
        self.candidate_tree = ttk.Treeview(frame, columns=("candidate",), show="headings", height=3, selectmode="browse")
        self.candidate_tree.heading("candidate", text="Untrusted SSH service candidates")
        self.candidate_tree.column("candidate", width=300, minwidth=100)
        self.candidate_tree.pack(fill="x")
        self.use_button = ttk.Button(frame, text="Use selected candidate", command=self.use_candidate)
        self.use_button.pack(fill="x", pady=5)
        for key, title in (("name", "Device name"), ("host", "Local IP address or hostname"),
                           ("username", "SSH username"), ("port", "SSH port"),
                           ("tailscale", "Optional private Tailscale address")):
            self.entry(frame, key, title)

    def build_trust(self):
        frame = ttk.Frame(self.content)
        self.pages.append(frame)
        self.paragraph(frame, "Get the server's PUBLIC host key and SHA256 fingerprint through a trusted local console or administrator channel. This verifies the server identity, separately from your login password or private login key. Never paste a private key or password. No key scan or connection happens here.")
        self.entry(frame, "public_key", "Ed25519 public host key (ssh-ed25519 …)")
        self.entry(frame, "expected", "Expected SHA256 fingerprint from the independent channel")
        self.paragraph(frame, variable=self.preview)
        ttk.Button(frame, text="Preview derived fingerprint", command=self.preview_key).pack(fill="x", pady=6)
        self.ack_button = ttk.Checkbutton(frame, text="I checked the fingerprint independently",
                                        variable=self.ack, style="Device.TCheckbutton")
        self.ack_button.pack(anchor="w", pady=10)
        self.paragraph(frame, "The preview is calculated from your pasted public key. It is not independent evidence and never fills the expected fingerprint.")

    def build_review(self):
        frame = ttk.Frame(self.content)
        self.pages.append(frame)
        self.review = tk.StringVar()
        self.paragraph(frame, variable=self.review)
        self.paragraph(frame, "Save registers this identity locally. It does not connect, test compatibility or authorize installation. The optional private address is saved separately; a failure there leaves the device registered and the private address unsaved.")

    def resize(self, event):
        self.canvas.itemconfigure(self.body_window, width=event.width)
        def wrap(widget):
            for child in widget.winfo_children():
                if isinstance(child, ttk.Label):
                    child.configure(wraplength=max(160, event.width-44))
                wrap(child)
        wrap(self.body)

    def scroll(self, event):
        if isinstance(event.widget, ttk.Treeview):
            return
        delta = getattr(event, "delta", 0)
        direction = (-1 if delta > 0 else 1) if delta else (-1 if event.num == 4 else 1)
        self.canvas.yview_scroll(direction*3, "units")
        return "break"

    def reveal_focus(self, event):
        self.window.update_idletasks()
        widget = event.widget
        top = widget.winfo_rooty()-self.canvas.winfo_rooty()
        bottom = top+widget.winfo_height()
        height = self.canvas.winfo_height()
        if top < 0 or bottom > height:
            total = max(1, self.body.winfo_height())
            offset = top if top < 0 else bottom-height
            self.canvas.yview_moveto((self.canvas.canvasy(0)+offset)/total)

    def restyle(self):
        self.window.configure(background=self.app.tokens["bg"])
        self.canvas.configure(background=self.app.tokens["bg"])

    def controls(self):
        state = "disabled" if self.app.busy else "normal"
        for button in (self.next, self.discover_button, self.use_button):
            button.configure(state=state)
        self.back.configure(state="normal" if self.step > 0 and not self.app.busy else "disabled")

    def show_step(self):
        for page in self.pages:
            page.pack_forget()
        self.pages[self.step].pack(fill="x")
        self.title.configure(text=("1. Connection details", "2. Verify server identity", "3. Review and save")[self.step])
        self.next.configure(text="Save device" if self.step == 2 else "Next")
        self.controls()
        self.canvas.yview_moveto(0)

    def previous(self):
        if not self.app.busy and self.step:
            self.step -= 1
            self.feedback.set("")
            self.show_step()

    def preview_key(self):
        try:
            value = fingerprint(self.vars["public_key"].get())
        except LOCAL_ERRORS:
            self.preview.set("Public host key: enter a valid Ed25519 public key without a comment.")
        else:
            self.preview.set("Derived fingerprint preview: " + value)

    def advance(self):
        if self.app.busy or self.closed:
            return
        values = {key: var.get() for key, var in self.vars.items()}
        try:
            if self.step == 0:
                connection_details(*(values[key] for key in ("name", "host", "username", "port", "tailscale")))
            else:
                self.draft = prepare_enrollment(*(values[key] for key in (
                    "name", "host", "username", "port", "tailscale", "public_key", "expected")), self.ack.get())
        except FormError as error:
            self.feedback.set(str(error))
            return
        if self.step == 2:
            saved, text = save_enrollment(self.app.registry, self.app.routes, self.draft)
            self.feedback.set(text)
            if saved:
                self.app.reload()
                self.page.tree.selection_set(self.draft.name)
                self.page.selected()
                self.page.result.set(text)
                self.close()
            return
        self.step += 1
        self.feedback.set("")
        if self.step == 2:
            d = self.draft
            self.review.set(f"Name: {d.name}\nAddress: {d.device.host}\nSSH: {d.device.username} · port {d.device.port}\n"
                            f"Independently confirmed fingerprint:\n{d.expected}\n"
                            f"Private address: {d.tailscale or 'Not supplied'}\nState after save: registered / not tested")
        self.show_step()

    def discover(self):
        if self.closed or self.app.busy:
            return
        self.feedback.set("Looking for local SSH services. Candidates are untrusted; no SSH connection will be made.")
        self.app.jobs.start(discovery.discover, self.discovery_result,
                            lambda: not self.closed and not self.app.closed)

    def discovery_result(self, report):
        self.candidate_tree.delete(*self.candidate_tree.get_children())
        self.candidates = report.get("candidates", []) if report.get("status") == "COMPLETED" else []
        for i, candidate in enumerate(self.candidates):
            self.candidate_tree.insert("", "end", iid=str(i), values=(f"{candidate.hostname} · {candidate.address}:{candidate.port} · untrusted",))
        self.feedback.set(("Untrusted SSH services found. Select a candidate or enter an address manually."
                           if self.candidates else "No SSH services found. Enter an address manually.")
                          if report.get("status") == "COMPLETED" else message(report))

    def use_candidate(self):
        selected = self.candidate_tree.selection()
        if not selected or self.app.busy:
            return
        try:
            device = discovery.select_candidate(self.candidates[int(selected[0])], self.vars["username"].get())
        except LOCAL_ERRORS:
            self.feedback.set("Candidate or SSH username is invalid. Enter connection details manually.")
            return
        self.vars["host"].set(device.host)
        self.vars["port"].set(str(device.port))
        self.feedback.set("Candidate copied · untrusted. Verify its identity independently before saving.")

    def destroyed(self, event):
        if event.widget is self.window:
            self.closed = True
            if self.page.wizard is self:
                self.page.wizard = None

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.page.wizard = None
        self.window.destroy()

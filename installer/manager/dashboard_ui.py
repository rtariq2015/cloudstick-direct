"""Tokenized presentation for explicit-refresh monitoring. No device operations."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from appearance import CHOICES, DARK, LIGHT, service_presentation
from icons import draw_nav_icon

PAGES = ("Overview", "Devices", "Installation", "Files", "Terminal", "Services",
         "Backup", "Updates", "Diagnostics", "Settings")


class RoundedCard(tk.Canvas):
    """Single rounded surface implementation, measured from native children."""
    def __init__(self, parent, ui, minimum=120):
        super().__init__(parent, highlightthickness=0, width=1, height=minimum)
        self.ui, self.minimum = ui, minimum
        self.body = tk.Frame(self)
        ui.paint(self, background="bg")
        ui.paint(self.body, background="surface")
        self._window = self.create_window(18, 18, anchor="nw", window=self.body)
        self.bind("<Configure>", self._resize)
        self.body.bind("<Configure>", self._measure)
        ui.surfaces.append(self)

    def _measure(self, _event=None):
        desired = max(self.minimum, self.body.winfo_reqheight() + 36)
        if self.winfo_reqheight() != desired:
            self.configure(height=desired)

    def _resize(self, event=None):
        width, height, radius = self.winfo_width()-2, self.winfo_height()-3, 14
        points = (radius, 1, width-radius, 1, width, 1, width, radius,
                  width, height-radius, width, height, width-radius, height,
                  radius, height, 1, height, 1, height-radius, 1, radius, 1, 1)
        self.delete("surface")
        self.create_polygon(points, smooth=True, splinesteps=24,
                            fill=self.ui.tokens["surface"], outline=self.ui.tokens["border"],
                            width=1, tags="surface")
        self.tag_lower("surface")
        self.itemconfigure(self._window, width=max(1, self.winfo_width()-36))


class Tooltip:
    """Text for icon-only navigation on both hover and keyboard focus."""
    def __init__(self, ui, widget, text):
        self.ui, self.widget, self.text = ui, widget, text
        self.window = None
        for event in ("<Enter>", "<FocusIn>"):
            widget.bind(event, self.show, add="+")
        for event in ("<Leave>", "<FocusOut>", "<Unmap>", "<Destroy>"):
            widget.bind(event, self.hide, add="+")

    def show(self, _event=None):
        if not self.ui.collapsed or self.window is not None:
            return
        window = self.window = tk.Toplevel(self.widget)
        window.overrideredirect(True)
        window.geometry(f"+{self.widget.winfo_rootx()+self.widget.winfo_width()+6}"
                        f"+{self.widget.winfo_rooty()}")
        tk.Label(window, text=self.text, padx=12, pady=10,
                 bg=self.ui.tokens["ink"], fg=self.ui.tokens["surface"],
                 font=(self.ui.font_family, 10)).pack()

    def hide(self, _event=None):
        if self.window is not None:
            self.window.destroy()
            self.window = None


class DashboardUI:
    """Shared shell and panels, restyled in place so controller state survives."""
    def paint(self, widget, **roles):
        self.painted.append((widget, roles))
        widget.configure(**{key: self.tokens[role] for key, role in roles.items()})
        return widget

    def frame(self, parent, role="bg", **options):
        return self.paint(tk.Frame(parent, **options), background=role)

    def label(self, parent, text="", role="ink", surface="surface", size=10,
              bold=False, **options):
        widget = tk.Label(parent, text=text, font=(self.font_family, size, "bold" if bold else "normal"),
                          anchor="w", justify="left", bd=0, **options)
        if "wraplength" in options:
            widget.bind("<Configure>", lambda event: widget.configure(wraplength=max(1, event.width)))
        return self.paint(widget, background=surface, foreground=role)

    def card(self, parent, title, note=None):
        card = RoundedCard(parent, self)
        if title:
            self.label(card.body, title, size=13, bold=True).pack(anchor="w", pady=(0, 10))
        if note:
            label = self.label(card.body, note, role="muted", wraplength=300)
            label.pack(fill="x", pady=(0, 12))
            self.wrapping.append(label)
        return card

    def build_ui(self):
        root = self.root
        self.painted, self.surfaces, self.wrapping = [], [], []
        self.theme = self.appearance.resolve()
        self.tokens = DARK if self.theme == "Dark" else LIGHT
        self.collapsed = False
        self.font_family = "Inter" if "Inter" in tkfont.families(root) else "TkDefaultFont"
        root.title("CloudStick Direct Manager")
        root.geometry("1280x860")
        root.minsize(720, 600)
        self.paint(root, background="bg")
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.configure_styles()
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)
        self.build_sidebar()
        self.build_header()
        viewport = ttk.Frame(root)
        viewport.grid(row=1, column=1, sticky="nsew")
        viewport.columnconfigure(0, weight=1)
        viewport.rowconfigure(0, weight=1)
        self.content_canvas = self.paint(tk.Canvas(viewport, highlightthickness=0, width=1), background="bg")
        self.content_canvas.grid(row=0, column=0, sticky="nsew")
        self.content_scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=self.content_canvas.yview)
        self.content_scrollbar.grid(row=0, column=1, sticky="ns")
        self.content_canvas.configure(yscrollcommand=self.content_scrollbar.set)
        self.content = ttk.Frame(self.content_canvas, padding=24)
        self.content_window = self.content_canvas.create_window(0, 0, anchor="nw", window=self.content)
        self.content.bind("<Configure>", lambda e: self.content_canvas.configure(
            scrollregion=self.content_canvas.bbox("all")))
        self.content_canvas.bind("<Configure>", self.resize_content)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            root.bind(event, self.scroll_wheel, add="+")
        root.bind("<FocusIn>", self.focus_regained, add="+")
        root.bind("<FocusIn>", self.ensure_visible, add="+")
        self.page_title = tk.StringVar(value="Overview")
        ttk.Label(self.content, textvariable=self.page_title, font=(self.font_family, 26, "bold")).pack(anchor="w")
        self.subtitle = ttk.Label(self.content, style="Muted.TLabel", wraplength=750)
        self.subtitle.pack(fill="x", pady=(4, 12))
        self.overview = ttk.Frame(self.content)
        self.overview.pack(fill="x")
        self.build_connection()
        self.build_metrics()
        self.panels = ttk.Frame(self.overview)
        self.panels.pack(fill="x", pady=(12, 0))
        self.build_services()
        self.build_information()
        self.build_secondary()
        self.footer = ttk.Label(self.overview, style="Muted.TLabel", wraplength=750,
            text="Read-only snapshots · No automatic connections or installation")
        self.footer.pack(fill="x", pady=(20, 8))
        self.placeholder = self.frame(self.content, "surface", padx=24, pady=30)
        self.label(self.placeholder, "Not implemented yet", size=18, bold=True).pack(anchor="w")
        self.placeholder_detail = self.label(self.placeholder, role="muted", wraplength=400)
        self.placeholder_detail.pack(fill="x", pady=(12, 0))
        self.build_settings()
        from devices_ui import DevicesPage
        self.devices_page = DevicesPage(self)
        self.current_page = "Overview"
        self._compact = None
        self.show_page("Overview")

    def configure_styles(self):
        t, s, family = self.tokens, self.style, self.font_family
        s.configure(".", font=(family, 10), background=t["bg"], foreground=t["ink"])
        s.configure("TFrame", background=t["bg"])
        for prefix, bg in (("", "bg"), ("Surface.", "surface")):
            s.configure(prefix+"TLabel", background=t[bg], foreground=t["ink"])
            s.configure(prefix+"TFrame", background=t[bg])
        s.configure("Muted.TLabel", background=t["bg"], foreground=t["muted"])
        s.configure("TButton", padding=(14, 11), background=t["raised"], foreground=t["ink"],
                    bordercolor=t["border"], lightcolor=t["raised"], darkcolor=t["raised"],
                    relief="raised", borderwidth=1)
        s.map("TButton", background=[("disabled", t["disabled_bg"]), ("pressed", t["border"]),
                                    ("active", t["hover"]), ("!disabled", t["raised"])],
              foreground=[("disabled", t["disabled"]), ("!disabled", t["ink"])],
              bordercolor=[("focus", t["accent"]), ("!focus", t["border"])],
              relief=[("pressed", "sunken"), ("!pressed", "raised")])
        s.configure("Accent.TButton", background=t["accent"], foreground=t["on_accent"],
                    bordercolor=t["accent"], lightcolor=t["accent"], darkcolor=t["accent"])
        s.map("Accent.TButton", background=[("disabled", t["disabled_bg"]), ("!disabled", t["accent"])],
              foreground=[("disabled", t["disabled"]), ("!disabled", t["on_accent"])])
        s.configure("TCombobox", padding=(10, 11), background=t["surface"],
                    fieldbackground=t["surface"], foreground=t["ink"], arrowcolor=t["muted"],
                    bordercolor=t["border"], lightcolor=t["surface"], darkcolor=t["surface"])
        def states(normal, active=None):
            return [("disabled", t["disabled_bg"]), ("pressed", t[active or normal]),
                    ("active", t[active or normal]), ("readonly", t[normal]),
                    ("!disabled", t[normal])]
        s.map("TCombobox", background=states("surface", "hover"),
              fieldbackground=states("surface"),
              foreground=[("disabled", t["disabled"]), ("!disabled", t["ink"])],
              arrowcolor=[("disabled", t["disabled"]), ("!disabled", t["muted"])],
              selectbackground=states("surface"),
              selectforeground=[("disabled", t["disabled"]), ("!disabled", t["ink"])],
              bordercolor=[("focus", t["accent"]), ("!focus", t["border"])],
              lightcolor=states("surface", "hover"), darkcolor=states("surface", "hover"))
        self.restyle_combobox_popups()
        s.configure("Metric.Horizontal.TProgressbar", background=t["accent"], troughcolor=t["raised"],
                    bordercolor=t["raised"], lightcolor=t["accent"], darkcolor=t["accent"],
                    borderwidth=0, thickness=7)
        s.configure("Treeview", rowheight=38, background=t["surface"], fieldbackground=t["surface"],
                    foreground=t["ink"], borderwidth=0, bordercolor=t["surface"],
                    lightcolor=t["surface"], darkcolor=t["surface"])
        s.configure("Treeview.Heading", background=t["raised"], foreground=t["muted"],
                    font=(family, 9, "bold"), padding=(8, 10), relief="flat")
        s.map("Treeview.Heading", background=[("active", t["raised"])], foreground=[("active", t["muted"])])
        s.map("Treeview", background=[("selected", t["raised"])], foreground=[("selected", t["ink"])])
        s.configure("TScrollbar", background=t["border"], troughcolor=t["bg"],
                    bordercolor=t["bg"], lightcolor=t["border"], darkcolor=t["border"],
                    arrowcolor=t["muted"], arrowsize=12)
        for option in ("background", "lightcolor", "darkcolor"):
            s.map("TScrollbar", **{option: [("disabled", t["raised"]), ("pressed", t["accent"]),
                  ("active", t["hover"]), ("!disabled", t["border"])]})
        for option, role in (("troughcolor", "bg"), ("bordercolor", "bg"), ("arrowcolor", "muted")):
            s.map("TScrollbar", **{option: [("disabled", t[role]), ("pressed", t[role]),
                  ("active", t[role]), ("!disabled", t[role])]})
        self.service_colors = dict(active=t["success"], inactive=t["muted"], failed=t["danger"],
                                   **{"not-installed": t["warning"]}, masked=t["purple"],
                                   unknown=t["muted"], transition=t["transition"])
        if hasattr(self, "services"):
            for state, color in self.service_colors.items():
                self.services.tag_configure(state, foreground=color)

    def restyle_combobox_popups(self):
        # Tk caches withdrawn popdowns. Configure the native listboxes, preserving
        # their bindings, selection and grab behavior; never replace the popup.
        for name in ("theme_control", "settings_theme", "devices", "route"):
            combo = getattr(self, name, None)
            if combo is None:
                continue
            colors = dict(background=self.tokens["surface"], foreground=self.tokens["ink"],
                          selectBackground=self.tokens["accent"], selectForeground=self.tokens["on_accent"])
            for option, color in colors.items():
                self.root.option_add(str(combo)+"*Listbox."+option, color)
            popup = combo.tk.call("ttk::combobox::PopdownWindow", str(combo))
            pending = [popup]
            while pending:
                widget = pending.pop()
                if combo.tk.call("winfo", "class", widget) == "Listbox":
                    options = [item for key, value in colors.items() for item in ("-"+key.lower(), value)]
                    combo.tk.call(widget, "configure", *options)
                pending.extend(combo.tk.splitlist(combo.tk.call("winfo", "children", widget)))

    def build_sidebar(self):
        self.sidebar = self.frame(self.root, "navy", width=208)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.columnconfigure(0, weight=1)
        self.sidebar.rowconfigure(1, weight=1)
        self.brand = self.label(self.sidebar, "C /  CloudStick", role="nav_text", surface="navy", size=14, bold=True)
        self.brand.grid(row=0, column=0, sticky="ew", padx=18, pady=26)
        self.nav_canvas = self.paint(tk.Canvas(self.sidebar, width=1, highlightthickness=0), background="navy")
        self.nav_canvas.grid(row=1, column=0, sticky="nsew")
        self.nav_scrollbar = ttk.Scrollbar(self.sidebar, orient="vertical", command=self.nav_canvas.yview)
        self.nav_scrollbar.grid(row=1, column=1, sticky="ns")
        def scroll_state(first, last):
            self.nav_scrollbar.set(first, last)
            if float(last)-float(first) >= .999:
                self.nav_scrollbar.grid_remove()
            else:
                self.nav_scrollbar.grid()
        self.nav_canvas.configure(yscrollcommand=scroll_state)
        nav = self.frame(self.nav_canvas, "navy")
        window = self.nav_canvas.create_window(0, 0, anchor="nw", window=nav)
        self.nav_canvas.bind("<Configure>", lambda e: self.nav_canvas.itemconfigure(window, width=e.width))
        nav.bind("<Configure>", lambda e: self.nav_canvas.configure(scrollregion=self.nav_canvas.bbox("all")))
        self.nav_buttons, self.nav_icons, self.tooltips = {}, {}, {}
        for index, page in enumerate(PAGES):
            button = self.paint(tk.Button(nav, text=page, anchor="w", relief="flat", bd=0,
                font=(self.font_family, 10), padx=43, pady=12, highlightthickness=1,
                takefocus=True, cursor="hand2", command=lambda name=page: self.show_page(name)),
                background="navy", foreground="nav_text", activebackground="nav_selected",
                activeforeground="nav_text", highlightbackground="navy", highlightcolor="focus")
            button.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[page] = button
            icon = tk.Canvas(button, width=20, height=20, highlightthickness=0)
            icon.place(x=12, rely=.5, anchor="w")
            icon.bind("<Button-1>", lambda e, b=button: b.invoke())
            self.nav_icons[page] = icon
            tip = Tooltip(self, button, page)
            self.tooltips[page] = tip
            icon.bind("<Enter>", tip.show)
            icon.bind("<Leave>", tip.hide)
            for key, offset in (("Down", 1), ("Up", -1), ("Right", 1), ("Left", -1)):
                button.bind("<"+key+">", lambda e, i=index, d=offset: self.focus_nav((i+d) % len(PAGES)))
            button.bind("<Return>", lambda e, b=button: b.invoke())
            button.bind("<FocusIn>", lambda e, i=index: self.reveal_nav(i), add="+")
        self.nav_footer = self.label(self.sidebar, "Read-only monitoring\nOther sections: UI previews",
                                     role="nav_text", surface="navy", size=9, wraplength=164)
        self.nav_footer.grid(row=2, column=0, sticky="ew", padx=18, pady=18)

    def build_header(self):
        self.header = self.frame(self.root, "surface", padx=18, pady=12)
        self.header.grid(row=0, column=1, sticky="ew")
        self.header.columnconfigure(1, weight=1)
        self.collapse_button = ttk.Button(self.header, text="☰", width=3, command=self.toggle_sidebar)
        self.collapse_button.grid(row=0, column=0, rowspan=2, padx=(0, 12))
        self.header_title = self.label(self.header, "CloudStick Direct Manager", size=12, bold=True)
        self.header_title.grid(row=0, column=1, sticky="w")
        self.label(self.header, "Development preview", role="muted", size=9).grid(
            row=1, column=1, sticky="w", pady=(4, 0))
        self.appearance_var = tk.StringVar(value=self.appearance.choice)
        self.theme_control = ttk.Combobox(self.header, textvariable=self.appearance_var,
                                          values=CHOICES, state="readonly", width=13)
        self.theme_control.grid(row=0, column=2, rowspan=2, padx=(12, 0))
        self.theme_control.bind("<<ComboboxSelected>>", self.change_appearance)

    def build_connection(self):
        self.connection_card = self.card(self.overview, None)
        self.connection_card.pack(fill="x", pady=(0, 14))
        self.controls = ttk.Frame(self.connection_card.body, style="Surface.TFrame")
        self.controls.pack(fill="x")
        self.device, self.mode = tk.StringVar(), tk.StringVar(value="automatic")
        self.status = tk.StringVar(value="Select an enrolled device and refresh.")
        self.connection_state = tk.StringVar(value="No reading")
        self.receipt = tk.StringVar(value="Last successful refresh: Unavailable · local manager receipt")
        self.control_groups = [ttk.Frame(self.controls, style="Surface.TFrame") for _ in range(3)]
        for group, title in zip(self.control_groups, ("Managed device", "Connection route", "")):
            if title:
                self.label(group, title, role="muted", size=9, bold=True).pack(anchor="w", pady=(0, 4))
        self.devices = ttk.Combobox(self.control_groups[0], textvariable=self.device, state="readonly", width=16)
        self.devices.pack(fill="x")
        self.route = ttk.Combobox(self.control_groups[1], textvariable=self.mode, state="readonly",
                                  values=("automatic", "local", "tailscale"), width=12)
        self.route.pack(fill="x")
        self.refresh_button = ttk.Button(self.control_groups[2], text="Refresh status", style="Accent.TButton", command=self.refresh)
        self.refresh_button.pack(side="left", padx=(0, 8))
        self.reload_button = ttk.Button(self.control_groups[2], text="Reload devices", command=self.reload)
        self.reload_button.pack(side="left")
        self.device.trace_add("write", self.selection_changed)
        self.mode.trace_add("write", self.selection_changed)
        from ssh_auth import CHOICES, KEY
        self.authentication = tk.StringVar(value=KEY)
        auth_row = ttk.Frame(self.connection_card.body, style="Surface.TFrame")
        auth_row.pack(fill="x", pady=(8, 0))
        self.label(auth_row, "SSH sign-in · session only", role="muted", size=9).pack(anchor="w")
        self.auth_choice = ttk.Combobox(auth_row, textvariable=self.authentication, state="readonly",
                                        values=CHOICES, width=30)
        self.auth_choice.pack(anchor="w")
        self.authentication.trace_add("write", self.selection_changed)
        self.label(self.connection_card.body, "Password: never saved. One prompt per route (at most two); up to 60 extra seconds per route.",
                   role="muted", size=9, wraplength=280).pack(fill="x", pady=(4, 0))
        self.snapshot_label = self.label(self.connection_card.body, textvariable=self.connection_state, bold=True)
        self.snapshot_label.pack(anchor="w", pady=(10, 2))
        self.status_label = self.label(self.connection_card.body, textvariable=self.status, role="muted", wraplength=700)
        self.status_label.pack(fill="x")
        self.receipt_label = self.label(self.connection_card.body, textvariable=self.receipt, role="muted", size=9, wraplength=700)
        self.receipt_label.pack(fill="x", pady=(3, 0))

    def build_metrics(self):
        ttk.Label(self.overview, text="System overview", font=(self.font_family, 14, "bold")).pack(anchor="w", pady=(0, 12))
        self.cards_frame = ttk.Frame(self.overview)
        self.cards_frame.pack(fill="x")
        self.values, self.display_values, self.metric_cards, self.metric_bars, self.metric_notes = [], [], [], [], []
        for index, (title, icon_name) in enumerate((("CPU usage", "Services"), ("RAM used", "Devices"),
                ("System storage", "Files"), ("Temperature", "Diagnostics"))):
            card = RoundedCard(self.cards_frame, self, minimum=158)
            self.metric_cards.append(card)
            heading = self.frame(card.body, "surface")
            heading.pack(fill="x")
            icon = self.paint(tk.Canvas(heading, width=20, height=20, highlightthickness=0), background="surface")
            icon.pack(side="right")
            # Store descriptors so vector strokes follow theme changes too.
            if not hasattr(self, "metric_icons"):
                self.metric_icons = []
            self.metric_icons.append((icon, icon_name))
            draw_nav_icon(icon, icon_name, self.tokens["accent"])
            self.label(heading, title, role="muted", size=9).pack(side="left")
            value, display = tk.StringVar(value="Unavailable"), tk.StringVar(value="—")
            self.values.append(value)
            self.display_values.append(display)
            value.trace_add("write", lambda *args, v=value, d=display: d.set("—" if v.get()=="Unavailable" else v.get()))
            self.label(card.body, textvariable=display, size=25, bold=True).pack(anchor="w", pady=(12, 10))
            if index < 3:
                bar = ttk.Progressbar(card.body, maximum=100, value=0, style="Metric.Horizontal.TProgressbar")
                bar.pack(fill="x", pady=(0, 10))
                self.metric_bars.append(bar)
            note = tk.StringVar(value="Unavailable · no reading")
            self.metric_notes.append(note)
            self.label(card.body, textvariable=note, role="muted", size=9).pack(anchor="w")
            if index == 2:
                self.label(card.body, "Root / system filesystem", role="muted", size=9).pack(anchor="w", pady=(5, 0))

    def build_services(self):
        self.services_card = self.card(self.panels, "Service health", "Last-read states, not a live connection.")
        self.services = ttk.Treeview(self.services_card.body, columns=("service", "state", "label"), show="headings", height=8)
        for name, title, width in (("service", "Service", 190), ("state", "Raw state", 100), ("label", "Health", 110)):
            self.services.heading(name, text=title, anchor="w")
            self.services.column(name, width=width, minwidth=70, stretch=True)
        self.services.pack(fill="x")
        for state, color in self.service_colors.items():
            self.services.tag_configure(state, foreground=color)
        # Compatibility attributes for callers; the health column replaces the old legend.
        self.legend_labels = []

    def build_information(self):
        self.information_card = self.card(self.panels, "System information")
        self.info_values = {}
        for key, title in (("boot_target", "Boot target"), ("uptime_seconds", "Uptime (seconds)"),
                           ("memory_total", "RAM total"), ("storage_total", "System disk total")):
            self.label(self.information_card.body, title, role="muted", size=9).pack(anchor="w", pady=(10, 4))
            variable = tk.StringVar(value="Unavailable")
            self.info_values[key] = variable
            self.label(self.information_card.body, textvariable=variable, bold=True).pack(anchor="w")
        self.detail = tk.StringVar(value="Boot target and uptime unavailable.")
        self.detail_label = self.label(self.information_card.body, textvariable=self.detail, role="muted", size=9, wraplength=240)
        self.detail_label.pack(fill="x", pady=(16, 0))

    def build_secondary(self):
        self.secondary = ttk.Frame(self.overview)
        self.secondary.pack(fill="x", pady=(16, 0))
        self.managed_card = self.card(self.secondary, "Managed devices")
        self.managed_names = tk.StringVar(value="No registered devices. Open Devices to add one.")
        self.managed_label = self.label(self.managed_card.body, textvariable=self.managed_names, role="muted", wraplength=300)
        self.managed_label.pack(fill="x")
        self.wrapping.append(self.managed_label)
        self.actions_card = self.card(self.secondary, "Quick actions")
        self.action_buttons = []
        for text, command in (("View devices", lambda: self.show_page("Devices")),
                              ("View diagnostics", lambda: self.show_page("Diagnostics"))):
            button = ttk.Button(self.actions_card.body, text=text, command=command)
            button.pack(fill="x", pady=4)
            self.action_buttons.append(button)
        self.label(self.actions_card.body, "Installation, reboot, backup and service changes are unavailable here.",
                   role="muted", size=9, wraplength=280).pack(fill="x", pady=(10, 0))
        self.history_card = self.card(self.secondary, "Performance history", "History unavailable")
        self.label(self.history_card.body, "Each refresh shows one snapshot. No history is collected.",
                   role="muted", wraplength=300).pack(fill="x")
        self.activity_card = self.card(self.secondary, "Recent activity", "Activity unavailable")
        self.label(self.activity_card.body, "Activity is unavailable. This manager receives no activity feed.",
                   role="muted", wraplength=300).pack(fill="x")
        self.secondary_cards = (self.managed_card, self.actions_card, self.history_card, self.activity_card)

    def build_settings(self):
        self.settings = self.card(self.content, "Appearance", "Personalize this manager on this computer.")
        self.label(self.settings.body, "Color theme", bold=True).pack(anchor="w", pady=(8, 8))
        self.settings_theme = ttk.Combobox(self.settings.body, textvariable=self.appearance_var,
                                          state="readonly", values=CHOICES, width=20)
        self.settings_theme.pack(anchor="w")
        self.settings_theme.bind("<<ComboboxSelected>>", self.change_appearance)
        self.label(self.settings.body,
            "Follow system checks the desktop theme when this manager opens, when selected, and when you return to it. "
            "If the desktop preference cannot be detected, Light is used. "
            "Your theme choice is saved on this computer.",
            role="muted", wraplength=420).pack(fill="x", pady=(18, 0))
        self.restyle_combobox_popups()
        self.appearance_message = tk.StringVar()
        self.label(self.settings.body, textvariable=self.appearance_message, role="muted", wraplength=420).pack(fill="x", pady=(12, 0))

    def change_appearance(self, _event=None):
        self.appearance.save(self.appearance_var.get())
        self.appearance_message.set(self.appearance.error)
        self.apply_theme()

    def focus_regained(self, event):
        if event.widget == self.root and self.appearance.choice == "Follow system":
            self.apply_theme()

    def apply_theme(self):
        resolved = self.appearance.resolve()
        if resolved == self.theme:
            return
        for tip in self.tooltips.values():
            tip.hide()
        self.theme = resolved
        self.tokens = DARK if resolved == "Dark" else LIGHT
        self.configure_styles()
        for widget, roles in self.painted:
            widget.configure(**{key: self.tokens[role] for key, role in roles.items()})
        for card in self.surfaces:
            card._resize()
        for icon, name in self.metric_icons:
            draw_nav_icon(icon, name, self.tokens["accent"])
        self.devices_page.restyle()
        self.style_navigation()

    def style_navigation(self):
        for name, button in self.nav_buttons.items():
            role = "nav_selected" if name == self.current_page else "navy"
            button.configure(bg=self.tokens[role])
            self.nav_icons[name].configure(bg=self.tokens[role])
            draw_nav_icon(self.nav_icons[name], name, self.tokens["nav_text"])

    def show_page(self, page):
        if page not in PAGES:
            return
        self.current_page = page
        self.page_title.set(page)
        self.style_navigation()
        for panel in (self.overview, self.placeholder, self.settings, self.devices_page.frame):
            panel.pack_forget()
        if page == "Overview":
            self.subtitle.configure(text="Your devices, at a glance. Every reading starts with an explicit refresh.")
            self.overview.pack(fill="x")
        elif page == "Devices":
            self.subtitle.configure(text="Registered identities and explicit read-only checks. No automatic connections.")
            self.devices_page.frame.pack(fill="x")
        elif page == "Settings":
            self.subtitle.configure(text="Manager preferences · Appearance is saved locally.")
            self.settings.pack(fill="x")
        else:
            self.subtitle.configure(text="Interface preview · This section is not implemented.")
            self.placeholder_detail.configure(text=page+" is unavailable. This section is a presentation-only placeholder.")
            self.placeholder.pack(fill="x", pady=(8, 0))
        self.content_canvas.yview_moveto(0)

    def toggle_sidebar(self):
        self.collapsed = not self.collapsed
        for name, button in self.nav_buttons.items():
            button.configure(text="" if self.collapsed else name, padx=0 if self.collapsed else 43)
            self.tooltips[name].hide()
        self.brand.configure(text="C /" if self.collapsed else "C /  CloudStick")
        self.nav_footer.configure(text="Read\nonly" if self.collapsed else "Read-only monitoring\nOther sections: UI previews")
        self.resize_sidebar()

    def resize_sidebar(self):
        width = 72 if self.collapsed else (208 if self.root.winfo_width() >= 1000 else 176)
        self.sidebar.configure(width=width)
        self.brand.configure(font=(self.font_family, 14 if width >= 208 else 11, "bold"))
        self.nav_footer.configure(wraplength=width-36)

    def focus_nav(self, index):
        self.nav_buttons[PAGES[index]].focus_set()
        return "break"

    def reveal_nav(self, index):
        total = max(1, self.nav_canvas.bbox("all")[3])
        button = self.nav_buttons[PAGES[index]]
        top = button.winfo_y()
        visible_top = self.nav_canvas.canvasy(0)
        if top < visible_top:
            self.nav_canvas.yview_moveto(top/total)
        elif top+button.winfo_height() > visible_top+self.nav_canvas.winfo_height():
            self.nav_canvas.yview_moveto((top+button.winfo_height()-self.nav_canvas.winfo_height())/total)

    def ensure_visible(self, event):
        widget = event.widget
        if not isinstance(widget, (tk.Button, ttk.Button, ttk.Combobox, ttk.Treeview, ttk.Entry, ttk.Radiobutton)):
            return
        ancestor = widget
        while ancestor is not None and ancestor != self.content:
            ancestor = getattr(ancestor, "master", None)
        if ancestor is None:
            return
        self.root.update_idletasks()
        canvas = self.content_canvas
        top = widget.winfo_rooty()-canvas.winfo_rooty()
        height = canvas.winfo_height()
        if top < 0 or top+widget.winfo_height() > height:
            total = max(1, canvas.bbox("all")[3])
            offset = top if top < 0 else top+widget.winfo_height()-height
            canvas.yview_moveto((canvas.canvasy(0)+offset)/total)

    def resize_content(self, event):
        self.content_canvas.itemconfigure(self.content_window, width=event.width)
        self.reflow(event.width)

    def reflow(self, width):
        available = max(300, width-48)
        self.resize_sidebar()
        for label in (self.subtitle, self.status_label, self.receipt_label, self.footer, self.placeholder_detail):
            label.configure(wraplength=max(200, available-36))
        compact = width < 1000
        # The header can use two rows at narrow widths without squeezing its title.
        header_needed = (self.header_title.winfo_reqwidth()+self.theme_control.winfo_reqwidth()
                         +self.collapse_button.winfo_reqwidth()+72)
        if self.header.winfo_width() < header_needed:
            self.theme_control.grid_configure(row=2, column=1, rowspan=1, sticky="w", padx=0, pady=(8, 0))
        else:
            self.theme_control.grid_configure(row=0, column=2, rowspan=2, sticky="e", padx=(12, 0), pady=0)
        if compact == self._compact:
            return
        self._compact = compact
        columns = 2 if compact else 4
        for i in range(4):
            self.cards_frame.columnconfigure(i, weight=1 if i < columns else 0, uniform="metrics" if i < columns else "")
        for i, card in enumerate(self.metric_cards):
            card.grid(row=i//columns, column=i % columns, sticky="nsew",
                      padx=(0 if i % columns == 0 else 6, 6 if i % columns < columns-1 else 0), pady=(0, 12))
        for group in self.control_groups:
            group.grid_forget()
        for i in range(3):
            self.controls.columnconfigure(i, weight=1 if i < 2 else 0)
        self.control_groups[0].grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.control_groups[1].grid(row=0, column=1, sticky="ew")
        self.control_groups[2].grid(row=1 if compact else 0, column=0 if compact else 2,
            columnspan=2 if compact else 1, sticky="sw", padx=(0 if compact else 12, 0), pady=(8 if compact else 0, 0))
        self.panels.columnconfigure(0, weight=2)
        self.panels.columnconfigure(1, weight=0 if compact else 1)
        self.services_card.grid(row=0, column=0, sticky="nsew", padx=(0, 0 if compact else 8))
        self.information_card.grid(row=1 if compact else 0, column=0 if compact else 1,
                                   sticky="nsew", pady=(16 if compact else 0, 0))
        for i in range(2):
            self.secondary.columnconfigure(i, weight=1, uniform="secondary")
        # Short information cards share a column beside the taller action card.
        # Do not stretch an empty managed-device panel to the actions' height.
        for i, card in enumerate(self.secondary_cards):
            row, column = ((i, 0) if compact else ((0, 1) if i == 1 else (max(0, i-1), 0)))
            card.grid(row=row, column=column, rowspan=1 if compact or i != 1 else 3,
                      columnspan=2 if compact else 1, sticky="new",
                      padx=(8 if column else 0, 0), pady=(0, 12))

    def scroll_wheel(self, event):
        widget = event.widget
        if isinstance(widget, (ttk.Treeview, ttk.Combobox)):
            return
        canvas = self.content_canvas
        while widget is not None:
            if widget == self.nav_canvas:
                canvas = self.nav_canvas
                break
            widget = getattr(widget, "master", None)
        delta = getattr(event, "delta", 0)
        units = (-1 if delta > 0 else 1) if delta else (-1 if event.num == 4 else 1)
        canvas.yview_scroll(units*3, "units")
        return "break"

    def update_metric_bars(self, report=None):
        for index, (bar, key) in enumerate(zip(self.metric_bars, ("cpu_percent", "memory_used_percent", "storage_used_percent"))):
            value = report.get(key) if report else None
            bar.configure(value=0 if value is None else value)
            self.metric_notes[index].set("Unavailable · no reading" if value is None else "Last-read utilization")
        self.metric_notes[3].set("Last-read sensor value" if report and report.get("temperature_c") is not None else "Unavailable · no reading")

    def service_tag(self, state):
        return service_presentation(state)[1]

    def clear_snapshot_details(self):
        self.connection_state.set("No reading")
        self.receipt.set("Last successful refresh: Unavailable · local manager receipt")
        for value in self.info_values.values():
            value.set("Unavailable")

    def show_snapshot_details(self, report, receipt_time):
        self.connection_state.set("Last successful read")
        self.receipt.set("Last successful refresh: "+receipt_time+" · local manager receipt (UTC)")
        for key, variable in self.info_values.items():
            value = report.get(key)
            if value is None:
                text = "Unavailable"
            elif key in ("memory_total", "storage_total"):
                text = f"{value / 1024**3:.2f} GiB"
            else:
                text = str(value)
            variable.set(text)

    def update_managed_devices(self, names):
        self.managed_names.set("\n".join(names) if names else "No registered devices. Open Devices to add one.")

"""Presentation only for the explicit-refresh Tk dashboard."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#f3f5f9"
NAVY = "#13243c"
INK = "#192b43"
MUTED = "#617087"
BLUE = "#2563eb"
PAGES = ("Overview", "Devices", "Installation", "Files", "Terminal", "Services",
         "Backup", "Updates", "Diagnostics", "Settings")


class RoundedCard(tk.Canvas):
    """A native Tk surface with a rounded outline and ordinary child widgets."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG, highlightthickness=0, width=1, height=168)
        self.body = tk.Frame(self, bg="white")
        self._window = self.create_window(18, 18, anchor="nw", window=self.body)
        self.bind("<Configure>", self._resize)
        self.body.bind("<Configure>", self._measure)

    def _measure(self, _event):
        desired = max(154, self.body.winfo_reqheight() + 36)
        if self.winfo_reqheight() != desired:
            self.configure(height=desired)

    def _resize(self, event):
        width, height, radius = event.width - 1, event.height - 1, 12
        points = (radius, 1, width-radius, 1, width, 1, width, radius,
                  width, height-radius, width, height, width-radius, height,
                  radius, height, 1, height, 1, height-radius, 1, radius, 1, 1)
        self.delete("surface")
        self.create_polygon(points, smooth=True, splinesteps=24, fill="white",
                            outline="#dce3ed", width=1, tags="surface")
        self.tag_lower("surface")
        self.itemconfigure(self._window, width=max(1, event.width - 36))


def draw_nav_icon(canvas, page, color):
    """Small vector marks avoid downloaded assets and missing icon fonts."""
    canvas.delete("all")
    line = {"fill": color, "width": 1.5}
    box = {"outline": color, "width": 1.5}
    if page == "Overview":
        for x, y in ((2, 2), (11, 2), (2, 11), (11, 11)):
            canvas.create_rectangle(x, y, x+5, y+5, **box)
    elif page == "Devices":
        canvas.create_rectangle(2, 2, 18, 13, **box)
        canvas.create_line(10, 13, 10, 17, **line)
        canvas.create_line(6, 18, 14, 18, **line)
    elif page == "Installation":
        canvas.create_line(10, 2, 10, 13, **line)
        canvas.create_line(5, 9, 10, 14, 15, 9, **line)
        canvas.create_line(2, 13, 2, 18, 18, 18, 18, 13, **line)
    elif page == "Files":
        canvas.create_polygon(2, 5, 2, 17, 18, 17, 18, 6, 10, 6, 8, 3, 2, 3,
                              fill="", **box)
    elif page == "Terminal":
        canvas.create_line(3, 5, 8, 10, 3, 15, **line)
        canvas.create_line(11, 15, 17, 15, **line)
    elif page == "Services":
        for y, x in ((4, 7), (10, 13), (16, 7)):
            canvas.create_line(2, y, 18, y, **line)
            canvas.create_oval(x-2, y-2, x+2, y+2, fill=NAVY, **box)
    elif page == "Backup":
        canvas.create_rectangle(2, 10, 18, 18, **box)
        canvas.create_line(10, 2, 10, 13, **line)
        canvas.create_line(6, 6, 10, 2, 14, 6, **line)
    elif page == "Updates":
        canvas.create_arc(3, 3, 17, 17, start=35, extent=290, style="arc", **box)
        canvas.create_line(12, 2, 18, 3, 17, 9, **line)
    elif page == "Diagnostics":
        canvas.create_line(1, 11, 5, 11, 8, 4, 12, 17, 15, 10, 19, 10, **line)
    else:
        canvas.create_oval(4, 4, 16, 16, **box)
        canvas.create_oval(8, 8, 12, 12, **box)
        for points in ((10, 1, 10, 4), (10, 16, 10, 19), (1, 10, 4, 10),
                       (16, 10, 19, 10), (3, 3, 5, 5), (15, 15, 17, 17),
                       (3, 17, 5, 15), (15, 5, 17, 3)):
            canvas.create_line(*points, **line)


class DashboardUI:
    """Widget construction and local navigation; never performs device operations."""

    def build_ui(self):
        root = self.root
        families = set(tkfont.families(root))
        self.font_family = "Inter" if "Inter" in families else "Noto Sans"
        family = self.font_family
        root.title("CloudStick Direct Manager")
        root.geometry("1280x860")
        root.minsize(720, 600)
        root.configure(bg=BG)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=INK, font=(family, 10))
        style.configure("Surface.TFrame", background="white")
        style.configure("Surface.TLabel", background="white", foreground=INK)
        style.configure("TButton", font=(family, 10), padding=(16, 11),
                        background="white", foreground=INK, bordercolor="#dce3ed",
                        lightcolor="white", darkcolor="white", relief="flat", borderwidth=1)
        style.map("TButton", background=[("active", "#eaf0fa")])
        style.configure("Accent.TButton", background=BLUE, foreground="white",
                        bordercolor=BLUE, lightcolor=BLUE, darkcolor=BLUE, borderwidth=0)
        style.map("Accent.TButton", background=[("disabled", "#dce3ee"),
                                                 ("active", "#1d4ed8")],
                  foreground=[("disabled", "#617087")])
        style.configure("TCombobox", padding=(10, 11), font=(family, 10),
                        fieldbackground="white", background="white", arrowcolor=MUTED,
                        bordercolor="#dce3ed", lightcolor="white", darkcolor="white")
        style.map("TCombobox", fieldbackground=[("readonly", "white")],
                  selectbackground=[("readonly", "white")],
                  selectforeground=[("readonly", INK)])
        style.configure("Metric.Horizontal.TProgressbar", background=BLUE,
                        troughcolor="#edf2f8", bordercolor="#edf2f8",
                        lightcolor="#edf2f8", darkcolor="#edf2f8", borderwidth=0,
                        thickness=7)
        style.configure("Treeview", rowheight=36, font=(family, 10),
                        background="white", fieldbackground="white", foreground=INK,
                        borderwidth=0, bordercolor="white", lightcolor="white", darkcolor="white")
        style.configure("Treeview.Heading", font=(family, 10, "bold"),
                        padding=(12, 12), background="#eef2f8", foreground=INK,
                        relief="flat", bordercolor="#eef2f8", lightcolor="#eef2f8",
                        darkcolor="#eef2f8", borderwidth=0)
        style.layout("Modern.Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb", {"sticky": "nswe", "expand": 1})]})])
        style.configure("Modern.Vertical.TScrollbar", background="#c5d0df",
                        troughcolor=BG, bordercolor=BG, lightcolor="#c5d0df",
                        darkcolor="#c5d0df", borderwidth=0, arrowsize=10)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        sidebar = tk.Frame(root, bg=NAVY, width=208)
        self.sidebar = sidebar
        sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(1, weight=1)
        brand = tk.Frame(sidebar, bg=NAVY)
        brand.grid(row=0, column=0, sticky="ew", padx=15, pady=(22, 22))
        mark = tk.Canvas(brand, width=26, height=30, bg=NAVY, highlightthickness=0)
        mark.pack(side="left", padx=(0, 8))
        mark.create_polygon(3, 4, 15, 4, 23, 12, 23, 26, 11, 26, 3, 18,
                            fill="#5b8cff", outline="")
        mark.create_line(7, 9, 14, 9, 19, 14, 19, 21, fill="white", width=2)
        brand_text = tk.Frame(brand, bg=NAVY)
        brand_text.pack(side="left")
        tk.Label(brand_text, text="CloudStick", font=(family, 14, "bold"),
                 bg=NAVY, fg="white").pack(anchor="w")
        tk.Label(brand_text, text="Direct Manager", font=(family, 8),
                 bg=NAVY, fg="#a9bad2").pack(anchor="w", pady=(3, 0))
        self.nav_canvas = tk.Canvas(sidebar, bg=NAVY, highlightthickness=0, width=208)
        self.nav_canvas.grid(row=1, column=0, sticky="nsew")
        nav_scroll = ttk.Scrollbar(sidebar, orient="vertical", command=self.nav_canvas.yview)
        nav_scroll.grid(row=1, column=1, sticky="ns")
        self.nav_canvas.configure(yscrollcommand=nav_scroll.set)
        self.nav_scrollbar = nav_scroll
        def nav_scroll_state(first, last):
            nav_scroll.set(first, last)
            if float(last) - float(first) >= 0.999:
                nav_scroll.grid_remove()
            else:
                nav_scroll.grid()
        self.nav_canvas.configure(yscrollcommand=nav_scroll_state)
        nav = tk.Frame(self.nav_canvas, bg=NAVY)
        nav_window = self.nav_canvas.create_window(0, 0, anchor="nw", window=nav)
        self.nav_canvas.bind("<Configure>", lambda e: self.nav_canvas.itemconfigure(
            nav_window, width=e.width))
        nav.bind("<Configure>", lambda e: self.nav_canvas.configure(
            scrollregion=self.nav_canvas.bbox("all")))
        self.nav_buttons = {}
        self.nav_icons = {}
        for page in PAGES:
            button = tk.Button(nav, text=page, anchor="w", relief="flat", bd=0,
                               bg=NAVY, fg="#c9d5e6", activebackground="#263d5a",
                               activeforeground="white", font=(family, 10),
                               cursor="hand2", padx=43, pady=11, highlightthickness=1,
                               highlightbackground=NAVY, highlightcolor="#84b4ff",
                               command=lambda name=page: self.show_page(name))
            button.pack(fill="x", padx=9, pady=1)
            self.nav_buttons[page] = button
            icon = tk.Canvas(button, width=20, height=20, bg=NAVY, highlightthickness=0)
            icon.place(x=12, rely=0.5, anchor="w")
            icon.bind("<Button-1>", lambda event, control=button: control.invoke())
            self.nav_icons[page] = icon
        tk.Label(sidebar, text="Read-only monitoring\nOther sections: UI previews", justify="left",
                 font=(family, 8), bg=NAVY, fg="#a9bad2").grid(
                     row=2, column=0, sticky="w", padx=18, pady=18)

        topbar = tk.Frame(root, bg="white", height=54)
        topbar.grid(row=0, column=1, sticky="ew")
        topbar.grid_propagate(False)
        tk.Label(topbar, text="CloudStick  /  Desktop workspace", bg="white", fg=MUTED,
                 font=(family, 10)).pack(side="left", padx=24, pady=17)
        tk.Label(topbar, text="Development preview", bg="#eef3fc", fg="#4c6591",
                 font=(family, 9), padx=12, pady=5).pack(side="right", padx=24, pady=12)
        viewport = ttk.Frame(root)
        viewport.grid(row=1, column=1, sticky="nsew")
        viewport.columnconfigure(0, weight=1)
        viewport.rowconfigure(0, weight=1)
        self.content_canvas = tk.Canvas(viewport, bg=BG, highlightthickness=0)
        self.content_canvas.grid(row=0, column=0, sticky="nsew")
        self.content_scrollbar = ttk.Scrollbar(viewport, orient="vertical",
                                              command=self.content_canvas.yview,
                                              style="Modern.Vertical.TScrollbar")
        self.content_scrollbar.grid(row=0, column=1, sticky="ns")
        self.content_canvas.configure(yscrollcommand=self.content_scrollbar.set)
        self.content = ttk.Frame(self.content_canvas, padding=24)
        window = self.content_canvas.create_window(0, 0, anchor="nw", window=self.content)
        self.content.bind("<Configure>", lambda e: self.content_canvas.configure(
            scrollregion=self.content_canvas.bbox("all")))

        def resize(event):
            self.content_canvas.itemconfigure(window, width=event.width)
            self.reflow(event.width)
        self.content_canvas.bind("<Configure>", resize)
        root.bind("<MouseWheel>", self.scroll_wheel, add="+")
        root.bind("<Button-4>", self.scroll_wheel, add="+")
        root.bind("<Button-5>", self.scroll_wheel, add="+")

        self.page_title = tk.StringVar(value="Overview")
        ttk.Label(self.content, textvariable=self.page_title,
                  font=(family, 26, "bold")).pack(anchor="w", pady=(0, 5))
        self.subtitle = ttk.Label(self.content,
            text="Read a device snapshot when you need it. Refresh is always explicit.",
            foreground=MUTED, wraplength=750)
        self.subtitle.pack(anchor="w", pady=(0, 22))
        self.overview = ttk.Frame(self.content)
        self.overview.pack(fill="x")
        self.connection_card = RoundedCard(self.overview)
        self.connection_card.pack(fill="x", pady=(0, 24))
        self.controls = ttk.Frame(self.connection_card.body, style="Surface.TFrame")
        self.controls.pack(fill="x")
        self.device = tk.StringVar()
        self.mode = tk.StringVar(value="automatic")
        self.status = tk.StringVar(value="Select an enrolled device and refresh.")
        self.control_groups = [ttk.Frame(self.controls, style="Surface.TFrame") for _ in range(3)]
        ttk.Label(self.control_groups[0], text="Enrolled device", foreground=MUTED,
                  style="Surface.TLabel", font=(family, 9, "bold")).pack(anchor="w", pady=(0, 7))
        self.devices = ttk.Combobox(self.control_groups[0], textvariable=self.device,
                                    state="readonly", width=18)
        self.devices.pack(fill="x")
        ttk.Label(self.control_groups[1], text="Connection route", foreground=MUTED,
                  style="Surface.TLabel", font=(family, 9, "bold")).pack(anchor="w", pady=(0, 7))
        self.route = ttk.Combobox(self.control_groups[1], textvariable=self.mode,
                                  state="readonly", values=("automatic", "local", "tailscale"),
                                  width=13)
        self.route.pack(fill="x")
        self.refresh_button = ttk.Button(self.control_groups[2], text="Refresh status",
                                          style="Accent.TButton", command=self.refresh)
        self.refresh_button.pack(side="left", padx=(0, 8))
        self.reload_button = ttk.Button(self.control_groups[2], text="Reload devices",
                                        command=self.reload)
        self.reload_button.pack(side="left")
        self.device.trace_add("write", self.selection_changed)
        self.mode.trace_add("write", self.selection_changed)
        self.snapshot_label = ttk.Label(self.connection_card.body, text="Snapshot status · manual refresh",
                                        foreground=MUTED, style="Surface.TLabel", font=(family, 8))
        self.snapshot_label.pack(anchor="w", pady=(15, 5))
        self.status_label = ttk.Label(self.connection_card.body, textvariable=self.status,
                                      style="Surface.TLabel", wraplength=750)
        self.status_label.pack(anchor="w")

        ttk.Label(self.overview, text="System overview", font=(family, 14, "bold")).pack(
            anchor="w", pady=(0, 12))
        self.cards_frame = ttk.Frame(self.overview)
        self.cards_frame.pack(fill="x")
        self.values = []
        self.metric_cards = []
        self.metric_bars = []
        self.metric_notes = []
        self.display_values = []
        labels = ("CPU usage", "Memory used", "System storage", "Temperature")
        for index, label in enumerate(labels):
            card = RoundedCard(self.cards_frame)
            self.metric_cards.append(card)
            tk.Label(card.body, text=label, bg="white", fg=MUTED,
                     font=(family, 10)).pack(anchor="w")
            value = tk.StringVar(value="Unavailable")
            self.values.append(value)
            display = tk.StringVar(value="—")
            self.display_values.append(display)
            def display_reading(*_args, source=value, target=display):
                target.set("—" if source.get() == "Unavailable" else source.get())
            value.trace_add("write", display_reading)
            tk.Label(card.body, textvariable=display, bg="white", fg=INK,
                     font=(family, 24, "bold")).pack(anchor="w", pady=(10, 12))
            if index < 3:
                bar = ttk.Progressbar(card.body, maximum=100, value=0,
                                      style="Metric.Horizontal.TProgressbar")
                bar.pack(fill="x", pady=(0, 10))
                self.metric_bars.append(bar)
            note = tk.StringVar(value="No reading available")
            self.metric_notes.append(note)
            tk.Label(card.body, textvariable=note, bg="white", fg=MUTED,
                     font=(family, 8)).pack(anchor="w")

        ttk.Label(self.overview, text="Service health", font=(family, 14, "bold")).pack(
            anchor="w", pady=(26, 4))
        ttk.Label(self.overview, text="Exact reported states from the last successful read.",
                  foreground=MUTED, wraplength=440).pack(anchor="w", pady=(0, 12))
        table = ttk.Frame(self.overview)
        table.pack(fill="x")
        table.columnconfigure(0, weight=1)
        self.services = ttk.Treeview(table, columns=("service", "state"),
                                     show="headings", height=8)
        self.services.heading("service", text="Service", anchor="w")
        self.services.heading("state", text="Reported state", anchor="w")
        self.services.column("service", width=250, minwidth=180, stretch=True)
        self.services.column("state", width=145, minwidth=130, stretch=False)
        self.services.grid(row=0, column=0, sticky="nsew")
        service_scroll = ttk.Scrollbar(table, orient="vertical", command=self.services.yview,
                                       style="Modern.Vertical.TScrollbar")
        service_scroll.grid(row=0, column=1, sticky="ns")
        self.services.configure(yscrollcommand=service_scroll.set)
        self.service_colors = {"active": "#166534", "inactive": "#526277",
                               "failed": "#b42318", "not-installed": "#854d0e",
                               "masked": "#7e22ce", "unknown": "#617087",
                               "transition": "#1d4ed8"}
        for state, color in self.service_colors.items():
            self.services.tag_configure(state, foreground=color)
        self.legend = ttk.Frame(self.overview)
        self.legend.pack(fill="x", pady=(12, 0))
        self.legend_labels = []
        for state, color in self.service_colors.items():
            text = {"not-installed": "Missing / not-installed", "transition": "Transition / maintenance"}.get(
                state, state.capitalize())
            label = ttk.Label(self.legend, text="● " + text, foreground=color,
                              font=(family, 9))
            self.legend_labels.append(label)
        self.detail = tk.StringVar(value="Boot target and uptime unavailable.")
        self.detail_label = ttk.Label(self.overview, textvariable=self.detail,
                                      foreground=MUTED, wraplength=750)
        self.detail_label.pack(anchor="w", pady=(20, 8))
        self.footer = ttk.Label(self.overview,
            text="Read-only snapshots · No automatic connections or installation",
            foreground=MUTED, wraplength=750)
        self.footer.pack(anchor="w", pady=(0, 8))
        self.placeholder = tk.Frame(self.content, bg="white", padx=24, pady=30,
                                    highlightthickness=1, highlightbackground="#dce3ed")
        tk.Label(self.placeholder, text="Not implemented yet", bg="white", fg=INK,
                 font=(family, 18, "bold")).pack(anchor="w")
        self.placeholder_detail = tk.Label(self.placeholder, bg="white", fg=MUTED,
                                           justify="left", wraplength=400,
                                           font=(family, 10))
        self.placeholder_detail.pack(anchor="w", pady=(12, 0))
        self.current_page = "Overview"
        self._compact = None
        self.show_page("Overview")

    def show_page(self, page):
        self.current_page = page
        self.page_title.set(page)
        for name, button in self.nav_buttons.items():
            background = "#25446d" if name == page else NAVY
            button.configure(bg=background,
                             fg="white" if name == page else "#c9d5e6",
                             relief="flat")
            self.nav_icons[name].configure(bg=background)
            draw_nav_icon(self.nav_icons[name], name, "white" if name == page else "#a9bad2")
        self.overview.pack_forget()
        self.placeholder.pack_forget()
        if page == "Overview":
            self.subtitle.configure(
                text="Read a device snapshot when you need it. Refresh is always explicit.")
            self.overview.pack(fill="x")
        else:
            self.subtitle.configure(text="Interface preview · This section is not implemented.")
            self.placeholder_detail.configure(
                text=page + " is unavailable. This section is a presentation-only placeholder.")
            self.placeholder.pack(fill="x", pady=(8, 0))
        self.content_canvas.yview_moveto(0)

    def reflow(self, width):
        available = max(300, width - 48)
        for label in (self.subtitle, self.status_label, self.detail_label, self.footer):
            label.configure(wraplength=available)
        self.placeholder_detail.configure(wraplength=max(220, available - 50))
        # The frame padding on white surfaces is also included in the wrap budget.
        self.status_label.configure(wraplength=max(220, available - 36))
        self.sidebar.configure(width=208 if self.root.winfo_width() >= 1000 else 176)
        compact = width < 1000
        if compact == self._compact:
            return
        self._compact = compact
        for i in range(4):
            self.cards_frame.columnconfigure(i, weight=1 if i < (2 if compact else 4) else 0,
                                             uniform="metrics" if i < (2 if compact else 4) else "")
        for i, card in enumerate(self.metric_cards):
            columns = 2 if compact else 4
            card.grid(row=i // columns, column=i % columns, sticky="nsew",
                      padx=(0 if i % columns == 0 else 6, 6 if i % columns < columns - 1 else 0),
                      pady=(0, 12))
        for group in self.control_groups:
            group.grid_forget()
        for i in range(3):
            self.controls.columnconfigure(i, weight=1 if i < 2 else 0)
        self.control_groups[0].grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.control_groups[1].grid(row=0, column=1, sticky="ew")
        self.control_groups[2].grid(row=1 if compact else 0, column=0 if compact else 2,
                                    columnspan=2 if compact else 1, sticky="sw",
                                    padx=(0 if compact else 12, 0), pady=(12 if compact else 0, 0))
        for i, label in enumerate(self.legend_labels):
            columns = 2 if compact else 3
            label.grid(row=i // columns, column=i % columns, sticky="w", padx=(0, 16), pady=4)

    def scroll_wheel(self, event):
        widget = event.widget
        if widget == self.services or isinstance(widget, ttk.Combobox):
            return
        canvas = self.content_canvas
        while widget is not None:
            if widget == self.nav_canvas:
                canvas = self.nav_canvas
                break
            widget = getattr(widget, "master", None)
        delta = getattr(event, "delta", 0)
        units = (-1 if delta > 0 else 1) if delta else (-1 if event.num == 4 else 1)
        canvas.yview_scroll(units * 3, "units")
        return "break"

    def update_metric_bars(self, report=None):
        keys = ("cpu_percent", "memory_used_percent", "storage_used_percent")
        for index, (bar, key) in enumerate(zip(self.metric_bars, keys)):
            value = report.get(key) if report else None
            bar.configure(value=0 if value is None else value)
            self.metric_notes[index].set("Unavailable · no reading" if value is None else "Last-read utilization")
        self.metric_notes[3].set("Last-read sensor value" if report and report.get(
            "temperature_c") is not None else "Unavailable · no reading")

    def service_tag(self, state):
        normalized = state.lower()
        return normalized if normalized in self.service_colors else "transition"

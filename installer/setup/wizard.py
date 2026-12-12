#!/usr/bin/env python3

from dataclasses import dataclass, asdict
import json
import os
import stat

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from provision import shared_folder_value
from engine import inspect_host
import shlex
from boot_readiness import inspect_boot_readiness
from admin_helper import execute_read_only_plan
from dependencies import inspect_dependencies
from filen_service import validate_destination
from tailscale_setup import inspect_tailscale
from workflow import simulate_workflow, synthetic_host


@dataclass
class Configuration:
    device: str = "CloudStick-02"
    capacity: str = "16"
    folder: str = "QA"
    remote: bool = False
    filen: bool = False
    destination: str = "/CloudStick-02-Backup"
    operating_mode: str = "preserve"


PAGES = (
    "Welcome",
    "Compatibility",
    "Device identity",
    "USB storage",
    "Website setup",
    "Tailscale",
    "Filen backup",
    "Background services",
    "Review",
    "Finish",
)


def validate(config):
    if config.operating_mode not in ("preserve", "desktop", "headless"):
        raise ValueError("Invalid operating mode")
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,62}",
        config.device
    ) or config.device.endswith("-"):
        raise ValueError("Invalid device name.")

    if config.capacity != "16":
        raise ValueError("Preview supports 16 GiB only.")

    try:
        shared_folder_value(config.folder)
    except RuntimeError as error:
        raise ValueError(str(error)) from error

    if config.filen:
        validate_destination(config.destination)


def configuration_document(config):
    validate(config)
    return {
        "version": 2,
        "configuration": asdict(config),
    }


def parse_configuration(document):
    if not isinstance(document, dict):
        raise ValueError("Invalid configuration document")

    if set(document) != {
        "version", "configuration"
    }:
        raise ValueError("Unexpected document fields")

    if (
        type(document["version"]) is not int
        or document["version"] not in (1, 2)
    ):
        raise ValueError("Unsupported configuration version")

    values = document["configuration"]

    if not isinstance(values, dict):
        raise ValueError("Invalid configuration")

    expected = {
        "device", "capacity", "folder",
        "remote", "filen", "destination",
    }

    if document["version"] == 2:
        expected.add("operating_mode")
    if set(values) != expected:
        raise ValueError("Unexpected configuration fields")
    values = dict(values)
    if document["version"] == 1:
        values["operating_mode"] = "preserve"

    for name in (
        "device", "capacity", "folder", "destination", "operating_mode"
    ):
        if type(values[name]) is not str:
            raise ValueError("Invalid configuration value")

    for name in ("remote", "filen"):
        if type(values[name]) is not bool:
            raise ValueError("Invalid cloud selection")

    config = Configuration(**values)

    validate(config)

    return config


def load_graphical_dependencies():
    global tk, ttk, messagebox, filedialog

    try:
        import tkinter as tk
        from tkinter import ttk, messagebox
        from tkinter import filedialog

    except ImportError as error:
        raise RuntimeError(
            "Graphical setup requires python3-tk. "
            "Headless self-tests remain available."
        ) from error


class Wizard:

    def __init__(self, root):
        load_graphical_dependencies()
        self.root = root
        self.index = 0
        self.simulation_result = None

        root.title("CloudStick Direct Setup")
        root.geometry("940x650")
        root.minsize(800, 580)
        root.configure(bg="#f4f6fa")

        self.device = tk.StringVar(
            value="CloudStick-02"
        )
        self.capacity = tk.StringVar(value="16")
        self.folder = tk.StringVar(value="QA")
        self.operating_mode = tk.StringVar(value="preserve")
        self.remote = tk.BooleanVar(value=False)
        self.filen = tk.BooleanVar(value=False)
        self.destination = tk.StringVar(
            value="/CloudStick-02-Backup"
        )

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TButton", padding=10,
            font=("Sans", 11)
        )
        style.configure(
            "TEntry", padding=7
        )
        style.configure(
            "TCheckbutton",
            background="white",
            font=("Sans", 11)
        )

        header = tk.Frame(root, bg="#172b4d")
        header.pack(fill="x")

        tk.Label(
            header,
            text="CloudStick Direct",
            bg="#172b4d",
            fg="white",
            font=("Sans", 23, "bold")
        ).pack(anchor="w", padx=24, pady=(16, 2))

        tk.Label(
            header,
            text="Setup Wizard  |  Development Preview",
            bg="#172b4d",
            fg="#b9d1ef",
            font=("Sans", 11)
        ).pack(anchor="w", padx=24, pady=(0, 16))

        body = tk.Frame(root, bg="white")
        body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(
            body, bg="#eaf0f8", width=215
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.content = tk.Frame(body, bg="white")
        self.content.pack(
            side="left", fill="both",
            expand=True, padx=28, pady=24
        )

        footer = tk.Frame(root, bg="#f4f6fa")
        footer.pack(fill="x", padx=20, pady=12)

        ttk.Button(
            footer, text="Cancel",
            command=self.cancel
        ).pack(side="left")

        ttk.Button(
            footer,
            text="Save configuration",
            command=self.save_configuration,
        ).pack(side="left", padx=5)

        ttk.Button(
            footer,
            text="Load configuration",
            command=self.load_configuration,
        ).pack(side="left", padx=5)

        self.next_button = ttk.Button(
            footer, text="Next",
            command=self.next
        )
        self.next_button.pack(side="right", padx=5)

        self.back_button = ttk.Button(
            footer, text="Back",
            command=self.back
        )
        self.back_button.pack(side="right", padx=5)

        self.progress = ttk.Progressbar(
            root, maximum=len(PAGES)
        )
        self.progress.pack(fill="x")

        root.protocol("WM_DELETE_WINDOW", self.cancel)
        self.render()

    def save_configuration(self):
        try:
            document = configuration_document(
                self.config()
            )

            selected = filedialog.asksaveasfilename(
                parent=self.root,
                title="Save CloudStick configuration",
                initialfile="cloudstick-setup.json",
                defaultextension=".json",
                filetypes=[
                    ("JSON configuration", "*.json")
                ],
            )

            if not selected:
                return

            fd = os.open(
                selected,
                os.O_WRONLY
                | os.O_CREAT
                | os.O_EXCL
                | os.O_NOFOLLOW,
                0o600,
            )

            with os.fdopen(fd, "w") as handle:
                json.dump(document, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

            messagebox.showinfo(
                "Configuration saved",
                "Setup preferences saved. "
                "No credentials were stored."
            )

        except Exception as error:
            messagebox.showerror(
                "Configuration not saved",
                str(error),
            )

    def load_configuration(self):
        try:
            selected = filedialog.askopenfilename(
                parent=self.root,
                title="Load CloudStick configuration",
                filetypes=[
                    ("JSON configuration", "*.json")
                ],
            )

            if not selected:
                return

            fd = os.open(
                selected,
                os.O_RDONLY
                | os.O_NOFOLLOW
                | os.O_NONBLOCK,
            )

            with os.fdopen(fd, "r") as handle:
                info = os.fstat(handle.fileno())

                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size > 16384
                ):
                    raise ValueError(
                        "Invalid configuration file"
                    )

                data = handle.read(16385)

            if len(data) > 16384:
                raise ValueError(
                    "Configuration too large"
                )

            config = parse_configuration(
                json.loads(data)
            )

            self.device.set(config.device)
            self.capacity.set(config.capacity)
            self.folder.set(config.folder)
            self.remote.set(config.remote)
            self.filen.set(config.filen)
            self.destination.set(config.destination)
            self.operating_mode.set(config.operating_mode)

            self.simulation_result = None
            self.render()

            messagebox.showinfo(
                "Configuration loaded",
                "Preferences restored. "
                "Installation and cloud activation "
                "still require separate authorization."
            )

        except Exception as error:
            messagebox.showerror(
                "Configuration not loaded",
                str(error),
            )


    def config(self):
        return Configuration(
            device=self.device.get(),
            capacity=self.capacity.get(),
            folder=self.folder.get(),
            remote=self.remote.get(),
            filen=self.filen.get(),
            destination=self.destination.get(),
            operating_mode=self.operating_mode.get()
        )

    def heading(self, title):
        tk.Label(
            self.content,
            text=title,
            bg="white",
            fg="#172b4d",
            font=("Sans", 20, "bold")
        ).pack(anchor="w", pady=(0, 15))

    def paragraph(self, text):
        tk.Label(
            self.content,
            text=text,
            bg="white",
            fg="#40516b",
            justify="left",
            wraplength=480,
            font=("Sans", 12)
        ).pack(anchor="w", pady=7)

    def entry(self, label, variable):
        self.paragraph(label)
        ttk.Entry(
            self.content,
            textvariable=variable,
            font=("Sans", 12)
        ).pack(fill="x", pady=(0, 10))

    def render(self):
        for widget in self.content.winfo_children():
            widget.destroy()

        for widget in self.sidebar.winfo_children():
            widget.destroy()

        for i, page in enumerate(PAGES):
            selected = i == self.index

            tk.Label(
                self.sidebar,
                text=f"{i + 1:02d}  {page}",
                anchor="w",
                padx=13,
                pady=10,
                bg="#2458d6" if selected else "#eaf0f8",
                fg="white" if selected else "#40516b",
                font=("Sans", 11)
            ).pack(fill="x", padx=8, pady=1)

        self.progress["value"] = self.index + 1

        self.back_button.configure(
            state="normal" if self.index else "disabled"
        )

        self.next_button.configure(
            text="Close" if self.index == 9 else "Next"
        )

        self.heading(PAGES[self.index])

        if self.index == 0:
            self.paragraph(
                "Welcome to the CloudStick Direct "
                "installation wizard."
            )
            self.paragraph(
                "Configure USB storage, protected website "
                "access and automatic cloud backup."
            )
            self.paragraph(
                "PREVIEW MODE: No software installation, "
                "network connection or system modification "
                "will be performed."
            )

        elif self.index == 1:
            self.paragraph(
                "Actual system compatibility checks"
            )

            try:
                result = inspect_host()

                for name, passed in result["checks"].items():
                    tk.Label(
                        self.content,
                        text=("PASS: " if passed else "NOT READY: ") + name,
                        bg="white",
                        fg="#087c52" if passed else "#a45b08",
                        font=("Sans", 10),
                        anchor="w"
                    ).pack(fill="x", pady=2)

                self.paragraph(
                    f"Available: {result['available_gib']} GiB | "
                    f"Required: {result['required_gib']} GiB"
                )

                missing = result["missing_commands"]
                if missing:
                    self.paragraph(
                        "Missing commands: " + ", ".join(missing)
                    )

                if result["eligible_for_prepare"]:
                    self.paragraph(
                        "Preflight passed. Installation remains "
                        "disabled in this preview."
                    )
                else:
                    self.paragraph(
                        "Device not eligible. You may continue "
                        "exploring the preview safely."
                    )

            except Exception:
                self.paragraph(
                    "Compatibility check unavailable. "
                    "Installation remains disabled."
                )

            try:
                boot = inspect_boot_readiness()

                messages = {
                    "READY":
                        "USB controller detected",
                    "CONFIGURATION_REQUIRED":
                        "USB boot configuration required",
                    "CONTROLLER_NOT_READY":
                        "USB controller unavailable; "
                        "configuration or reboot review required",
                    "REVIEW_REQUIRED":
                        "Boot configuration requires review",
                    "CONFIGURATION_UNAVAILABLE":
                        "Raspberry Pi boot configuration unavailable",
                }

                self.paragraph(
                    messages.get(
                        boot["state"],
                        "USB readiness unknown"
                    )
                )

            except Exception:
                self.paragraph(
                    "USB boot readiness unavailable"
                )

        elif self.index == 2:
            self.entry("Device name", self.device)
            self.paragraph(
                "Give each CloudStick its own unique name."
            )
            self.paragraph("Operating environment (next boot)")
            ttk.Combobox(
                self.content, textvariable=self.operating_mode,
                values=("preserve", "desktop", "headless"), state="readonly",
            ).pack(fill="x", pady=10)
            self.paragraph(
                "Preserve is the default. Desktop requires an existing graphical "
                "environment. Headless does not uninstall desktop software. "
                "Any boot change requires separate local approval after setup."
            )

        elif self.index == 3:
            self.paragraph("Virtual USB capacity")
            ttk.Combobox(
                self.content,
                textvariable=self.capacity,
                values=("16",),
                state="readonly"
            ).pack(fill="x", pady=10)

            self.paragraph(
                "The initial target is 16 GiB. "
                "Additional sizes require qualification."
            )
            self.paragraph(
                "Backing image: /piusb.img"
            )

        elif self.index == 4:
            self.entry(
                "Website shared folder", self.folder
            )
            self.paragraph(
                "The website will display files from "
                "this folder on the USB drive."
            )
            self.paragraph(
                "Website credentials will be configured "
                "privately in the real installer."
            )

        elif self.index == 5:
            ttk.Checkbutton(
                self.content,
                text="Connect Tailscale account (private access)",
                variable=self.remote
            ).pack(anchor="w", pady=10)

            self.paragraph(
                "Current computer connection status"
            )

            try:
                report = inspect_tailscale()

                checks = (
                    (
                        "Tailscale installed",
                        report.get("installed")
                    ),
                    (
                        "Account connected",
                        report.get("connected")
                    ),
                    (
                        "Valid DNS hostname",
                        report.get("valid_dns_name")
                    ),
                )

                for label, passed in checks:
                    tk.Label(
                        self.content,
                        text=(
                            "PASS: " if passed
                            else "NOT READY: "
                        ) + label,
                        bg="white",
                        fg=(
                            "#087c52" if passed
                            else "#a45b08"
                        ),
                        font=("Sans", 11)
                    ).pack(anchor="w", pady=3)

                routes = (
                    report.get("existing_serve_config"),
                    report.get("existing_funnel_config"),
                )

                if any(value is True for value in routes):
                    self.paragraph(
                        "Existing tunnel detected. "
                        "Existing network settings will "
                        "not be modified."
                    )
                elif any(value is None for value in routes):
                    self.paragraph(
                        "Tunnel status could not be verified."
                    )
                else:
                    self.paragraph(
                        "No existing tunnel configuration "
                        "detected."
                    )

            except Exception:
                self.paragraph(
                    "Tailscale status unavailable."
                )

            self.paragraph(
                "Public website access requires separate "
                "authorization and security verification."
            )

            self.paragraph(
                "Preview mode: no network changes."
            )

        elif self.index == 6:
            ttk.Checkbutton(
                self.content,
                text="Enable automatic Filen backup",
                variable=self.filen
            ).pack(anchor="w", pady=10)

            self.paragraph(
                "Backup source: /mnt/cloudstick_ro"
            )
            self.entry(
                "Filen cloud destination",
                self.destination
            )
            self.paragraph(
                "Mode: One-way Local Backup"
            )
            self.paragraph(
                "Account status: Not connected (preview)."
            )

        elif self.index == 7:
            self.paragraph(
                "Required software and background services"
            )

            try:
                plan = inspect_dependencies()

                installed = (
                    len(plan["required_packages"])
                    - len(plan["missing_packages"])
                )

                self.paragraph(
                    f"Software packages installed: "
                    f"{installed}/{len(plan['required_packages'])}"
                )

                for package in plan["missing_packages"]:
                    tk.Label(
                        self.content,
                        text="Installation required: " + package,
                        bg="white",
                        fg="#a45b08",
                        font=("Sans", 11)
                    ).pack(anchor="w", pady=3)

                if not plan["missing_packages"]:
                    self.paragraph(
                        "All detected dependencies are installed."
                    )

            except Exception:
                self.paragraph(
                    "Dependency status unavailable."
                )

            self.paragraph(
                "Planned background services:"
            )

            for service in (
                "USB gadget and refresh",
                "CloudStick website",
                "Guardian and clock recovery",
                "Storage and maintenance"
            ):
                tk.Label(
                    self.content,
                    text=service,
                    bg="white",
                    fg="#40516b",
                    font=("Sans", 11)
                ).pack(anchor="w", pady=3)

            self.paragraph(
                "Preview mode: automatic package "
                "installation remains disabled."
            )

        elif self.index == 8:
            c = self.config()

            for line in (
                f"Device: {c.device}",
                f"Operating environment: {c.operating_mode}",
                f"USB capacity: {c.capacity} GiB",
                f"Website folder: {c.folder}",
                f"Tailscale: {'Enabled' if c.remote else 'Off'}",
                f"Filen: {'Enabled' if c.filen else 'Off'}",
                f"Destination: {c.destination if c.filen else 'None'}",
                "Automatic startup: Planned",
                "Installation: Preview only"
            ):
                self.paragraph(line)

            ttk.Button(
                self.content,
                text="Verify actual installation plan",
                command=self.verify_installation_plan
            ).pack(anchor="w", pady=10)

            ttk.Button(
                self.content,
                text="Start actual installation",
                command=self.start_actual_installation
            ).pack(anchor="w", pady=10)

            ttk.Button(
                self.content,
                text="Optional cloud setup",
                command=self.show_cloud_setup,
            ).pack(anchor="w", pady=10)
            ttk.Button(
                self.content, text="Review boot mode command",
                command=self.show_boot_mode_command,
            ).pack(anchor="w", pady=5)

        elif self.index == 9:
            self.paragraph(
                "Installation simulation"
            )

            self.paragraph(
                "This demonstration does not install "
                "software or modify your computer."
            )

            ttk.Button(
                self.content,
                text="Run installation preview",
                command=self.run_simulation
            ).pack(anchor="w", pady=10)

            self.install_progress = ttk.Progressbar(
                self.content,
                maximum=100
            )
            self.install_progress.pack(
                fill="x", pady=8
            )

            self.install_log = tk.Text(
                self.content,
                height=12,
                font=("Monospace", 9),
                wrap="word",
                bg="#f4f6fa",
                fg="#172b4d",
                relief="flat"
            )
            self.install_log.pack(
                fill="both", expand=True
            )
            self.install_log.configure(
                state="disabled"
            )

            self.simulation_status = tk.Label(
                self.content,
                text="Ready for simulation",
                bg="white",
                fg="#40516b",
                font=("Sans", 11)
            )
            self.simulation_status.pack(
                anchor="w", pady=5
            )

    def boot_mode_command(self):
        from privileged_helper import HELPER
        config = self.config()
        validate(config)
        if config.operating_mode == "preserve":
            return None
        return shlex.join([
            "sudo", "/usr/bin/python3", "-I", "-B", str(HELPER),
            "boot-" + config.operating_mode,
        ])

    def show_boot_mode_command(self):
        try:
            command = self.boot_mode_command()
            if command is None:
                messagebox.showinfo("Boot mode", "Existing environment preserved.")
                return
            window = tk.Toplevel(self.root)
            window.title("Separate boot mode approval")
            ttk.Label(window, text=(
                "After successful local commissioning, use the physical Pi "
                "console with the USB disconnected. No automatic reboot. "
                "Desktop requires an already installed graphical environment."
            ), wraplength=520).pack(padx=20,pady=15)
            output = tk.Text(window,height=4,width=70,wrap="word")
            output.pack(padx=20,pady=10)
            output.insert("1.0",command)
            output.configure(state="disabled")
            ttk.Button(window,text="Close",command=window.destroy).pack(pady=10)
        except Exception as error:
            messagebox.showerror("Boot mode blocked",str(error))

    def cloud_setup_commands(self, *, public_website=False):
        from privileged_helper import HELPER
        from filen_service import validate_destination

        config = self.config()
        validate(config)

        prefix = [
            "sudo",
            "/usr/bin/python3",
            "-I",
            "-B",
            str(HELPER),
        ]

        commands = []

        if type(public_website) is not bool:
            raise ValueError("Invalid public website selection")
        if public_website and not config.remote:
            raise ValueError("Tailscale connection required for public website")
        if public_website:
            commands.append((
                "Enable Tailscale public test access (separate authorization)",
                shlex.join(
                    prefix + ["activate-funnel"]
                ),
            ))

        if config.filen:
            destination = validate_destination(
                config.destination
            )

            commands.extend([
                (
                    "Install native Filen",
                    shlex.join(prefix + [
                        "configure-filen",
                        "--shared-folder",
                        destination,
                    ]),
                ),
                (
                    "Authenticate Filen if deferred",
                    shlex.join(
                        prefix + ["authenticate-filen"]
                    ),
                ),
                (
                    "Enable native Filen test backup",
                    shlex.join(
                        prefix + ["activate-filen"]
                    ),
                ),
            ])

        return commands

    def show_cloud_setup(self):
        try:
            config = self.config()
            public_website = False
            if config.remote:
                public_website = messagebox.askyesno(
                    "Optional public website",
                    "Include a separate public Funnel activation command? "
                    "Private Tailscale access does not require Funnel. "
                    "The public website must contain synthetic test files only. "
                    "This does not activate Funnel."
                )
            commands = self.cloud_setup_commands(public_website=public_website)

            if not commands:
                messagebox.showinfo(
                    "Cloud setup",
                    "No additional cloud commands selected. "
                    "Private Tailscale login is part of the selected local setup."
                )
                return

            window = tk.Toplevel(self.root)
            window.title("Optional cloud setup")
            window.geometry("800x620")

            ttk.Label(
                window,
                text="CloudStick cloud services",
                font=("TkDefaultFont", 16, "bold"),
            ).pack(anchor="w", padx=20, pady=15)

            ttk.Label(
                window,
                text=(
                    "Complete local installation first. "
                    "Run these commands individually from "
                    "the physical Raspberry Pi console. "
                    "Tailscale login must be completed "
                    "during local installation if remote "
                    "access is selected. "
                    "Use synthetic test files only. "
                    "Production deployment is not approved."
                ),
                wraplength=740,
                justify="left",
            ).pack(anchor="w", padx=20, pady=10)

            output = tk.Text(
                window,
                wrap="word",
                font=("Monospace", 10),
            )

            output.pack(
                fill="both",
                expand=True,
                padx=20,
                pady=10,
            )

            for title, command in commands:
                output.insert(
                    "end",
                    title + "\\n" + command + "\\n\\n"
                )

            output.configure(state="disabled")

            ttk.Button(
                window,
                text="Close",
                command=window.destroy,
            ).pack(pady=10)

        except Exception as error:
            messagebox.showerror(
                "Cloud setup blocked",
                str(error),
            )


    def open_installation_terminal(self, command):
        from console_launcher import launch_console

        approved = messagebox.askyesno(
            "Administrator installation",
            "Open the protected installation command? "
            "Administrator approval is required. "
            "The existing physical-console security "
            "checks may reject graphical terminals. "
            "Use only a fresh test Raspberry Pi."
        )

        if not approved:
            return

        try:
            self.installation_process = (
                launch_console(command)
            )
        except Exception as error:
            messagebox.showerror(
                "Installation terminal unavailable",
                str(error),
            )


    def start_actual_installation(self):
        try:
            config = self.config()
            validate(config)

            host = inspect_host()

            required = (
                "Supported Raspberry Pi",
                "Supported operating system",
                "Required Pi account",
                "Maintenance account available",
                "Fresh installation",
                "Sufficient storage",
                "Systemd available",
            )

            failed = [
                name for name in required
                if host["checks"].get(name) is not True
            ]

            if failed:
                messagebox.showerror(
                    "Installation blocked",
                    "Requirements not satisfied:\n\n"
                    + "\n".join(failed)
                )
                return

            from pathlib import Path
            from privileged_helper import (
                HELPER,
                build_command,
                RECOVERY_PATHS,
            )

            import os

            if not HELPER.is_file():
                messagebox.showerror(
                    "Installer package required",
                    "Install the approved Debian package "
                    "before starting actual installation."
                )
                return

            if any(
                os.path.lexists(path)
                for path in RECOVERY_PATHS
            ):
                messagebox.showerror(
                    "Recovery review required",
                    "Previous installation state detected. "
                    "Automatic installation is blocked."
                )
                return

            build_command(
                "prepare-device", config.folder
            )

            boot = inspect_boot_readiness()

            command = [
                "sudo",
                "/usr/bin/python3",
                "-I",
                "-B",
                str(HELPER),
            ]

            if boot["state"] == "CONFIGURATION_REQUIRED":
                command.append("configure-usb-boot")

                explanation = (
                    "USB boot configuration is required.\n"
                    "Run this command from the local console.\n"
                    "Review and approve the changes, then reboot "
                    "manually and reopen this installer."
                )

            elif boot["state"] == "READY":
                command.extend([
                    "install-local",
                    "--shared-folder",
                    config.folder,
                    "--tailscale-mode",
                    "connect" if config.remote else "local",
                ])

                explanation = (
                    "USB boot configuration is ready.\n"
                    "This command installs the local CloudStick "
                    "system, including USB storage and website.\n"
                    "Tailscale login follows the selected setting. "
                    "Filen authentication and public Funnel activation "
                    "require separate approval."
                )

            else:
                messagebox.showerror(
                    "USB installation blocked",
                    "USB boot state: " + boot["state"]
                    + "\nLocal review or reboot required."
                )
                return

            self.installation_command = shlex.join(command)

            window = tk.Toplevel(self.root)
            window.title("Authorized local installation")
            window.geometry("760x460")

            ttk.Label(
                window,
                text="CloudStick Direct installation",
                font=("TkDefaultFont", 16, "bold"),
            ).pack(anchor="w", padx=20, pady=15)

            ttk.Label(
                window,
                text=explanation,
                wraplength=700,
                justify="left",
            ).pack(anchor="w", padx=20, pady=10)

            ttk.Label(
                window,
                text=(
                    "Use the physical Raspberry Pi console "
                    "(Ctrl+Alt+F2 on supported desktop systems). "
                    "Do not use SSH or a remote terminal."
                ),
                wraplength=700,
                justify="left",
            ).pack(anchor="w", padx=20, pady=10)

            output = tk.Text(
                window,
                height=5,
                wrap="word",
                font=("Monospace", 10),
            )

            output.pack(
                fill="x", padx=20, pady=10
            )

            output.insert(
                "1.0", self.installation_command
            )

            output.configure(state="disabled")

            def copy_command():
                window.clipboard_clear()
                window.clipboard_append(
                    self.installation_command
                )

            ttk.Button(
                window,
                text="Open installation terminal",
                command=lambda: self.open_installation_terminal(
                    self.installation_command
                ),
            ).pack(pady=5)

            ttk.Button(
                window,
                text="Copy installation command",
                command=copy_command,
            ).pack(pady=5)

            ttk.Button(
                window,
                text="Close",
                command=window.destroy,
            ).pack(pady=5)

        except Exception as error:
            messagebox.showerror(
                "Installation blocked",
                str(error)
            )


    def verify_installation_plan(self):
        try:
            c = self.config()
            validate(c)

            result = execute_read_only_plan(c.folder)

            self.plan_output = result

            window = tk.Toplevel(self.root)
            window.title("Actual installation plan")
            window.geometry("700x500")

            output = tk.Text(
                window,
                wrap="word",
                font=("Monospace", 10)
            )

            output.pack(
                fill="both",
                expand=True,
                padx=15,
                pady=15
            )

            output.insert("1.0", result)
            output.configure(state="disabled")

            ttk.Button(
                window,
                text="Close",
                command=window.destroy
            ).pack(pady=10)

        except Exception as error:
            messagebox.showerror(
                "Installation plan unavailable",
                str(error)
            )


    def run_simulation(self):
        c = self.config()

        try:
            validate(c)
            result = simulate_workflow(
                synthetic_host(),
                True,
                remote=c.remote,
                filen=c.filen
            )
        except (ValueError, RuntimeError) as error:
            messagebox.showerror(
                "Preview failed", str(error)
            )
            return

        self.simulation_result = result
        self.install_log.configure(state="normal")
        self.install_log.delete("1.0", "end")
        self.install_progress["value"] = 0

        rows = result["results"]

        for i, row in enumerate(rows, 1):
            self.install_log.insert(
                "end",
                row["status"] + ": " +
                row["description"] + "\\n"
            )

            self.install_progress["value"] = (
                i * 100 / len(rows)
            )

        self.install_log.see("end")
        self.install_log.configure(state="disabled")

        self.simulation_status.configure(
            text="Simulation complete - no system changes",
            fg="#087c52"
        )

    def next(self):
        if self.index == 9:
            self.root.destroy()
            return

        if self.index in (2, 3, 4, 6, 8):
            try:
                validate(self.config())
            except ValueError as error:
                messagebox.showerror(
                    "Check configuration", str(error)
                )
                return

        self.index += 1
        self.render()

    def back(self):
        if self.index:
            self.index -= 1
            self.render()

    def cancel(self):
        if messagebox.askyesno(
            "Close setup",
            "Close the CloudStick Setup preview?"
        ):
            self.root.destroy()


def self_test():
    validate(Configuration())

    invalid = (
        Configuration(device="bad/name"),
        Configuration(capacity="100"),
        Configuration(folder="../private"),
        Configuration(filen=True, destination="/"),
        Configuration(filen=True, destination="/../backup"),
        Configuration(filen=True, destination="relative"),
    )

    for config in invalid:
        try:
            validate(config)
        except ValueError:
            continue
        raise RuntimeError(
            "Invalid configuration was accepted."
        )

    validate(Configuration(filen=False, destination=""))
    print("PASS: Configuration validation")
    print("PASS: 6 invalid configurations rejected")
    print("PASS: Disabled Filen configuration")
    print("PASS: Preview model self-test")
    print("GUI rendering has not been tested.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--self-test", action="store_true"
    )
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return

    try:
        load_graphical_dependencies()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None

    try:
        root = tk.Tk()
    except tk.TclError:
        raise SystemExit(
            "No graphical display available. "
            "Launch from the laptop desktop terminal, "
            "or use --self-test."
        )

    Wizard(root)
    root.mainloop()


if __name__ == "__main__":
    main()

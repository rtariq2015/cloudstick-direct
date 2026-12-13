#!/usr/bin/python3 -I
"""OpenSSH-only graphical prompt. No server-controlled text is rendered.

The sole response goes directly to OpenSSH's ASKPASS pipe, never manager output.
No arguments, input, secret files, IPC broker or password cache are used.
"""
import os
import re
import signal
import sys
import tkinter as tk
from tkinter import ttk

MAX_LENGTH = 1024
TIMEOUT_MS = 60000


def owned_ssh_parent():
    """Verify a dedicated app-owned ssh group; standalone use is refused."""
    parent = os.getppid()
    try:
        if (os.environ.get("CLOUDSTICK_ASKPASS_OWNED") == "1"
                and parent > 1 and os.getpgrp() == parent
                and os.readlink(f"/proc/{parent}/exe") == "/usr/bin/ssh"):
            return parent
    except (OSError, ValueError):
        pass
    return None


def abort_owned_ssh():
    """Stop ssh before failed ASKPASS can become an empty-password response."""
    parent = owned_ssh_parent()
    if parent is not None:
        try:
            os.killpg(parent, signal.SIGKILL)
        except ProcessLookupError:
            pass


def valid_response(value):
    return 0 < len(value) <= MAX_LENGTH and not any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value)


def presentation_text(purpose=None, device=None):
    """Only fixed purpose and enrollment-name grammar; never SSH prompt argv."""
    if purpose == "website":
        if isinstance(device, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device):
            return f"Connect to {device}. Use your website password later in the browser."
        return "Connect to your Pi. Use your website password later in the browser."
    if purpose == "sftp-session":
        if isinstance(device, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device):
            return f"File manager SSH sign-in to enrolled device {device}."
        return "File manager SSH sign-in to the enrolled device."
    if purpose == "account" and isinstance(device, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device):
        return f"Enter the device password for {device} to check account setup."
    if purpose == "interactive-terminal":
        if isinstance(device, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device):
            return f"Interactive SSH sign-in to enrolled device {device}."
        return "Interactive SSH sign-in to the enrolled device."
    return "For the device check you just requested."


class PasswordDialog:
    def __init__(self, root, dark=False, purpose=None, device=None):
        self.root = root
        self.accepted = False
        root.title("CloudStick · Raspberry Pi password")
        root.resizable(False, False)
        bg, fg = ("#182536", "#f3f6fa") if dark else ("#ffffff", "#182536")
        root.configure(bg=bg)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Prompt.TFrame", background=bg)
        style.configure("Prompt.TLabel", background=bg, foreground=fg, font=("Sans", 12))
        style.configure("Title.Prompt.TLabel", font=("Sans", 14, "bold"))
        style.configure("TButton", font=("Sans", 12), padding=(10, 7))
        style.configure("Prompt.TEntry", fieldbackground=bg, foreground=fg, insertcolor=fg)
        frame = ttk.Frame(root, padding=20, style="Prompt.TFrame")
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Enter your Pi password", style="Title.Prompt.TLabel").pack(anchor="w")
        ttk.Label(frame, text=presentation_text(purpose, device) + "\nNot saved · one attempt · 60-second limit.",
                  style="Prompt.TLabel", wraplength=390).pack(anchor="w", pady=(6, 12))
        self.entry = ttk.Entry(frame, show="•", width=26, font=("Sans", 14), style="Prompt.TEntry",
                               validate="key", validatecommand=(root.register(lambda value: len(value) <= MAX_LENGTH), "%P"))
        self.entry.pack(fill="x")
        buttons = ttk.Frame(frame, style="Prompt.TFrame")
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.cancel).pack(side="right")
        ttk.Button(buttons, text="Sign in", command=self.submit).pack(side="right", padx=8)
        root.bind("<Return>", self.submit)
        root.bind("<Escape>", self.cancel)
        root.protocol("WM_DELETE_WINDOW", self.cancel)
        root.after(TIMEOUT_MS, self.cancel)
        self.parent = os.getppid()
        self.check_parent()
        self.entry.focus_force()

    def check_parent(self):
        if os.getppid() != self.parent or self.parent == 1:
            self.cancel()
        else:
            self.root.after(200, self.check_parent)

    def submit(self, _event=None):
        if valid_response(self.entry.get()):
            self.accepted = True
            self.root.quit()

    def cancel(self, _event=None):
        self.accepted = False
        self.entry.delete(0, "end")
        self.root.quit()


def main():
    if owned_ssh_parent() is None:
        return 1
    # An unhandled display error must never become a blank successful response.
    try:
        root = tk.Tk()
        dialog = PasswordDialog(root, os.environ.get("CLOUDSTICK_ASKPASS_THEME") == "Dark",
                                os.environ.get("CLOUDSTICK_ASKPASS_PURPOSE"),
                                os.environ.get("CLOUDSTICK_ASKPASS_DEVICE"))
        root.mainloop()
        if not dialog.accepted:
            root.destroy()
            abort_owned_ssh()
            return 1
        # stdout is the private pipe created by OpenSSH, not captured app output.
        sys.stdout.write(dialog.entry.get() + "\n")
        sys.stdout.flush()
        dialog.entry.delete(0, "end")
        root.destroy()
        return 0
    except (tk.TclError, OSError, UnicodeError):
        abort_owned_ssh()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

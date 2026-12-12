"""App-owned appearance only. No registry data or global theme writes."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

CHOICES = ("Light", "Dark", "Follow system")
LIGHT = {'bg': "#f2f5fa", 'surface': "#ffffff", 'raised': "#e8eef7", 'ink': "#172b49", 'muted': "#52647c", 'border': "#d6dfec", 'accent': "#235bce", 'on_accent': "#ffffff", 'hover': "#e2eafa", 'disabled': "#64748b", 'disabled_bg': "#e6ebf2", 'navy': "#10243e", 'nav_text': "#c4d2e7", 'nav_selected': "#254b79", 'focus': "#80b6ff", 'success': "#14643b", 'danger': "#b52231", 'warning': "#80510b", 'purple': "#7438a3", 'transition': "#235bce"}
DARK = {'bg': "#0d1728", 'surface': "#17253a", 'raised': "#22334c", 'ink': "#eef4ff", 'muted': "#b3c2d8", 'border': "#354863", 'accent': "#80d4df", 'on_accent': "#102440", 'hover': "#2b4262", 'disabled': "#9baac0", 'disabled_bg': "#29384e", 'navy': "#091426", 'nav_text': "#c4d2e7", 'nav_selected': "#254b79", 'focus': "#80b6ff", 'success': "#88dfad", 'danger': "#ffacb4", 'warning': "#f2cc84", 'purple': "#d6b0ff", 'transition': "#80d4df"}


def system_theme():
    """Read an existing GNOME preference once, bounded; fail safe to Light."""
    executable = shutil.which("gsettings")
    if executable:
        try:
            result = subprocess.run(
                [executable, "get", "org.gnome.desktop.interface", "color-scheme"],
                capture_output=True, text=True, timeout=0.5, check=False,
            )
            if result.returncode == 0 and result.stdout.strip(" \n'\"") == "prefer-dark":
                return "Dark"
        except (OSError, subprocess.SubprocessError):
            pass
    return "Light"


class Appearance:
    def __init__(self, path, resolver=system_theme):
        self.path = Path(path)
        self.resolver = resolver
        self.choice = "Follow system"
        try:
            # A preference is tiny; never parse unbounded or linked input.
            if not self.path.is_symlink() and self.path.stat().st_size <= 256:
                with self.path.open(encoding="utf-8") as stream:
                    data = json.loads(stream.read(257))
                if isinstance(data, dict) and data.get("appearance") in CHOICES:
                    self.choice = data["appearance"]
        except (OSError, ValueError, UnicodeError):
            pass
        self.error = ""

    def resolve(self):
        if self.choice != "Follow system":
            return self.choice
        try:
            return "Dark" if self.resolver() == "Dark" else "Light"
        except Exception:  # noqa: BLE001 - presentation resolver must fail safe
            return "Light"

    def save(self, choice):
        if choice not in CHOICES:
            raise ValueError("Unknown appearance")
        self.choice = choice
        self.error = ""
        temporary = None
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(prefix=".appearance-", dir=self.path.parent)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump({"appearance": choice}, stream)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except OSError:
            self.error = "Appearance changed for this session; preference could not be saved."
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
        return not self.error


def service_presentation(state):
    """Human label + semantic role. Raw state remains a separate table column."""
    return {
        "active": ("Running", "active"), "running": ("Running", "active"),
        "inactive": ("Stopped", "inactive"), "stopped": ("Stopped", "inactive"),
        "failed": ("Failed", "failed"), "activating": ("Starting", "transition"),
        "reloading": ("Reloading", "transition"),
        "deactivating": ("Stopping", "transition"), "stopping": ("Stopping", "transition"),
        "not-installed": ("Not installed", "not-installed"), "masked": ("Masked", "masked"),
        "unavailable": ("Unavailable", "unknown"), "maintenance": ("Maintenance", "transition"),
    }.get(state.lower(), ("Unknown", "unknown"))

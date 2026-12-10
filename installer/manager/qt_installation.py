"""Qt installation presentation: authenticated plans and explicit console handoff.

No privileged process, remote command or automatic device check is launched here.
The existing protected fresh-Pi console installer remains the execution authority.
"""
import json
from pathlib import Path
import queue
import re
import shlex
import subprocess
import threading

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot


ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "setup" / "unified_install.py"
DEFAULTS = dict(device_label="CloudStick-02", capacity_gib=16,
                shared_folder="qualification", enable_tailscale=False,
                enable_filen=False, filen_destination="/CloudStick-Backup",
                operating_mode="preserve")
FILES = ("package", "manifest", "signature", "public_key")
RELEASE_INPUTS = (*FILES, "expected_version", "expected_commit")


def invoke_backend(action, request):
    """Fixed isolated standard-library product entry; no shell or root authority."""
    if action == "plan":
        argv = ["/usr/bin/python3", "-I", "-B", str(ENTRY), "plan"]
        data = json.dumps(request, allow_nan=False).encode("utf-8")
        if len(data) > 16384:
            raise ValueError("Plan too large")
    elif action == "status":
        argv = ["/usr/bin/python3", "-I", "-B", str(ENTRY), "status",
                "--checkpoint-dir", "/var/lib/cs-direct-installer-state"]
        data = None
    elif action == "stage":
        argv = ["/usr/bin/python3", "-I", "-B", str(ENTRY), "stage-release"]
        for key in (*RELEASE_INPUTS, "staging_dir"):
            option = "trusted-public-key" if key == "public_key" else key.replace("_", "-")
            argv.extend(["--" + option, request[key]])
        data = None
    else:
        raise ValueError("Unsupported product action")
    result = subprocess.run(argv, input=data, capture_output=True, timeout=40,
                            check=False, stdin=None if data is not None else subprocess.DEVNULL)
    if result.returncode != 0 or len(result.stdout) > 65536:
        raise ValueError("Product operation unavailable")
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise ValueError("Invalid product result")
    return value


class InstallationController(QObject):
    changed = Signal()

    def __init__(self, manager, *, backend=invoke_backend, parent=None):
        super().__init__(parent)
        self.manager, self.backend = manager, backend
        self.fields = dict(DEFAULTS, **{name: "" for name in RELEASE_INPUTS})
        self.trust_confirmed = False
        self.verified = None
        self.recipe = None
        self.local_status = None
        self.busy = self.closed = False
        self.message = "Configure a fresh device. No installation or connection has started."
        self.results = queue.Queue()
        self.epoch = 0
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    @Property("QVariantMap", notify=changed)
    def state(self):
        return dict(fields=dict(self.fields), trustConfirmed=self.trust_confirmed,
                    busy=self.busy, verified=bool(self.verified),
                    recipe=self.recipe or {}, localStatus=self.local_status or {},
                    message=self.message,
                    releaseSha256=(self.verified or {}).get("sha256", ""),
                    verifiedArtifact=(self.verified or {}).get("artifact", {}).get("path", ""),
                    canVerify=not self.busy and self.trust_confirmed and
                    all(self.fields[k].strip() for k in RELEASE_INPUTS))

    @Slot(str, "QVariant")
    def setField(self, key, value):
        if self.closed or self.busy or key not in self.fields:
            return
        if key in ("enable_tailscale", "enable_filen"):
            if type(value) is not bool:
                return
        elif key == "capacity_gib":
            if type(value) is not int or value != 16:
                self.message = "The accepted installer supports a new 16 GiB virtual USB."
                self.changed.emit()
                return
        elif not isinstance(value, str) or len(value) > 4096 or "\x00" in value:
            return
        self.fields[key] = value
        self.recipe = None
        if key in RELEASE_INPUTS:
            self.verified = None
            self.trust_confirmed = False
        self.message = "Preferences changed. Review a new plan before console installation."
        self.changed.emit()

    @Slot(bool)
    def acknowledgeTrust(self, approved):
        if not self.busy:
            self.trust_confirmed = approved is True
            self.verified = self.recipe = None
            self.changed.emit()

    def start(self, action, request):
        if self.closed or self.busy:
            return
        self.busy = True
        self.epoch += 1
        token = self.epoch
        self.message = "Checking local package and configuration; no device changes."
        self.changed.emit()

        def work():
            try:
                value = self.backend(action, request)
            except Exception:
                value = None
            self.results.put((token, action, value))
        threading.Thread(target=work, name="installer-plan", daemon=False).start()

    @Slot()
    def verifyRelease(self):
        if self.state["canVerify"]:
            request = {k: self.fields[k] for k in RELEASE_INPUTS}
            request["staging_dir"] = str(self.manager.registry.directory / "installer-releases")
            self.start("stage", request)

    @Slot()
    def buildPlan(self):
        if not self.verified:
            self.message = "Authenticate the signed release with an independently trusted publisher key first."
            self.changed.emit()
            return
        request = {k: self.fields[k] for k in DEFAULTS}
        request["release_sha256"] = self.verified["sha256"]
        if not request["enable_filen"]:
            request["filen_destination"] = ""
        self.start("plan", request)

    @Slot()
    def readLocalStatus(self):
        self.start("status", {})

    @Slot()
    def poll(self):
        try:
            token, action, value = self.results.get_nowait()
        except queue.Empty:
            return
        if self.closed or token != self.epoch:
            return
        self.busy = False
        if value is None:
            self.verified = self.recipe = None
            self.message = "Operation unavailable or refused. Check package/signature/trusted key and preferences. No installation was performed."
        elif action == "stage":
            authenticated = value.get("authenticated_release", {})
            digest = authenticated.get("sha256")
            if (authenticated.get("publisher_authenticated") is True
                    and isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest)
                    and value.get("installation_performed") is False
                    and value.get("artifact", {}).get("sha256") == digest):
                self.verified = dict(value, sha256=digest)
                self.message = "Signed package authenticated and staged locally. This does not authorize installation."
            else:
                self.verified = None
                self.message = "Release not authenticated. No installation was performed."
        elif action == "plan":
            if value.get("status") == "PLAN_READY" and value.get("installation_performed") is False:
                for stage in value.get("stages", []):
                    stage["command"] = shlex.join(stage.get("argv", []))
                self.recipe = value
                self.message = "Plan prepared. Activation requires the fresh Pi's physical console, root approval and detached USB."
            else:
                self.recipe = None
                self.message = "Plan unavailable; no installation was performed."
        else:
            self.local_status = value
            self.message = "Local-computer status received. This is not the selected remote Pi's installation result."
        self.changed.emit()

    @Slot()
    def close(self):
        self.closed = True
        self.epoch += 1
        self.timer.stop()

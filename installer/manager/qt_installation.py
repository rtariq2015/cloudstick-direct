"""Explicit package preparation and unverified physical-console guidance.

No privileged execution, startup network, remote connection or credential entry.
The existing protected fresh-Pi console helpers remain the execution authority.
"""
import hashlib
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
REPOSITORY = "rtariq2015/cloudstick-direct"
DEFAULTS = dict(device_label="CloudStick-02", capacity_gib=16,
                shared_folder="qualification", enable_tailscale=False,
                enable_filen=False, filen_destination="/CloudStick-Backup",
                operating_mode="preserve")
FILES = ("package", "manifest", "signature", "public_key")
RELEASE_INPUTS = (*FILES, "expected_version", "expected_commit")
MODES = ("github-release", "local-candidate", "publisher-signature")
STEPS = ("Package", "Fresh device", "Preferences", "Review / console", "Filen", "Verify")


def invoke_backend(action, request):
    """Fixed, non-installing CLI allowlist. Network only on explicit GitHub actions."""
    argv = ["/usr/bin/python3", "-I", "-B", str(ENTRY)]
    data = None
    if action == "plan":
        argv.append("plan")
        data = json.dumps(request, allow_nan=False).encode("utf-8")
    elif action == "status":
        argv.extend(["status", "--checkpoint-dir", "/var/lib/cs-direct-installer-state"])
    elif action in ("stage", "stage-checksum"):
        argv.append("stage-release" if action == "stage" else "stage-checksum-release")
        keys = RELEASE_INPUTS if action == "stage" else ("package", "manifest")
        for key in (*keys, "staging_dir"):
            option = "trusted-public-key" if key == "public_key" else key.replace("_", "-")
            argv.extend(["--" + option, request[key]])
    elif action == "list-releases":
        argv.append("list-github-releases")
    elif action == "resolve-release":
        identifier = request["release_id"]
        if type(identifier) is not int or identifier <= 0:
            raise ValueError("Invalid release selection")
        argv.extend(["resolve-github-release", "--release-id", str(identifier)])
    elif action == "fetch-release":
        argv.extend(["fetch-stage-github-release", "--staging-dir", request["staging_dir"]])
        data = json.dumps({"descriptor": request["descriptor"]}, allow_nan=False).encode("utf-8")
    else:
        raise ValueError("Unsupported product action")
    if data is not None and len(data) > 16384:
        raise ValueError("Request too large")
    result = subprocess.run(argv, input=data, capture_output=True,
                            timeout=310 if action in ("list-releases", "resolve-release", "fetch-release") else 40,
                            check=False, stdin=None if data is not None else subprocess.DEVNULL)
    if result.returncode != 0 or len(result.stdout) > 1048576:
        raise ValueError("Product operation unavailable")
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise ValueError("Invalid product result")
    return value


def hex_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def valid_release(release):
    """Validate the presentation identity, independently of UI-supplied fields."""
    if not isinstance(release, dict) or set(release) != {
            "schema", "product", "architecture", "version", "source_commit", "filename", "sha256", "size"}:
        return False
    version = release.get("version")
    return (type(release["schema"]) is int and release["schema"] == 1
            and release["product"] == "cloudstick-installer" and release["architecture"] == "all"
            and isinstance(version, str) and re.fullmatch(r"[0-9][A-Za-z0-9.+~:-]{0,63}", version) is not None
            and release["filename"] == "cloudstick-installer_" + version + "_all.deb"
            and isinstance(release["source_commit"], str)
            and re.fullmatch("[0-9a-f]{40}", release["source_commit"]) is not None
            and hex_digest(release["sha256"]) and type(release["size"]) is int
            and 1 <= release["size"] <= 512 * 1024**2)


def manifest_digest(release):
    return hashlib.sha256((json.dumps(release, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")).hexdigest()


def valid_descriptor(value, identifier):
    return (isinstance(value, dict) and set(value) == {"schema", "repository", "release_id", "tag",
            "manifest_asset_id", "package_asset_id", "manifest_sha256", "release"}
            and type(value.get("schema")) is int and value["schema"] == 1
            and value.get("repository") == REPOSITORY
            and type(value.get("release_id")) is int and value["release_id"] == identifier
            and isinstance(value.get("tag"), str) and 0 < len(value["tag"]) <= 256
            and all(type(value.get(k)) is int and value[k] > 0 for k in ("manifest_asset_id", "package_asset_id"))
            and value["manifest_asset_id"] != value["package_asset_id"]
            and valid_release(value.get("release"))
            and value.get("manifest_sha256") == manifest_digest(value["release"]))


class InstallationController(QObject):
    changed = Signal()

    def __init__(self, manager, *, backend=invoke_backend, parent=None):
        super().__init__(parent)
        self.manager, self.backend = manager, backend
        self.fields = dict(DEFAULTS, **{name: "" for name in RELEASE_INPUTS})
        self.mode = MODES[0]
        self.releases, self.release_id, self.descriptor = [], 0, None
        self.release_state = "Not loaded. Load releases explicitly from " + REPOSITORY + "."
        self.trust_confirmed = False
        self.verified = self.recipe = self.local_status = None
        self.step = self.console_index = 0
        self.fresh_reviewed = False
        self.filen_sign_in = "unknown"
        self.acknowledged = []
        self.busy = self.closed = False
        self.message = "Choose a package. No installation or connection has started."
        self.results = queue.Queue()
        self.epoch = 0
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        self.device_context = self.current_device_context()
        self.manager.changed.connect(self.deviceContextChanged)

    def current_device_context(self):
        state = self.manager.state
        return (tuple(state["selection"]), state["mode"], state["authentication"], state["result"])

    @Slot()
    def deviceContextChanged(self):
        context = self.current_device_context()
        if not self.closed and context != self.device_context:
            self.device_context = context
            self.fresh_reviewed = False
            self.changed.emit()

    def resume_console_cursor(self):
        stages = self.console_stages()
        self.console_index = 0
        while self.console_index < len(stages) and stages[self.console_index]["id"] in self.acknowledged:
            self.console_index += 1

    def console_stages(self):
        stages = (self.recipe or {}).get("stages", [])
        if self.step == 4:
            return [s for s in stages if s["id"] in ("configure_filen", "activate_filen")
                    or (s["id"] == "authenticate_filen" and self.filen_sign_in == "deferred")]
        return [s for s in stages if s["id"] not in
                ("configure_filen", "authenticate_filen", "activate_filen", "verify")]

    @Property("QVariantMap", notify=changed)
    def state(self):
        stages = self.console_stages()
        current = stages[self.console_index] if self.console_index < len(stages) else {}
        return dict(fields=dict(self.fields), mode=self.mode, step=self.step, steps=list(STEPS),
                    releases=self.releases, releaseId=self.release_id, descriptor=self.descriptor or {},
                    releaseState=self.release_state, trustConfirmed=self.trust_confirmed,
                    busy=self.busy, verified=bool(self.verified), recipe=self.recipe or {},
                    localStatus=self.local_status or {}, message=self.message,
                    release=(self.verified or {}).get("release", (self.descriptor or {}).get("release", {})),
                    releaseSha256=(self.verified or {}).get("sha256", ""),
                    verifiedArtifact=(self.verified or {}).get("artifact", {}).get("path", ""),
                    freshReviewed=self.fresh_reviewed, filenSignIn=self.filen_sign_in,
                    acknowledged=list(self.acknowledged), consoleStage=current,
                    consoleIndex=self.console_index, consoleCount=len(stages),
                    canAcknowledge=bool(current) and not self.busy and not (
                        current.get("id") == "configure_filen" and self.filen_sign_in == "unknown"),
                    canNext=not self.busy and (bool(self.verified) if self.step == 0 else
                        self.fresh_reviewed if self.step == 1 else True if self.step == 2 else
                        bool(self.recipe) and not current if self.step in (3, 4) else False),
                    canVerify=not self.busy and (bool(self.descriptor) if self.mode == MODES[0] else
                        all(self.fields[k].strip() for k in ("package", "manifest")) if self.mode == MODES[1] else
                        self.trust_confirmed and all(self.fields[k].strip() for k in RELEASE_INPUTS)))

    def invalidate(self, release=False):
        self.epoch += 1
        self.recipe = None
        self.console_index = 0
        self.acknowledged = []
        self.filen_sign_in = "unknown"
        if release:
            self.verified = None
            self.trust_confirmed = False

    @Slot(str)
    def setMode(self, mode):
        if self.closed or mode not in MODES or mode == self.mode:
            return
        self.invalidate(release=True)
        self.mode, self.step, self.descriptor = mode, 0, None
        self.message = "Package mode changed. Verify this selection before continuing."
        self.changed.emit()

    @Slot(str, "QVariant")
    def setField(self, key, value):
        if self.closed or key not in self.fields or self.fields[key] == value:
            return
        if key in ("enable_tailscale", "enable_filen"):
            if type(value) is not bool:
                return
        elif key == "capacity_gib":
            if type(value) is not int or value != 16:
                return
        elif not isinstance(value, str) or len(value) > 4096 or "\x00" in value:
            return
        self.fields[key] = value
        self.invalidate(release=key in RELEASE_INPUTS)
        self.message = "Inputs changed. Prepare a new plan before console installation."
        self.changed.emit()

    @Slot(bool)
    def acknowledgeTrust(self, approved):
        if not self.closed and not self.busy:
            self.invalidate(release=True)
            self.trust_confirmed = approved is True
            self.changed.emit()

    @Slot(bool)
    def reviewFreshDevice(self, reviewed):
        if not self.closed and not self.busy:
            self.fresh_reviewed = reviewed is True
            self.changed.emit()

    @Slot(str)
    def setFilenSignIn(self, status):
        if not self.closed and status in ("unknown", "deferred", "preserved", "signed-in"):
            # A manual observation for guidance only, never proof of authentication.
            if "configure_filen" in self.acknowledged:
                return
            self.filen_sign_in = status
            self.changed.emit()

    @Slot()
    def nextStep(self):
        if self.closed or not self.state["canNext"]:
            return
        self.step += 1
        if self.step == 4 and not self.fields["enable_filen"]:
            self.step = 5
        self.resume_console_cursor()
        self.changed.emit()

    @Slot()
    def previousStep(self):
        if not self.closed and not self.busy and self.step:
            self.step -= 1
            if self.step == 4 and not self.fields["enable_filen"]:
                self.step = 3
            self.resume_console_cursor()
            self.changed.emit()

    @Slot()
    def acknowledgeConsoleStep(self):
        if self.closed or not self.state["canAcknowledge"]:
            return
        identifier = self.state["consoleStage"]["id"]
        if identifier not in self.acknowledged:
            self.acknowledged.append(identifier)
        self.console_index += 1
        self.message = "Manual step acknowledged only. Installation, sign-in and backup remain unverified."
        self.changed.emit()

    def start(self, action, request):
        if self.closed or self.busy:
            return
        self.busy = True
        self.epoch += 1
        token = self.epoch
        self.message = {"list-releases": "Loading release metadata from GitHub…",
                        "resolve-release": "Resolving the selected release manifest…",
                        "fetch-release": "Downloading and verifying the selected package…",
                        "plan": "Preparing a local plan…", "status": "Reading this computer's checkpoint…"}.get(
                            action, "Verifying and staging local package…") + " No device installation is running."
        self.changed.emit()

        def work():
            try:
                value = self.backend(action, request)
            except Exception:
                value = None
            self.results.put((token, action, value))
        threading.Thread(target=work, name="installer-preparation", daemon=False).start()

    @Slot()
    def loadReleases(self):
        if self.closed or self.busy or self.mode != MODES[0]:
            return
        self.invalidate(release=True)
        self.releases, self.release_id, self.descriptor = [], 0, None
        self.release_state = "Loading release metadata…"
        self.start("list-releases", {})

    @Slot(int)
    def selectRelease(self, identifier):
        if self.closed or not any(r["id"] == identifier for r in self.releases):
            return
        self.invalidate(release=True)
        self.release_id, self.descriptor = identifier, None
        self.changed.emit()

    @Slot()
    def resolveRelease(self):
        if self.mode == MODES[0] and self.release_id and not self.busy:
            self.invalidate(release=True)
            self.descriptor = None
            self.start("resolve-release", {"release_id": self.release_id})

    @Slot()
    def verifyRelease(self):
        if self.state["canVerify"]:
            staging = str(self.manager.registry.directory / "installer-releases")
            self.verified = self.recipe = None
            if self.mode == MODES[0]:
                self.start("fetch-release", {"descriptor": self.descriptor, "staging_dir": staging})
            else:
                keys = RELEASE_INPUTS if self.mode == MODES[2] else ("package", "manifest")
                self.start("stage" if self.mode == MODES[2] else "stage-checksum",
                           {**{k: self.fields[k] for k in keys}, "staging_dir": staging})

    @Slot()
    def buildPlan(self):
        if not self.verified:
            self.message = "Verify the selected package first; Advanced requires an independently trusted publisher key."
            self.changed.emit()
            return
        request = {k: self.fields[k] for k in DEFAULTS}
        request.update(release_sha256=self.verified["sha256"], verification_method=(
            "publisher-signature" if self.mode == MODES[2] else "sha256"))
        if not request["enable_filen"]:
            request["filen_destination"] = ""
        self.recipe = None
        self.console_index = 0
        self.acknowledged = []
        self.filen_sign_in = "unknown"
        self.start("plan", request)

    @Slot()
    def readLocalStatus(self):
        self.start("status", {})

    def accept_checksum(self, value):
        release, artifact = value.get("release"), value.get("artifact")
        if not valid_release(release) or not isinstance(artifact, dict):
            return False
        if (type(value.get("schema")) is not int or value["schema"] != 1
                or value.get("status") != "CHECKSUM_PACKAGE_STAGED"
                or value.get("verification_method") != "sha256"
                or value.get("checksum_verified") is not True
                or value.get("publisher_authenticated") is not False
                or any(value.get(k) is not False for k in (
                    "installation_authorized", "installation_performed", "package_executed"))
                or "authenticated_release" in value
                or value.get("manifest_sha256") != manifest_digest(release)
                or artifact.get("sha256") != release["sha256"]
                or type(artifact.get("size")) is not int or artifact["size"] != release["size"]
                or artifact.get("mode") != "0400" or not isinstance(artifact.get("path"), str)
                or Path(artifact["path"]) != self.manager.registry.directory / "installer-releases" / (release["sha256"] + ".deb")):

            return False
        if self.mode == MODES[0]:
            return (value.get("provenance") == "github-release" and self.descriptor is not None
                    and release == self.descriptor["release"]
                    and value["manifest_sha256"] == self.descriptor["manifest_sha256"]
                    and all(type(value.get(k)) is type(self.descriptor[k])
                            and value[k] == self.descriptor[k] for k in (
                                "repository", "release_id", "tag", "manifest_asset_id", "package_asset_id")))
        return self.mode == MODES[1] and value.get("provenance") == "local-candidate"

    @Slot()
    def poll(self):
        try:
            token, action, value = self.results.get_nowait()
        except queue.Empty:
            return
        if self.closed:
            return
        self.busy = False
        if token != self.epoch:
            self.changed.emit()
            return
        if not isinstance(value, dict) or value.get("status") == "REJECTED":
            self.verified = self.recipe = None
            self.message = "Operation unavailable or refused. Check package inputs and preferences. No installation was performed."
            if action in ("list-releases", "resolve-release", "fetch-release"):
                self.descriptor = None
                self.release_state = "Release metadata/download unavailable. No automatic retry."
        elif action == "list-releases":
            releases = value.get("releases")
            valid = (isinstance(releases, list) and all(isinstance(r, dict)
                and type(r.get("id")) is int and r["id"] > 0
                and isinstance(r.get("tag"), str) and 0 < len(r["tag"]) <= 256
                and isinstance(r.get("name"), str) and len(r["name"]) <= 256
                and type(r.get("prerelease")) is bool for r in releases)
                and len({r["id"] for r in releases}) == len(releases))
            if valid and value.get("status") == "RELEASES_AVAILABLE" and releases:
                self.releases = releases
                self.release_state = "Choose a release, then resolve its manifest. Prereleases require explicit selection."
            elif valid and value.get("status") == "NO_PUBLISHED_RELEASE" and not releases:
                self.release_state = "No published release is available. Download is disabled. Local qualification candidates can be checked separately."
            else:
                self.release_state = "Release list unavailable or invalid. Download is disabled."
            self.message = self.release_state
        elif action == "resolve-release":
            descriptor = value.get("descriptor")
            if value.get("status") == "RELEASE_RESOLVED" and valid_descriptor(descriptor, self.release_id):
                self.descriptor = descriptor
                self.message = "Release metadata resolved. Download and verify these exact bytes next."
            else:
                self.descriptor = None
                self.message = "Release missing, changed or invalid. Download is disabled."
        elif action in ("stage-checksum", "fetch-release"):
            self.verified = dict(value, sha256=value["release"]["sha256"]) if self.accept_checksum(value) else None
            self.message = ("SHA256 verified and staged locally. Publisher is not independently authenticated; this does not authorize installation."
                            if self.verified else "Checksum receipt invalid or mismatched. No installation was performed.")
        elif action == "stage":
            authenticated = value.get("authenticated_release", {})
            digest = authenticated.get("sha256") if isinstance(authenticated, dict) else None
            if (self.mode == MODES[2] and isinstance(authenticated, dict)
                    and authenticated.get("publisher_authenticated") is True and hex_digest(digest)
                    and value.get("installation_performed") is False
                    and isinstance(value.get("artifact"), dict) and value["artifact"].get("sha256") == digest):
                self.verified = dict(value, sha256=digest)
                self.message = "Signed package authenticated and staged locally. This does not authorize installation."
            else:
                self.verified = None
                self.message = "Release not authenticated. No installation was performed."
        elif action == "plan":
            if (self.verified and value.get("status") == "PLAN_READY"
                    and value.get("installation_performed") is False
                    and value.get("release_sha256") == self.verified["sha256"]
                    and value.get("verification_method") == ("publisher-signature" if self.mode == MODES[2] else "sha256")
                    and value.get("physical_console_required") is True
                    and value.get("remote_privileged_installation") is False
                    and isinstance(value.get("stages"), list)
                    and all(isinstance(s, dict) and isinstance(s.get("id"), str)
                            and isinstance(s.get("argv"), list) and all(isinstance(a, str) for a in s["argv"])
                            for s in value["stages"])):
                for stage in value["stages"]:
                    stage["command"] = shlex.join(stage["argv"])
                self.recipe = value
                self.message = "Plan prepared. Fresh Pi physical console, root approval and detached USB remain required."
            else:
                self.recipe = None
                self.message = "Plan unavailable or mismatched; no installation was performed."
        else:
            self.local_status = value
            self.message = "Local-computer status received. This is not the selected remote Pi's installation result."
        self.changed.emit()

    @Slot()
    def close(self):
        self.closed = True
        self.epoch += 1
        self.timer.stop()

"""Explicit verified-release preparation, selected-card UI and console guidance.

No startup device/network actions. Protected SD reads/writes use the installed helper.
"""
import hashlib
import copy
import fcntl
import json
import os
from pathlib import Path
import queue
import re
import shlex
import selectors
import stat
import subprocess
import tempfile
import threading

from sd_media import eject_selected

from PySide6.QtCore import QEvent, QObject, Property, QTimer, QUrl, Signal, Slot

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
SD_PI_PACKAGE = dict(version="0.6.0+candidate3", size=348340,
                     source_commit="2db303a2be9d0921957c6d18ecc0018151c66830",
                     sha256="cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791")
SD_STATE_DIRECTORY = "var/lib/cloudstick-sd-install"
SD_BOOTSTRAP_DIRECTORY = "usr/lib/cloudstick-sd-bootstrap"
SD_BOOTSTRAP_FILES = ("sd_firstboot.py", "sd_install.py", "sd_target.py", "sd_provision.py", "sd_network.py")
SD_UNIT = "etc/systemd/system/cloudstick-sd-finalize.service"
SD_LINK = "etc/systemd/system/multi-user.target.wants/cloudstick-sd-finalize.service"
SD_HELPER = Path("/usr/lib/cloudstick-installer/setup/unified_install.py")
SD_ARGV = ("/usr/bin/pkexec", "--disable-internal-agent", "/usr/bin/python3", "-I", "-B", str(SD_HELPER), "sd-apply")
SD_ADMIN_ARGV = {action: (*SD_ARGV[:-1], action)
                 for action in ("sd-inspect", "sd-plan", "sd-apply")}


def installed_sd_helper():
    """Only the fixed, root-owned installed tree may be elevated."""
    try:
        for path in (SD_HELPER, *SD_HELPER.parents):
            info = path.lstat()
            if info.st_uid != 0 or info.st_mode & 0o022 or stat.S_ISLNK(info.st_mode):
                return False
        return stat.S_ISREG(SD_HELPER.lstat().st_mode)
    except OSError:
        return False


def hash_sd_credentials(username, password, maintenance_password):
    # Imported only on explicit submission; this helper is pure and never reads media.
    import sys
    setup = str(ROOT / "setup")
    if setup not in sys.path:
        sys.path.insert(0, setup)
    from sd_install import credential_hashes
    return credential_hashes(username, password, maintenance_password)


def apply_sd(request, progress=None):
    return _invoke_sd_administrator("sd-apply", request, progress)


def _invoke_sd_administrator(action, request, progress=None):
    """Drain both pipes with bounded JSONL buffering; never kill/replay a writer.

    A missing/invalid final result is uncertain, even after exit zero. Stderr is
    drained and discarded, never shown or retained. No arbitrary root argv.
    """
    if action not in SD_ADMIN_ARGV:
        raise ValueError("Unsupported administrator SD action")
    if not installed_sd_helper():
        return {"status": "SD_HELPER_MISSING"}
    data = json.dumps(request, allow_nan=False).encode("utf-8")
    if len(data) > 1048576:
        raise ValueError("SD request too large")
    process = subprocess.Popen(SD_ADMIN_ARGV[action], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    final, buffer, total, invalid, offset = None, b"", 0, False, 0
    with selectors.DefaultSelector() as selector:
        for pipe, event in ((process.stdin, selectors.EVENT_WRITE),
                            (process.stdout, selectors.EVENT_READ),
                            (process.stderr, selectors.EVENT_READ)):
            os.set_blocking(pipe.fileno(), False)
            selector.register(pipe, event)
        while selector.get_map():
            for key, _ in selector.select(timeout=1):
                pipe = key.fileobj
                if pipe is process.stdin:
                    try:
                        offset += os.write(pipe.fileno(), data[offset:offset + 8192])
                    except BrokenPipeError:
                        offset = len(data)
                    if offset == len(data):
                        selector.unregister(pipe)
                        pipe.close()
                    continue
                chunk = os.read(pipe.fileno(), 8192)
                if not chunk:
                    selector.unregister(pipe)
                    pipe.close()
                    continue
                if pipe is process.stderr:
                    continue
                total += len(chunk)
                if total > 1048576:
                    invalid, buffer = True, b""
                if invalid:
                    continue
                buffer += chunk
    code = process.wait()
    if buffer.strip() and not invalid:
        try:
            value = json.loads(buffer)
            final = value.get("result") if value.get("event") == "result" else value
        except (ValueError, AttributeError):
            # Optional JSONL framing; current backend emits one final JSON object.
            try:
                for line in buffer.splitlines():
                    value = json.loads(line)
                    if value.get("event") == "progress" and final is None:
                        if progress:
                            progress()
                    elif value.get("event") == "result" and final is None:
                        final = value.get("result")
                    else:
                        invalid = True
            except (ValueError, AttributeError):
                invalid = True
    if code != 0 or invalid or not isinstance(final, dict):
        return {"status": "SD_OUTCOME_UNKNOWN",
                "receipt": final.get("receipt", {}) if isinstance(final, dict) else {}}
    return final


def invoke_backend(action, request):
    """Fixed CLI allowlist; protected SD actions use only the installed helper."""
    argv = ["/usr/bin/python3", "-I", "-B", str(ENTRY)]
    data = None
    if action in SD_ADMIN_ARGV:
        return _invoke_sd_administrator(action, request)
    if action == "sd-discover":
        argv.append(action)
        data = json.dumps(request, allow_nan=False).encode("utf-8")
    elif action == "plan":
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
    if data is not None and len(data) > (1048576 if action.startswith("sd-") else 16384):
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


def admitted_sd_release(release, *, paired=True):
    """Presentation guard only; installed helper independently admits execution."""
    if not valid_release(release):
        return False
    if all(release[k] == v for k, v in SD_PI_PACKAGE.items()):
        return True
    from sd_install import FRESH_RELEASE
    return paired and release == FRESH_RELEASE


def valid_sd_writes(plan):
    """Check the schema2 presentation; root helper remains execution authority."""
    writes = plan.get("writes")
    fields = {
            "package", "bootstrap", "bootstrap_admission", "records", "firstboot_unit",
            "firstboot_enable_link", "boot", "staging_only", "native_pending"}
    if plan.get('schema') == 3:
        fields |= {'helper_package', 'helper_admission', 'helper_native_action', 'helper_completion_receipt'}
    if not isinstance(writes, dict) or set(writes) != fields:
        return False
    if plan.get('schema') == 3 and (writes['helper_package'] != SD_STATE_DIRECTORY + '/manager-runtime.deb'
            or writes['helper_admission'] != SD_STATE_DIRECTORY + '/manager-admission.json'
            or writes['helper_completion_receipt'] != 'var/lib/cloudstick-public-status/installation.json'
            or writes['helper_native_action'] != 'Native dpkg upgrade to the admitted account runtime after core commissioning'):
        return False
    bootstrap = writes["bootstrap"]
    if (not isinstance(bootstrap, dict) or set(bootstrap) != {
            SD_BOOTSTRAP_DIRECTORY + "/" + n for n in SD_BOOTSTRAP_FILES}
            or not all(isinstance(r, dict) and set(r) == {"sha256", "mode"}
                       and hex_digest(r["sha256"]) and type(r["mode"]) is int
                       and r["mode"] == 0o644 for r in bootstrap.values())):
        return False
    admission = dict(schema=1, files={n: bootstrap[SD_BOOTSTRAP_DIRECTORY + "/" + n]
                                    for n in SD_BOOTSTRAP_FILES})
    identity = hashlib.sha256(json.dumps(admission, sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=True, allow_nan=False).encode("ascii")).hexdigest()
    return (writes["package"] == SD_STATE_DIRECTORY + "/candidate3.deb"
            and writes["bootstrap_admission"] == SD_BOOTSTRAP_DIRECTORY + "/admission.json"
            and writes["records"] == SD_STATE_DIRECTORY
            and writes["firstboot_unit"] == SD_UNIT and writes["firstboot_enable_link"] == SD_LINK
            and writes["boot"] == ["config.txt", "config.txt.cloudstick-original", "config.txt.cloudstick-new"]
            and writes["staging_only"] is True and plan.get("product_digest") == identity
            and isinstance(writes["native_pending"], list) and bool(writes["native_pending"])
            and all(isinstance(item, str) and item for item in writes["native_pending"]))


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


MAX_CARD_RECORDS = 128


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate card record field")
    return fields


def card_record_bytes(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o077 or info.st_size > 65536):
            raise OSError("Unsafe card history")
        data = stream.read(65537)
        if len(data) != info.st_size:
            raise OSError("Card history changed")
        return data


def card_records(data):
    # Keep the original single-card format. Older readers fail closed on a history.
    value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
    if (type(value) is dict and set(value) == {"schema", "records"}
            and type(value["schema"]) is int and value["schema"] == 2):
        records = value["records"]
        if type(records) is not list or not 2 <= len(records) <= MAX_CARD_RECORDS:
            raise ValueError("Invalid card history length")
    else:
        if len(data) > 1024:
            raise ValueError("Oversized card record")
        records = [value]
    targets, plans = set(), set()
    for index, record in enumerate(records):
        if (type(record) is not dict or set(record) != {"schema", "phase", "target_id", "plan_digest"}
                or type(record["schema"]) is not int or record["schema"] != 1
                or not hex_digest(record["target_id"]) or not hex_digest(record["plan_digest"])
                or record["target_id"] in targets or record["plan_digest"] in plans
                or record["phase"] not in ("outcome-unknown", "prepared-offline", "review-required")
                or (index < len(records) - 1 and record["phase"] != "prepared-offline")):
            raise ValueError("Invalid card history")
        targets.add(record["target_id"])
        plans.add(record["plan_digest"])
    return records


class InstallationController(QObject):
    changed = Signal()
    clearSecrets = Signal()

    def __init__(self, manager, *, backend=invoke_backend, credential_hasher=hash_sd_credentials, parent=None):
        super().__init__(parent)
        self.manager, self.backend = manager, backend
        self.credential_hasher = credential_hasher
        self.method = "sd-card"
        self.cards, self.target, self.inspection = [], None, None
        self.sd_plan = self.sd_receipt = self._credential_hashes = None
        self.sd_summary, self.sd_pending = [], []
        self.sd_phase = "idle"
        self.target_confirmed = self.firstboot_consent = self.apply_claimed = False
        self.guarded_window = None
        self.fields = dict(DEFAULTS, **{name: "" for name in RELEASE_INPUTS})
        self.fields["filen_destination"] = "/CloudStick-Test-Backup"
        self.mode = MODES[0]
        self.releases, self.release_id, self.descriptor = [], 0, None
        self.release_state = "Not loaded. Load releases explicitly from " + REPOSITORY + "."
        self.trust_confirmed = False
        self.verified = self.recipe = self.local_status = None
        self.product_bundle = None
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
        self.eject_status = "idle"
        self.eject_confirmed = False
        self.write_record = self.manager.registry.directory / "sd-write-state.json"
        self.previous_write = ""
        self.prior_records = []
        self.prior_bytes = self.claim_bytes = None
        self.card_identity = self.network_hint = ""
        self.load_card_history()
        if self.previous_write == "prepared-offline":
            self.restore_pairing(self.prior_records[-1]["plan_digest"])
        self.device_context = self.current_device_context()
        self.manager.changed.connect(self.deviceContextChanged)

    def restore_pairing(self, digest, supplied=None, hint=""):
        from device_registry import EnrollmentBlocked, validate_public_key
        from qt_preferences import PrivateSettings
        self.card_identity = self.network_hint = ""
        prefs = PrivateSettings(self.manager.registry.directory / "setup-progress.ini")
        path = "prepared/" + digest
        try:
            key = validate_public_key(supplied if isinstance(supplied, str) else prefs.value(path, "", type=str))
        except (EnrollmentBlocked, ValueError, OSError):
            return
        if supplied is None:
            hint = prefs.value(path + "-address", "", type=str)
        if isinstance(hint, str) and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.local", hint):
            self.network_hint = hint
        if supplied is not None:
            prefs.setValue(path, key)
            prefs.setValue(path + "-address", self.network_hint)
        self.card_identity = key

    def load_card_history(self):
        if not os.path.lexists(self.write_record):
            return
        self.apply_claimed = True
        self.sd_phase = "outcome-unknown"
        self.message = "This installation has a saved card record. Review it to continue."
        try:
            data = card_record_bytes(self.write_record)
            records = card_records(data)
        except (OSError, ValueError, RecursionError):
            self.previous_write = "unreadable"
            return
        self.previous_write = records[-1]["phase"]
        self.prior_bytes, self.prior_records = data, records

    def can_start_another(self):
        return (self.apply_claimed and self.previous_write == "prepared-offline"
                and self.sd_phase == "outcome-unknown" and self.claim_bytes is None
                and 0 < len(self.prior_records) < MAX_CARD_RECORDS)

    @Slot(bool)
    def beginAnotherCard(self, confirmed):
        if (confirmed is not True or self.closed or self.busy or not self.can_start_another()
                or self.manager.update_controller.operationsBlocked):
            return
        try:
            if card_record_bytes(self.write_record) != self.prior_bytes:
                raise OSError("Card history changed")
        except OSError:
            self.previous_write = "unreadable"
            self.message = "The previous record changed. Reopen Manager to review it before continuing."
            self.changed.emit()
            return
        # No disk change until a new plan has both approvals. Closing here is harmless.
        self.apply_claimed = False
        self.previous_write = ""
        self.method, self.step = "sd-card", 0
        self.cards, self.target, self.inspection = [], None, None
        self.invalidate(release=True)
        self.invalidate_sd(clear_credentials=True)
        self.card_identity = self.network_hint = ""
        self.message = "Previous record kept. Choose setup files for a different card."
        self.changed.emit()

    def current_device_context(self):
        state = self.manager.state
        return (tuple(state["selection"]), state["mode"], state["authentication"], state["result"])

    @Slot()
    def deviceContextChanged(self):
        context = self.current_device_context()
        if not self.closed and context != self.device_context:
            self.device_context = context
            self.fresh_reviewed = False
            if self.method == "sd-card" and not self.apply_claimed:
                self.invalidate_sd(clear_credentials=True)
                self.epoch += 1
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
        return dict(method=self.method, sd=self.sd_state(), fields=dict(self.fields), mode=self.mode, step=self.step, steps=list(STEPS),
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
                    canVerify=not self.busy and not self.apply_claimed and (bool(self.descriptor) if self.mode == MODES[0] else
                        all(self.fields[k].strip() for k in ("package", "manifest")) if self.mode == MODES[1] else
                        self.trust_confirmed and all(self.fields[k].strip() for k in RELEASE_INPUTS)))

    def invalidate(self, release=False):
        self.invalidate_sd()
        self.epoch += 1
        self.recipe = None
        self.console_index = 0
        self.acknowledged = []
        self.filen_sign_in = "unknown"
        if release:
            self.verified = None
            self.product_bundle = None
            self.trust_confirmed = False

    @Slot(str)
    def setMode(self, mode):
        if self.closed or self.apply_claimed or mode not in MODES or mode == self.mode:
            return
        self.invalidate(release=True)
        self.mode, self.step, self.descriptor = mode, 0, None
        self.message = "Package mode changed. Verify this selection before continuing."
        self.changed.emit()

    @Slot(str, "QVariant")
    def setField(self, key, value):
        if self.closed or self.apply_claimed or key not in self.fields or self.fields[key] == value:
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
        if hasattr(self.manager, 'update_controller') and (self.manager.update_controller.state['installing'] or self.manager.update_controller.state['recovery']):
            return
        if self.closed or self.busy or getattr(self.manager, "website_restarting", False):
            return
        self.busy = True
        self.epoch += 1
        token = self.epoch
        self.message = {"fresh-kit": "Checking both setup files against this Manager…",
                        "list-releases": "Loading release metadata from GitHub…",
                        "resolve-release": "Resolving the selected release manifest…",
                        "fetch-release": "Downloading and verifying the selected package…",
                        "plan": "Preparing a local plan…", "status": "Reading this computer's checkpoint…"}.get(
                            action, "Verifying and staging local package…") + " No device installation is running."
        if action.startswith("sd-"):
            self.message = {"sd-discover": "Reading card metadata only…",
                            "sd-inspect": "Administrator access requested to inspect protected card files. Authentication may be required; this check does not write to the card…",
                            "sd-plan": "Administrator access requested to bind protected card files into the exact plan. Authentication may be required; planning does not write to the card…",
                            "sd-eject": "Unmounting the exact selected card. Keep it connected until verification completes.",
                            "sd-apply": "Administrator preparation in progress. Keep Manager open; do not remove the card or retry."}[action]
        self.changed.emit()

        def work():
            try:
                if action == 'fresh-kit':
                    from desktop_update import stage_fresh_kit
                    value = stage_fresh_kit(*request)
                else:
                    value = (eject_selected(request, approved=True, write_complete=True)
                             if action == "sd-eject" else self.backend(action, request))
            except Exception:
                value = None
            self.results.put((token, action, value))
        threading.Thread(target=work, name="installer-preparation", daemon=False).start()

    @Slot(QUrl)
    def chooseSetupKit(self, url):
        updates = self.manager.update_controller
        if (self.closed or self.busy or self.apply_claimed or self.method != 'sd-card' or self.step != 0
                or not updates.state['canCheck'] or not updates.runtime_supported
                or not url.isLocalFile() or url.host() or not url.toLocalFile()):
            return
        self.invalidate(release=True)
        self.invalidate_sd(clear_credentials=True)
        self.cards, self.target, self.inspection = [], None, None
        self.start('fresh-kit', (url.toLocalFile(), self.manager.registry.directory / 'product-releases'))

    @Slot()
    def loadReleases(self):
        if self.closed or self.busy or self.apply_claimed or self.mode != MODES[0]:
            return
        self.invalidate(release=True)
        self.releases, self.release_id, self.descriptor = [], 0, None
        self.release_state = "Loading release metadata…"
        self.start("list-releases", {})

    @Slot(int)
    def selectRelease(self, identifier):
        if self.closed or self.apply_claimed or not any(r["id"] == identifier for r in self.releases):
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
        if self.method == "sd-card":
            self.buildSdPlan()
            return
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
        if action == 'fresh-kit':
            if (value is None or self.apply_claimed or self.step != 0 or self.method != 'sd-card'
                    or self.manager.update_controller.operationsBlocked):
                self.message = "Setup files could not be verified. Choose the original setup folder that came with this Manager. No card was changed."
            else:
                self.product_bundle = value
                self.verified = value['pi_core']
                self.mode = 'local-candidate'
                self.step = 1
                self.message = "Setup files verified against this Manager. Choose the new card."
            self.changed.emit()
            return
        if action == "sd-eject":
            self.eject_status = value.get("status", "failed") if isinstance(value, dict) else "failed"
            if self.eject_status not in ("ejected", "busy", "auth-required", "unavailable", "failed", "blocked"):
                self.eject_status = "failed"
            self.message = {
                "ejected": "Both selected-card partitions are verified unmounted. You can remove the card. The reader remains powered. Pi boot, hardware and accounts remain unverified.",
                "busy": "The card is busy. Close files using it. Eject stopped; do not remove it. No automatic retry.",
                "auth-required": "The operating system requires authorization to unmount this card. Eject stopped; do not remove it. No automatic retry.",
                "unavailable": "UDisks unmount is unavailable. Eject is incomplete; do not remove the card.",
            }.get(self.eject_status, "Eject could not be verified and may be partial. Do not remove the card. Obtain reviewed cleanup guidance; no automatic retry.")
            if self.eject_status != "ejected":
                self.message += " Some partitions may already be unmounted; further cleanup needs review."
            self.changed.emit()
            return
        if action.startswith("sd-"):
            self.accept_sd(action, value)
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
                if all(k in authenticated for k in ("version", "source_commit", "size")):
                    release = dict(schema=1, product="cloudstick-installer", architecture="all",
                                   version=authenticated["version"], source_commit=authenticated["source_commit"],
                                   size=authenticated["size"], sha256=digest,
                                   filename="cloudstick-installer_" + authenticated["version"] + "_all.deb")
                    if valid_release(release):
                        self.verified["release"] = release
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

    def sd_state(self):
        ready = (self.inspection or {}).get("status") == "SD_TARGET_READY"
        return dict(cards=copy.deepcopy(self.cards), needsFirstStart=self.needs_first_start(), targetId=(self.target or {}).get("id", ""),
                    checks=(self.inspection or {}).get("checks", []),
                    missingPackages=(self.inspection or {}).get("missing_packages", []),
                    inspected=ready, credentialsReady=bool(self._credential_hashes),
                    planReady=bool(self.sd_plan), planText=self.sd_plan_text(),
                    offlineWrites=self.sd_write_inventory(), bootstrapIdentity=(self.sd_plan or {}).get("product_digest", ""),
                    packageState=self.sd_package_state(),
                    summary=self.sd_summary, pending=self.sd_pending, phase=self.sd_phase,
                    canStartAnother=self.can_start_another(),
                    receipt=self.sd_receipt or {}, locked=self.apply_claimed, previousWrite=self.previous_write,
                    ejectStatus=self.eject_status, ejectConfirmed=self.eject_confirmed,
                    ejectLabel={"idle": "Awaiting your confirmation", "ejecting": "Unmounting and checking",
                                "ejected": "Verified unmounted; safe to remove", "busy": "Card is busy; eject incomplete",
                                "auth-required": "Authorization required; eject incomplete",
                                "unavailable": "UDisks unavailable; eject incomplete"}.get(
                                    self.eject_status, "Eject failed; review required"),
                    canEject=bool(self.sd_phase == "prepared-offline" and not self.busy
                                  and self.eject_status == "idle" and self.eject_confirmed),
                    targetConfirmed=self.target_confirmed, firstbootConsent=self.firstboot_consent,
                    canPlan=bool(self.verified and admitted_sd_release(self.verified.get("release"), paired=bool(self.product_bundle))
                                 and ready and self._credential_hashes and not self.busy
                                 and not self.apply_claimed),
                    canApply=bool(self.verified and ready and self.sd_plan and self.target_confirmed
                                  and self.firstboot_consent and not self.busy and not self.apply_claimed))

    def sd_package_state(self):
        if not self.sd_plan:
            return ""
        reuse = self.sd_plan.get("snapshot", {}).get("inert_installer")
        from sd_install import FRESH_RELEASE
        if self.sd_plan.get('release') == FRESH_RELEASE:
            return "Fresh installation with the Wi-Fi recovery fixes. Setup stops if CloudStick is already installed."
        if isinstance(reuse, dict) and reuse.get("version") == SD_PI_PACKAGE["version"]:
            return ("Selected card: exact accepted core verified; all 157 product files and package records are preserved during card preparation. Native boot rechecks before reuse."
                    + (" After core commissioning, the matching account runtime will be installed natively as reviewed below." if self.product_bundle else ""))
        return "Selected card: candidate3 absent. Its exact staged package will be installed natively on Pi; installation is pending."

    def sd_write_inventory(self):
        if not self.sd_plan:
            return []
        writes = self.sd_plan.get("writes")
        if not isinstance(writes, dict):
            return []
        return (["Root: " + writes["package"],
                 "Root: " + writes["records"] + "/ — validated preferences, salted hashes and durable transaction records"]
                + ["Root: " + path for path in sorted(writes["bootstrap"])]
                + ["Root: " + writes[key] for key in ("bootstrap_admission", "firstboot_unit", "firstboot_enable_link")]
                + ["Boot: " + path for path in writes["boot"]]
                + (["Root: " + writes['helper_package'], "Root: " + writes['helper_admission'],
                    writes['helper_native_action'], "After boot: " + writes['helper_completion_receipt']]
                   if 'helper_package' in writes else []))

    def sd_plan_text(self):
        if not self.sd_plan:
            return ""
        plan = copy.deepcopy(self.sd_plan)
        # Review every binding/write; credential material stays private.
        plan.pop("credential_hashes", None)
        return json.dumps(plan, indent=2, sort_keys=True, ensure_ascii=True)

    @Slot()
    def dismissSdCredentials(self):
        if self.method == "sd-card" and not self.apply_claimed:
            self.invalidate_sd(clear_credentials=True)
            self.epoch += 1
            self.changed.emit()

    def invalidate_sd(self, clear_credentials=False):
        if self.apply_claimed:
            return
        self.sd_plan = None
        self.sd_summary, self.sd_pending = [], []
        self.target_confirmed = self.firstboot_consent = False
        self.sd_phase = "idle"
        if clear_credentials:
            self._credential_hashes = None
            self.clearSecrets.emit()

    @Slot(str)
    def setMethod(self, method):
        if self.closed or self.busy or self.apply_claimed or method not in ("sd-card", "pi-console"):
            return
        if self.method != method:
            self.invalidate()
            self.invalidate_sd(clear_credentials=True)
            self.method, self.step = method, 0
            if self.fields["filen_destination"] in ("/CloudStick-Backup", "/CloudStick-Test-Backup"):
                self.fields["filen_destination"] = "/CloudStick-Test-Backup" if method == "sd-card" else "/CloudStick-Backup"
            self.message = "Choose and verify a release. No device operation has started."
            self.changed.emit()

    @Slot(QObject)
    def guardWindow(self, window):
        self.guarded_window = window
        window.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.guarded_window and event.type() == QEvent.Close and (self.sd_phase == "applying" or self.eject_status == "ejecting"):
            event.ignore()
            self.message = "Preparation is still running. Keep Manager open and the card connected. Do not retry."
            self.changed.emit()
            return True
        return super().eventFilter(watched, event)

    @Slot()
    def scanCards(self):
        if self.closed or self.busy or self.apply_claimed or self.method != "sd-card":
            return
        self.invalidate_sd(clear_credentials=True)
        self.cards, self.target, self.inspection = [], None, None
        self.start("sd-discover", {})

    @Slot(str)
    def selectCard(self, identifier):
        if self.closed or self.busy or self.apply_claimed:
            return
        card = next((c for c in self.cards if c["id"] == identifier), None)
        if not card:
            return
        self.invalidate_sd(clear_credentials=True)
        self.epoch += 1
        if any(r["target_id"] == identifier for r in self.prior_records):
            self.target, self.inspection = None, None
            self.message = "This card matches a previous preparation. Choose a different card."
            self.changed.emit()
            return
        self.target, self.inspection = copy.deepcopy(card["target"]), None
        self.message = ("This card needs to finish Raspberry Pi OS setup first. Start it in your Pi with USB data disconnected. "
                        "After setup, shut down from the desktop and return the card here. Do not erase it."
                        if self.needs_first_start() else
                        "Card selected. Checking the card may ask for your laptop password. No write has started.")
        self.changed.emit()

    def needs_first_start(self):
        size = (self.target or {}).get('binding', {}).get('root', {}).get('partition', {}).get('size')
        return type(size) is int and size < 26 * 1024**3 + 256 * 1024**2

    @Slot()
    def inspectCard(self):
        if self.target and not self.busy and not self.closed and not self.apply_claimed and not self.needs_first_start():
            self.invalidate_sd()
            self.inspection = None
            self.start("sd-inspect", {"target": copy.deepcopy(self.target)})

    @Slot()
    def credentialsEdited(self):
        if self.closed or self.apply_claimed:
            return
        self._credential_hashes = None
        self.invalidate_sd()
        self.epoch += 1
        self.changed.emit()

    @Slot(str, str, str)
    def submitCredentials(self, username, password, maintenance_password):
        if self.closed or self.busy or self.apply_claimed:
            return
        self.credentialsEdited()
        try:
            if not password or password == maintenance_password:
                raise ValueError("Distinct passwords required")
            hashed = self.credential_hasher(username, password, maintenance_password)
            if not isinstance(hashed, dict) or set(hashed) != {"web", "maintenance"}:
                raise ValueError("Invalid credential hashes")
            self._credential_hashes = hashed
            self.message = "Fresh local credentials hashed for this session. Existing Pi login, SSH and Wi-Fi are preserved."
        except Exception:
            self.message = "Credentials unavailable. Use a valid fresh website username and two distinct valid passwords; the reviewed backend is required."
        finally:
            self.clearSecrets.emit()
        self.changed.emit()

    def sd_settings(self):
        settings = {k: self.fields[k] for k in DEFAULTS}
        settings.update(release_sha256=self.verified["sha256"], verification_method=(
            "publisher-signature" if self.mode == MODES[2] else "sha256"))
        if not settings["enable_filen"]:
            settings["filen_destination"] = ""
        return settings

    def bound_sd_settings(self):
        # Backend normalizes the existing InstallationPlan; label/capacity are UI
        # preferences, while capacity is fixed in the write inventory.
        return {k: v for k, v in self.sd_settings().items() if k not in ("device_label", "capacity_gib")}

    @Slot()
    def buildSdPlan(self):
        if not self.sd_state()["canPlan"]:
            return
        release = self.verified.get("release")
        if not valid_release(release):
            self.message = "Canonical release manifest required for SD preparation. Verify the updated signed/checksum package first."
            self.changed.emit()
            return
        self.invalidate_sd()
        request = dict(target=copy.deepcopy(self.target), settings=self.sd_settings(),
                   release=copy.deepcopy(release), artifact=self.verified["artifact"]["path"],
                   credential_hashes=copy.deepcopy(self._credential_hashes), first_boot_completion=True)
        if self.product_bundle:
            request['helper'] = dict(artifact=self.product_bundle['manager']['artifact']['path'],
                                     release=copy.deepcopy(self.product_bundle['product']['manager']))
        self.start('sd-plan', request)

    def adoptProduct(self, bundle):
        """Use only the controller's verified pair; root admission still decides writes."""
        if self.closed or self.busy or self.apply_claimed:
            return False
        try:
            import sys
            agent = str(ROOT / 'agent')
            if agent not in sys.path:
                sys.path.insert(0, agent)
            from product_release import validate_product
            validate_product(json.dumps(bundle['product']).encode())
            core = bundle['pi_core']
            for key, release in [('pi_core', bundle['product']['pi_core']['manifest']),
                                 ('manager', bundle['product']['manager'])]:
                value = bundle[key]
                if (value.get('status') != 'CHECKSUM_PACKAGE_STAGED' or value.get('checksum_verified') is not True
                        or value.get('release') != release or value.get('sha256') != release['sha256']
                        or value.get('artifact', {}).get('sha256') != release['sha256']):
                    raise ValueError('Unverified product component')
            if not admitted_sd_release(core['release']):
                raise ValueError('Unsupported Pi core')
        except (ValueError, RuntimeError, KeyError, TypeError):
            self.message = 'Compatible verified components are required. No card preparation started.'
            self.changed.emit()
            return False
        self.invalidate(release=True)
        self.product_bundle = copy.deepcopy(bundle)
        self.method = 'sd-card'
        self.verified = copy.deepcopy(core)
        self.mode = 'github-release'
        self.step = 0
        self.message = 'CloudStick ' + bundle['product']['version'] + ' is ready. Continue to choose your SD card.'
        self.changed.emit()
        return True

    @Slot(bool)
    def confirmSdTarget(self, approved):
        if self.sd_plan and not self.busy and not self.apply_claimed:
            self.target_confirmed = approved is True
            self.changed.emit()

    @Slot(bool)
    def consentFirstboot(self, approved):
        if self.sd_plan and not self.busy and not self.apply_claimed:
            self.firstboot_consent = approved is True
            self.changed.emit()

    @Slot(bool)
    def confirmEject(self, approved):
        if self.sd_phase == "prepared-offline" and not self.busy and self.eject_status == "idle":
            self.eject_confirmed = approved is True
            self.changed.emit()

    @Slot()
    def ejectCard(self):
        if self.closed or not self.sd_state()["canEject"]:
            return
        self.eject_status = "ejecting"
        self.start("sd-eject", copy.deepcopy(self.target))

    def retain_write_state(self, phase):
        # Serialize comparison and replacement across Manager windows. The first
        # claim still uses O_EXCL, including against older Manager versions.
        directory = self.write_record.parent
        directory.mkdir(parents=True, exist_ok=True)
        current = dict(schema=1, phase=phase, target_id=self.target["id"], plan_digest=self.apply_digest)
        value = (dict(schema=2, records=[*self.prior_records, current])
                 if self.prior_records else current)
        data = json.dumps(value).encode("ascii")
        expected = self.claim_bytes if self.claim_bytes is not None else self.prior_bytes
        if self.claim_bytes is None and phase != "outcome-unknown":
            raise OSError("Missing write claim")
        if self.prior_records:
            try:
                card_records(data)
            except ValueError as exc:
                raise OSError("Invalid additional card") from exc
        lock = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if expected is None:
                fd = os.open(self.write_record, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                temporary = None
            else:
                if card_record_bytes(self.write_record) != expected:
                    raise OSError("Card history changed")
                fd, temporary = tempfile.mkstemp(prefix=".sd-write-", dir=directory)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
                if temporary is not None:
                    os.replace(temporary, self.write_record)
                    temporary = None
                os.fsync(lock)
                if self.claim_bytes is None:
                    self.claim_bytes = data
            finally:
                if temporary is not None:
                    os.unlink(temporary)
        finally:
            os.close(lock)

    @Slot()
    def prepareSdCard(self):
        if not self.sd_state()["canApply"] or self.closed:
            return
        request = dict(plan=copy.deepcopy(self.sd_plan), approved=True,
                       confirm_target_id=self.target["id"], first_boot_completion=True)
        self.apply_claimed, self.sd_phase = True, "applying"
        self.apply_digest = self.sd_plan["digest"]
        self.apply_bootstrap_digest = self.sd_plan["product_digest"]
        self.apply_release = copy.deepcopy(self.sd_plan["release"])
        self._credential_hashes = None
        self.clearSecrets.emit()
        try:
            self.retain_write_state("outcome-unknown")
        except OSError:
            self.sd_phase = "review-required"
            self.message = "Cannot retain the write claim safely. No card write was started; obtain reviewed recovery guidance before continuing."
            self.changed.emit()
            return
        self.start("sd-apply", request)

    def accept_sd(self, action, value):
        if action == "sd-apply":
            # Once dispatched this controller cannot retry, regardless of exit/status.
            self.sd_receipt = copy.deepcopy(value.get("receipt", {})) if isinstance(value, dict) else {}
            status = value.get("status") if isinstance(value, dict) else None
            self.sd_plan = None
            if status == "SD_HELPER_MISSING":
                self.sd_phase = "review-required"
                self.message = "Install the reviewed updated Manager package before real card use. The fixed root-owned installed helper is missing or unsafe. No source-tree fallback is permitted."
            elif (status == "SD_OFFLINE_PREPARED" and isinstance(value.get("receipt"), dict)
                  and type(value["receipt"].get("schema")) is int and value["receipt"]["schema"] == 2
                  and value.get("phase") == "prepared-offline"
                  and value["receipt"].get("phase") == "prepared-offline"
                  and value.get("installation_performed") is False
                  and value["receipt"].get("product_digest") == getattr(self, "apply_bootstrap_digest", None)
                  and hex_digest(value["receipt"].get("product_digest"))
                  and value["receipt"].get("release") == getattr(self, "apply_release", None)
                  and admitted_sd_release(value["receipt"].get("release"))
                  and value["receipt"].get("plan_digest") == getattr(self, "apply_digest", None)
                  and value["receipt"].get("target_id") == (self.target or {}).get("id")
                  and value["receipt"].get("offline_prepared") is True
                  and value["receipt"].get("boot_verified") is False
                  and value["receipt"].get("commissioned") is False
                  and value["receipt"].get("account_cloud_pending") is True
                  and isinstance(value.get("completed"), list)
                  and value["completed"] and all(isinstance(item, str) for item in value["completed"])
                  and isinstance(value.get("pending"), list) and value["pending"]
                  and all(isinstance(item, str) for item in value["pending"])):
                self.sd_phase = "prepared-offline"
                self.sd_summary, self.sd_pending = value["completed"], value["pending"]
                self.message = "Card prepared; installation pending on Pi. Safely eject the card, manually reinsert it into the powered-off test Pi, detach USB data, then boot. Account, cloud transfer and Funnel are unverified and require separate actions. Current Pi health is unknown."
            else:
                self.sd_phase = "review-required" if status == "SD_REVIEW_REQUIRED" else "outcome-unknown"
                self.message = "Administrator preparation did not establish success: authentication may have been refused or cancelled, or the outcome requires review or is unknown. Do not retry or remove the card while a writer may be active. Preserve the receipt and obtain reviewed recovery guidance. No running-system or cloud success is established."
            try:
                if self.apply_claimed:
                    self.retain_write_state(self.sd_phase)
                    if self.sd_phase == "prepared-offline":
                        self.restore_pairing(self.apply_digest, value.get("pairing", ""), value.get("network_hint", ""))
            except (OSError, AttributeError):
                self.sd_phase = "outcome-unknown"
                self.message = "Cannot retain the final write state. Do not retry or eject here. Preserve existing evidence and obtain reviewed recovery guidance."
            return
        if action in ("sd-inspect", "sd-plan") and (
                not isinstance(value, dict) or value.get("status") in ("SD_HELPER_MISSING", "SD_OUTCOME_UNKNOWN")):
            if action == "sd-inspect":
                self.inspection = None
            self.sd_plan = None
            self.target_confirmed = self.firstboot_consent = False
            if isinstance(value, dict) and value.get("status") == "SD_HELPER_MISSING":
                self.message = "Administrator access unavailable: install the reviewed updated Manager package. The fixed root-owned installed helper is missing or unsafe. Inspection/planning is incomplete."
            else:
                self.message = "Administrator inspection/planning incomplete. Authentication may have been refused or cancelled, or the protected check failed. No inspected card or prepared plan is established by this operation."
            return
        if not isinstance(value, dict):
            self.message = "Card operation unavailable. No automatic retry; no installation was performed."
            return
        if action == "sd-discover":
            cards = value.get("cards")
            if (value.get("status") == "SD_CARDS_LISTED" and isinstance(cards, list)
                    and len(cards) <= 64 and all(isinstance(c, dict)
                        and isinstance(c.get("id"), str) and c["id"]
                        and isinstance(c.get("label"), str) and 0 < len(c["label"]) <= 512
                        and isinstance(c.get("target"), dict) and c["target"].get("id") == c["id"]
                        for c in cards) and len({c["id"] for c in cards}) == len(cards)):
                self.cards = copy.deepcopy(cards)
                for card in self.cards:
                    disk = card["target"].get("binding", {}).get("disk", {})
                    size = disk.get("size")
                    if type(size) is int and size > 0:
                        card["label"] += f" · {size / 1024**3:.1f} GiB"
                    identifier = disk.get("model") or disk.get("serial") or disk.get("wwn")
                    if isinstance(identifier, str):
                        card["label"] += " · " + identifier[:128]
                self.message = "Select one card by model/capacity/identifier, then inspect it." if cards else "No ready card found. In Files, open both volumes of the new card, then choose Find SD cards. Nothing was written."
            else:
                self.message = "Card metadata invalid or unavailable. Nothing was written."
        elif action == "sd-inspect":
            checks = value.get("checks")
            valid = (value.get("target") == self.target and isinstance(checks, list) and checks
                     and all(isinstance(c, dict) and isinstance(c.get("name"), str)
                             and type(c.get("ok")) is bool and isinstance(c.get("detail"), str) for c in checks)
                     and isinstance(value.get("missing_packages"), list))
            if (valid and value.get("status") == "SD_TARGET_READY"
                    and all(c["ok"] for c in checks)):
                self.inspection = copy.deepcopy(value)
                self.message = "Selected test card checks passed. Configure preferences and local credentials, then prepare a bound plan."
            else:
                self.inspection = dict(status="SD_TARGET_BLOCKED", checks=checks if valid else [],
                                       missing_packages=value.get("missing_packages", []) if valid else [])
                self.message = "Selected card blocked, changed, or missing dependencies. Review checks; do not bypass them."
        elif action == "sd-plan":
            plan = value.get("plan")
            if (self.prior_records and isinstance(plan, dict) and isinstance(plan.get("snapshot"), dict)
                    and plan["snapshot"].get("inert_installer") is not None):
                self.message = "This card already contains CloudStick software. Choose a fresh card with Raspberry Pi OS."
                return
            if (value.get("status") == "SD_PLAN_READY" and isinstance(plan, dict)
                    and type(plan.get("schema")) is int and plan["schema"] in (2, 3)
                    and ((plan['schema'] == 2 and not self.product_bundle)
                         or (plan['schema'] == 3 and self.product_bundle
                             and isinstance(plan.get('helper'), dict)
                             and set(plan['helper']) == {'artifact', 'release', 'admission_sha256'}
                             and plan['helper']['artifact'] == self.product_bundle['manager']['artifact']['path']
                             and plan['helper']['release'] == self.product_bundle['product']['manager']
                             and hex_digest(plan['helper']['admission_sha256'])))
                    and admitted_sd_release(plan.get("release"))
                    and isinstance(plan.get("snapshot"), dict) and "inert_installer" in plan["snapshot"]
                    and (plan["release"]["version"] == SD_PI_PACKAGE["version"]
                         or (plan["schema"] == 3 and plan["snapshot"]["inert_installer"] is None))
                    and plan.get("target") == self.target and plan.get("settings") == self.bound_sd_settings()
                    and plan.get("release") == self.verified.get("release")
                    and plan.get("credential_hashes") == self._credential_hashes
                    and plan.get("first_boot_completion") is True
                    and hex_digest(plan.get("digest"))
                    and plan["digest"] == hashlib.sha256(json.dumps(
                        {k: v for k, v in plan.items() if k != "digest"}, sort_keys=True,
                        separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")).hexdigest()
                    and valid_sd_writes(plan)
                    and isinstance(value.get("summary"), list) and value["summary"]
                    and all(isinstance(item, str) for item in value["summary"])
                    and value.get("pending") == plan["writes"]["native_pending"]):
                self.sd_plan = copy.deepcopy(plan)
                self.sd_summary, self.sd_pending = value["summary"], value["pending"]
                self.sd_phase = "review"
                self.message = "Review the exact backend target and write plan below. Confirm this test card for staging only and separately consent to one-use native Pi installation."
            else:
                self.message = "Plan unavailable or mismatched. Preparation remains disabled."

    @Slot()
    def close(self):
        if self.sd_phase == "applying" or self.eject_status == "ejecting":
            return
        self._credential_hashes = None
        self.clearSecrets.emit()
        self.sd_plan = None
        self.closed = True
        self.epoch += 1
        self.timer.stop()

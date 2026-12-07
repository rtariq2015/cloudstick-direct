import hashlib
import hmac
import json
import os
import re
import secrets
import select
import socket
import stat
import subprocess
import threading
import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

AUTH = json.loads(Path(
    "/opt/cloudstick-maintenance/auth.json"
).read_text())

STATE = Path("/run/cloudstick-maintenance-state")

ALLOWED = {
    "refresh": "cloudstick-direct-refresh.timer",
    "website": "cloudstick-direct-ui.service",

}

START_ALLOWED = {
    "clock": "cloudstick-clock.service",
    "guardian": "cloudstick-guardian.service"
}

state_lock = threading.RLock()
active_job = None

# Preferences only: no provider, timer, source path or upload dispatch.
CLOUD_BACKUP = Path("/var/lib/cloudstick-maintenance/cloud-backup.json")
CLOUD_BACKUP_LIMIT = 2048


def cloud_backup_preferences(value):
    fields = {"destination_alias", "destination_folder", "timezone", "daily_time",
              "schedule_requested"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Invalid preferences")
    alias, folder, zone, daily = (value[k] for k in (
        "destination_alias", "destination_folder", "timezone", "daily_time"))
    if not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", alias):
        raise ValueError("Invalid destination alias")
    if (not isinstance(folder, str) or not 1 <= len(folder) <= 128
            or len(folder.split("/")) > 4
            or any(part in (".", "..") or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}", part) for part in folder.split("/"))):
        raise ValueError("Invalid destination folder")
    if (not isinstance(zone, str) or len(zone) > 64
            or not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+){0,2}", zone)
            or (zone != "UTC" and "/" not in zone)):
        raise ValueError("Select an IANA timezone")
    try:
        ZoneInfo(zone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Unknown IANA timezone") from exc
    if not isinstance(daily, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", daily):
        raise ValueError("Select a daily HH:MM time")
    if type(value["schedule_requested"]) is not bool:
        raise ValueError("Invalid schedule preference")
    return {k: value[k] for k in sorted(fields)}


def cloud_backup_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def cloud_backup_metadata(info, directory=False):
    expected_mode = 0o700 if directory else 0o600
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if (not expected_type(info.st_mode) or stat.S_IMODE(info.st_mode) != expected_mode
            or info.st_uid != os.geteuid() or info.st_gid != os.getegid()
            or (not directory and (info.st_nlink != 1 or info.st_size > CLOUD_BACKUP_LIMIT))):
        raise ValueError("Unsafe settings metadata")


def cloud_backup_read(directory):
    try:
        expected = os.stat(CLOUD_BACKUP.name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None
    cloud_backup_metadata(expected)
    fd = os.open(CLOUD_BACKUP.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                 dir_fd=directory)
    try:
        before = os.fstat(fd)
        cloud_backup_metadata(before)
        if (before.st_dev, before.st_ino) != (expected.st_dev, expected.st_ino):
            raise ValueError("Settings changed before read")
        raw = os.read(fd, CLOUD_BACKUP_LIMIT + 1)
        after = os.fstat(fd)
        if len(raw) > CLOUD_BACKUP_LIMIT or any(
                getattr(after, field) != getattr(before, field) for field in (
                    "st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
                    "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise ValueError("Settings changed during read")
        value = json.loads(raw, object_pairs_hook=cloud_backup_object)
        if (not isinstance(value, dict) or set(value) != {"schema_version", "revision", "preferences"}
                or type(value["schema_version"]) is not int or value["schema_version"] != 1
                or type(value["revision"]) is not int or not 1 <= value["revision"] <= 2147483647):
            raise ValueError("Invalid stored settings")
        value["preferences"] = cloud_backup_preferences(value["preferences"])
        return value
    finally:
        os.close(fd)


def cloud_backup_status(value):
    return {"configured": value is not None,
            "revision": value["revision"] if value else 0,
            "preferences": value["preferences"] if value else None,
            "readiness": {"destination_connected": False, "source_admission": "unqualified",
                          "scheduler_installed": False, "scheduler_active": False,
                          "uploads_enabled": False, "last_verified_upload": None,
                          "verified_file_count": None},
            "copy_policy": "same-path incremental copy; retain destination-only files",
            "previous_versions": "native per-job history proposed; not activated"}


def cloud_backup_request(data):
    save = data["action"] == "cloud-backup-save"
    fields = {"action", "session", "preferences", "expected_revision"} if save else {"action", "session"}
    if set(data) != fields:
        return 400, {"message": "Unrecognized settings fields"}, None
    try:
        if save:
            preferences = cloud_backup_preferences(data["preferences"])
            revision = data["expected_revision"]
            if type(revision) is not int or not 0 <= revision < 2147483647:
                raise ValueError("Invalid expected revision")
    except ValueError as exc:
        return 400, {"message": str(exc)}, None
    # Fixed unit identity and trusted root-managed /var/lib ancestors; one service
    # process plus state_lock serializes cooperating writers, not hostile root.
    with state_lock:
        directory = None
        temporary = None
        try:
            directory = os.open(CLOUD_BACKUP.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            cloud_backup_metadata(os.fstat(directory), directory=True)
            current = cloud_backup_read(directory)
            if save:
                if revision != (current["revision"] if current else 0):
                    return 409, {"message": "Preferences changed; reload before saving"}, None
                value = {"schema_version": 1, "revision": revision + 1, "preferences": preferences}
                raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
                if len(raw) > CLOUD_BACKUP_LIMIT:
                    raise ValueError("Settings too large")
                candidate = ".cloud-backup-" + secrets.token_hex(16)
                fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=directory)
                temporary = candidate
                try:
                    os.fchmod(fd, 0o600)
                    with os.fdopen(fd, "wb", closefd=False) as target:
                        target.write(raw)
                        target.flush()
                        os.fsync(fd)
                    cloud_backup_metadata(os.fstat(fd))
                finally:
                    os.close(fd)
                os.replace(temporary, CLOUD_BACKUP.name, src_dir_fd=directory, dst_dir_fd=directory)
                temporary = None
                os.fsync(directory)
                current = value
            result = cloud_backup_status(current)
            result["message"] = ("Preferences saved; automatic uploads not activated" if save
                                 else "Preferences only; uploads disabled")
            return 200, result, None
        except (OSError, ValueError, RecursionError):
            # A failed directory fsync can follow replacement: never claim save
            # success or blindly replay; reload/reconcile the current revision.
            return 503, {"message": "Settings state unavailable; reload before retrying"}, None
        finally:
            if temporary is not None and directory is not None:
                try:
                    os.unlink(temporary, dir_fd=directory)
                except OSError:
                    pass
            if directory is not None:
                os.close(directory)

def read_state(name, default):
    with state_lock:
        return _read_state(name, default)

def _read_state(name, default):
    try:
        return json.loads((STATE / name).read_text())
    except (OSError, ValueError):
        return default

def save_state(name, data):
    with state_lock:
        tmp = STATE / (name + ".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(STATE / name)

def authorized(password):
    now = time.monotonic()
    failures = read_state("failures.json", [])
    failures = [t for t in failures if 0 <= now-t < 60]

    if len(failures) >= 5:
        return False

    if not isinstance(password, str) or len(password) > 256:
        return False

    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(),
        bytes.fromhex(AUTH["salt"]), 250000
    ).hex()

    valid = hmac.compare_digest(digest, AUTH["hash"])

    if not valid:
        failures.append(now)
        save_state("failures.json", failures)
        time.sleep(1)

    return valid


# CLOUDSTICK_V43
SESSION_SECONDS = 300

def valid_session(token, touch=True):
    if not isinstance(token, str) or len(token) != 64:
        return False

    session = read_state("session.json", {})
    now = time.monotonic()

    if session.get("expires", 0) <= now:
        return False

    digest = hashlib.sha256(token.encode()).hexdigest()

    if not hmac.compare_digest(
        digest, session.get("hash", "")
    ):
        return False

    if touch:
        session["expires"] = now + SESSION_SECONDS
        save_state("session.json", session)

    return True

def request(data):

    action = data.get("action")

    if action == "unlock":
        if not authorized(data.get("password")):
            return 403, {
                "message": "Incorrect password or temporarily limited"
            }, None

        token = secrets.token_hex(32)

        save_state("session.json", {
            "hash": hashlib.sha256(token.encode()).hexdigest(),
            "expires": time.monotonic() + SESSION_SECONDS
        })

        save_state("failures.json", [])

        return 200, {
            "message": "Maintenance unlocked",
            "session": token,
            "expiresIn": SESSION_SECONDS
        }, None

    if action == "lock":
        if valid_session(data.get("session"), touch=False):
            save_state("session.json", {})

        return 200, {
            "message": "Maintenance locked"
        }, None

    if not valid_session(
        data.get("session"),
        touch=(action in ("restart", "start"))
    ):
        return 401, {
            "message": "Maintenance locked or session expired"
        }, None



    if action in ("cloud-backup-settings", "cloud-backup-status", "cloud-backup-save"):
        return cloud_backup_request(data)

    if action == "support":
        return 200, {"authorized": True}, None

    if action == "status":
        job = read_state("job.json", {})
        token = data.get("job", "")

        if not isinstance(token, str) or not token:
            return 404, {"message": "Job not found"}, None

        if not hmac.compare_digest(token, job.get("id", "")):
            return 404, {"message": "Job not found"}, None

        return 200, job, None

    allowed = (
        ALLOWED if action == "restart"
        else START_ALLOWED if action == "start"
        else {}
    )

    if data.get("service") not in allowed:
        return 400, {"message": "Action not allowed"}, None


    if active_job is not None and active_job.is_alive():
        return 429, {"message": "A maintenance repair is still running"}, None

    now = time.monotonic()
    previous = read_state("job.json", {})

    if now - previous.get("created", -1000) < 30:
        return 429, {
            "message": "Please allow 30 seconds between repairs"
        }, None

    job = {
        "id": secrets.token_hex(24),
        "unit": allowed[data["service"]],
        "verb": action,
        "created": now,
        "state": "pending",
        "message": "Maintenance request accepted"
    }

    save_state("job.json", job)
    return 202, job, job

def repair(job):
    time.sleep(2)
    try:
        r = subprocess.run(
            ["/usr/bin/systemctl", "--no-pager",
             "--no-ask-password", job.get("verb", "restart"), job["unit"]],
            capture_output=True, timeout=70
        )

        check = subprocess.run(
            ["/usr/bin/systemctl", "is-active", job["unit"]],
            capture_output=True, text=True, timeout=5
        )

        if job.get("verb") == "start" and r.returncode == 0:
            job["state"] = "success"
            job["message"] = (
                "Command completed. Run diagnostics "
                "to verify the result."
            )
        elif r.returncode == 0 and check.returncode == 0:
            job["state"] = "success"
            job["message"] = (
                "Restart completed. Service is active. "
                "Run diagnostics to verify functionality."
            )
        else:
            job["state"] = "failed"
            job["message"] = (
                "Recovery not verified. Check through SSH."
            )

    except (OSError, subprocess.TimeoutExpired):
        job["state"] = "failed"
        job["message"] = "Restart timed out or failed."


    print(
        "Maintenance result:",
        job["unit"], job.get("verb", "restart"),
        job["state"], flush=True
    )
    save_state("job.json", job)

def run_repair(job):
    try:
        repair(job)
    except Exception:
        # Unexpected worker failures must not leave accepted intent pending.
        job["state"] = "failed"
        job["message"] = "Maintenance worker failed. Check through SSH."
        save_state("job.json", job)

listener = socket.socket(fileno=3)

try:

    while True:
        if not select.select([listener], [], [], 30)[0]:
            if active_job is not None and active_job.is_alive():
                continue
            break
        conn, _ = listener.accept()
        job = None

        try:
            with conn:
                conn.settimeout(5)
                with conn.makefile("rb") as source:
                    raw = source.readline(4097)

                if len(raw) > 4096:
                    continue

                data = json.loads(raw)
                code, result, job = request(data)

                conn.sendall(json.dumps({
                    "code": code,
                    "result": result
                }).encode() + b"\n")

        except (OSError, ValueError, TypeError, AttributeError):
            # A persisted job remains accepted even if response delivery/close fails.
            pass

        if job is not None:
            try:
                active_job = threading.Thread(target=run_repair, args=(dict(job),),
                                              daemon=False)
                active_job.start()
            except Exception:
                job["state"] = "failed"
                job["message"] = "Maintenance worker could not start."
                save_state("job.json", job)
finally:
    if active_job is not None and active_job.ident is not None:
        active_job.join()

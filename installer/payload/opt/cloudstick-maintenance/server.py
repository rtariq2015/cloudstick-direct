import hashlib
import hmac
import json
import secrets
import socket
import select
import subprocess
import time
import threading
from pathlib import Path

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

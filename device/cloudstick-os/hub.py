"""Single-user, loopback-only lab. No remote hosts, accounts or shell commands."""
import json
import os
import re
import secrets
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
SLOTS = ("north", "south")
KEY = secrets.token_urlsafe(24)
REGISTRY = BASE / "devices.json"


def nodes():
    if not REGISTRY.exists():
        return {"north": "Studio Pi"}
    return json.loads(REGISTRY.read_text())


def snapshot(slot):
    try:
        status = json.loads((BASE / (slot + ".json")).read_text())
    except FileNotFoundError:
        return {"state": "off", "metrics": None}
    age = time.time() - status["at"]
    limit = 300 if status["state"] == "starting" else 20
    if status["state"] not in ("off", "interrupted") and not 0 <= age < limit:
        result = subprocess.run(["/usr/bin/systemctl", "--user", "is-active", "--quiet",
                                 "cloudstick-lab-" + slot], check=False, timeout=3)
        state = "interrupted" if result.returncode in (3, 4) else "stale"
        return {"state": state, "metrics": None}
    return status


def start(slot):
    if slot not in SLOTS or snapshot(slot)["state"] not in ("off", "interrupted"):
        raise ValueError("This Pi is already running or waiting for a reading.")
    subprocess.run(["/usr/bin/systemd-run", "--user", "--collect", "--quiet",
                    "--unit=cloudstick-lab-" + slot, "--working-directory=" + str(BASE),
                    "--property=UMask=0077", "/usr/bin/python3", "-IB", str(BASE / "run_guest.py"), slot],
                   check=True, timeout=10)


def act(data):
    registry = nodes()
    action = data.get("action")
    slot = data.get("slot")
    if slot not in SLOTS or (action != "add" and slot not in registry):
        raise ValueError("Choose a lab device.")
    if action == "start":
        start(slot)
        return
    if action == "stop":
        if snapshot(slot)["state"] != "online":
            raise ValueError("Wait for the Pi to finish starting.")
        (BASE / (slot + ".stop")).touch()
        return
    if action == "remove" and slot == "south":
        if snapshot(slot)["state"] != "off":
            raise ValueError("Shut down the virtual Pi first.")
        del registry[slot]
    elif action in ("rename", "add"):
        label = data.get("name", "")
        if not isinstance(label, str) or not re.fullmatch(r"[\w][\w .-]{0,29}", label.strip()):
            raise ValueError("Use 1–30 letters, numbers, spaces, underscores or hyphens.")
        if action == "add" and slot in registry:
            raise ValueError("Already added.")
        if any(label.strip().casefold() == v.casefold() for k, v in registry.items() if k != slot):
            raise ValueError("Choose a different name for this Pi.")
        registry[slot] = label.strip()
    else:
        raise ValueError("Unknown action.")
    temp = REGISTRY.with_suffix(".tmp")
    temp.write_text(json.dumps(registry))
    temp.replace(REGISTRY)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, status=200):
        page = isinstance(obj, bytes)
        raw = obj if page else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if page else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self, write=False):
        if self.headers.get("Host") != self.server.address:
            return self.reply({}, 403)
        if self.path == "/" and not write:
            return self.reply((BASE / "index.html").read_bytes())
        if self.path != "/devices" or self.headers.get("X-Lab-Key") != KEY:
            return self.reply({}, 403)
        if write:
            if self.headers.get("Origin") != "http://" + self.server.address:
                return self.reply({}, 403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 512:
                    raise ValueError("Invalid request.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    return self.reply({"error": "Invalid request."}, 400)
                act(data)
            except ValueError as exc:
                return self.reply({"error": str(exc)}, 400)
            except (OSError, subprocess.SubprocessError):
                return self.reply({"error": "Could not complete that action. Check the lab."}, 409)
        return self.reply({slot: dict(name=name, **snapshot(slot)) for slot, name in nodes().items()})

    def do_GET(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request(True)


class LocalServer(HTTPServer):
    def get_request(self):
        stream, client = super().get_request()
        stream.settimeout(3)
        return stream, client


if __name__ == "__main__":
    os.umask(0o077)
    with LocalServer(("127.0.0.1", 0), Handler) as server:
        server.address = "127.0.0.1:" + str(server.server_port)
        url = "http://" + server.address + "/"
        # The random per-launch key stays in the URL fragment, never in HTTP logs.
        (BASE / "address").write_text(url + "#" + KEY)
        server.serve_forever()

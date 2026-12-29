"""Loopback display for the first-boot lab, never a public web endpoint."""
import json
import os
import re
import secrets
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
KEY = secrets.token_urlsafe(32)
STATE = BASE / "current.json"
REQUEST = BASE / "request.json"
UNIT = "cloudstick-setup-guest"
OPTIONS = {"begin": [""], "network": ["guest","studio","offline"], "accept":["demo-terms"],
           "plan":["later","private","backup","both"], "edit":[""], "defer":[""], "finish":[""], "back":[""], "repeat":["repeat-demo"]}


def read():
    try:
        data = json.loads(STATE.read_text())
    except FileNotFoundError:
        return {"status":"off"}
    ttl = 360 if data.get("status") == "starting" else 18
    if "setup" in data and (BASE / "shutdown").exists():
        return {"status":"stopping"}
    if time.time() - data["ts"] > ttl and data.get("status") not in ("off", "interrupted"):
        return {"status":"unavailable"}
    if "setup" in data:
        data["boot"] = data["boot"][:8]
        data["guest"].pop("id", None)
    return data


def send(data):
    state = read()
    if not isinstance(data, dict) or set(data) != {"action","value","revision"}:
        raise ValueError
    action, value, revision = data["action"], data["value"], data["revision"]
    if not isinstance(action, str) or not isinstance(value, str) or type(revision) is not int:
        raise ValueError
    if action == "start" and state.get("status") in ("off","interrupted","unavailable"):
        subprocess.run(["/usr/bin/systemd-run", "--user", "--quiet", "--collect",
                        "--unit=" + UNIT, "--working-directory=" + str(BASE),
                        "--property=UMask=0077", "/usr/bin/python3", "-IB", str(BASE / "relay.py")],
                       timeout=8, check=True)
        return {"status":"starting"}
    if action == "stop" and ("setup" in state or "error" in state):
        (BASE / "shutdown").touch()
        return {"status":"stopping"}
    if revision != state.get("setup", {}).get("revision") or REQUEST.exists():
        raise ValueError
    if action == "name":
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,29}", value):
            raise ValueError
    elif value not in OPTIONS.get(action, ()):
        raise ValueError
    tmp = REQUEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(REQUEST)
    for _ in range(100):
        time.sleep(0.07)
        state = read()
        if "error" in state or state.get("setup", {}).get("revision") != revision:
            return state
    raise TimeoutError


class Display(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, code=200):
        html = isinstance(data, bytes)
        content = data if html else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", ("text/html" if html else "application/json")+"; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; frame-ancestors 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.headers.get("Host") != self.server.address:
            return self.reply({},403)
        if self.path == "/":
            return self.reply((BASE / "welcome.html").read_bytes())
        if self.path != "/state" or self.headers.get("X-Setup-Key") != KEY:
            return self.reply({},403)
        return self.reply(read())

    def do_POST(self):
        if (self.headers.get("Host") != self.server.address or self.path != "/state"
                or self.headers.get("Origin") != "http://" + self.server.address
                or self.headers.get("X-Setup-Key") != KEY):
            return self.reply({},403)
        try:
            length = int(self.headers.get("Content-Length",0))
            if not 0 < length <= 256:
                raise ValueError
            data = send(json.loads(self.rfile.read(length)))
        except ValueError:
            return self.reply({"error":"Check your choice or reload to resume."},409)
        except (OSError, subprocess.SubprocessError):
            return self.reply({"error":"No response yet. Reload to check progress."},503)
        self.reply(data)


class Local(HTTPServer):
    def get_request(self):
        client, address = super().get_request()
        client.settimeout(4)
        return client, address


if __name__ == "__main__":
    os.umask(0o077)
    with Local(("127.0.0.1", 0), Display) as server:
        server.address = "127.0.0.1:" + str(server.server_port)
        (BASE / "address").write_text("http://" + server.address + "/#" + KEY)
        server.serve_forever()

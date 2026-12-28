"""Short-lived browser access to just the paired Pi's password-protected site.

OpenSSH owns browser traffic, including credentials. Manager makes a single
unauthenticated request before offering the temporary, computer-only URL.
"""
import os
import selectors
import socket
import subprocess  # nosec B404
import threading
import time

from device_integration import LOCAL_ERRORS, SessionRoute
from device_registry import fingerprint, inspect_pinned
from ssh_auth import KEY, PASSWORD, kill_group, password_environment, probe_arguments
from ssh_connection import ConnectionBlocked

# A fixed readiness line follows successful authentication and listener bind.
# EOF on Manager's private stdin pipe ends the command. No browser data or user
# input goes to the command. The Pi also caps its lifetime.
READY = b"CloudStick-web\n"
HOLD = r"/usr/bin/printf 'CloudStick-web\n' && /usr/bin/timeout 3600 /usr/bin/cat"
CHALLENGE = b'basic realm="cloudstick", charset="utf-8"'
LOOPBACK = "127.0.0.1"


def website_arguments(device, known_hosts, password, port):
    if known_hosts is None or type(port) is not int or not 1024 <= port <= 65535:
        raise ConnectionBlocked("Invalid browser session")
    args = probe_arguments(device, known_hosts, password)
    # The general probe, files and terminal clients retain their no-forward rule.
    # This dedicated invocation permits exactly one fixed destination, with no
    # user configuration, other listeners, proxies, PTY or maintenance access.
    pos = args.index("ClearAllForwardings=yes")
    if args[pos - 1] != "-o":
        raise ConnectionBlocked("Unexpected SSH options")
    args[pos - 1:pos + 1] = [
        "-L", f"{LOOPBACK}:{port}:{LOOPBACK}:8091",
        "-o", "ExitOnForwardFailure=yes", "-o", "GatewayPorts=no",
        "-o", "Tunnel=no", "-o", "PermitLocalCommand=no",
        "-o", "ProxyCommand=none", "-o", "ProxyJump=none",
        "-o", "IdentityFile=none", "-o", "EscapeChar=none",
    ]
    return [*args, HOLD]


def password_challenge(port):
    # No browser, cookie jar, proxies, redirects, downloads or login attempts.
    end = time.monotonic() + 5
    with socket.create_connection((LOOPBACK, port), timeout=2) as conn:
        conn.sendall(b"GET / HTTP/1.0\r\nHost: 127.0.0.1:8091\r\nConnection: close\r\n\r\n")
        data = bytearray()
        while b"\r\n\r\n" not in data:
            left = end - time.monotonic()
            if left <= 0 or len(data) >= 8192:
                return False
            conn.settimeout(left)
            chunk = conn.recv(8192 - len(data))
            if not chunk:
                return False
            data.extend(chunk)
    lines = bytes(data).split(b"\r\n\r\n", 1)[0].split(b"\r\n")
    if lines[0].split()[:2] not in ([b"HTTP/1.0", b"401"], [b"HTTP/1.1", b"401"]):
        return False
    challenges = []
    for line in lines[1:]:
        name, sep, value = line.partition(b":")
        if not sep or name.strip() != name or name.lower() == b"location":
            return False
        if name.lower() == b"www-authenticate":
            challenges.append(value.strip().lower())
    return challenges == [CHALLENGE]


class LocalWebsite:
    def __init__(self, routes, context, auth, theme, resolver):
        self.route = SessionRoute(routes, context[0], context[1], auth, theme)
        if self.route.context != context or auth not in (KEY, PASSWORD):
            raise ConnectionBlocked("Device changed")
        self.theme = theme
        self.resolver = resolver
        self.stop = threading.Event()
        self.finished = threading.Event()
        self.ready = threading.Event()
        self.port = None
        self.process = None
        self.deadline = 0
        self.result = "Cannot connect. Check the Pi is on and try Check connection."
        self.via = ""

    def close(self):
        self.stop.set()
        self.route.cancel()

    def alive(self):
        return (self.ready.is_set() and not self.stop.is_set() and self.port is not None
                and time.monotonic() < self.deadline and self.process.poll() is None)

    def address(self):
        return f"http://{LOOPBACK}:{self.port}/" if self.alive() else ""

    def start(self):
        # Called by the existing UI job slot. One owner reaps the process even
        # if selection changes before the job result can be delivered.
        threading.Thread(target=self._run, name="cloudstick-website", daemon=False).start()
        if not self.ready.wait(180):
            self.close()
        return {"ready": self.alive()}

    def _run(self):
        try:
            agent = None
            if self.route.auth == KEY:
                self.result = "Sign-in key unavailable. Choose Pi password to sign in."
                agent = self.resolver() if self.resolver else None
                if not agent or not isinstance(agent[0], str) or not agent[0].startswith('/'):
                    return
            self.result = "Cannot connect. Check the Pi is on and use Check connection."
            if self.stop.is_set():
                return
            self.via = self.route.resolve(agent)
            if self.stop.is_set() or not self.route.current():
                return
            name, mode, pin = self.route.context[:3]
            device = dict(self.route.routes.candidates(name, mode))[self.via]
            key = self.route.routes.registry.get(name)["public_key"]
            if fingerprint(key) != pin or not self.route.current():
                return
            env = password_environment(self.theme) if self.route.auth == PASSWORD else {
                "SSH_AUTH_SOCK": agent[0], "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"}
            if self.route.auth == PASSWORD:
                env.update(CLOUDSTICK_ASKPASS_PURPOSE="website", CLOUDSTICK_ASKPASS_DEVICE=name)
            elif agent != self.resolver():
                self.result = "Your sign-in key changed. Check the connection again."
                return
            inspect_pinned(device, key, lambda device, known_hosts: self._serve(device, known_hosts, env))
        except LOCAL_ERRORS + (RuntimeError, LookupError, TypeError, subprocess.SubprocessError):
            self.result = "Could not open the website. Check the connection and website settings."
        finally:
            self.stop.set()
            self.ready.set()
            self.route.cancel()
            self.finished.set()

    def _serve(self, device, known_hosts, env):
        with socket.socket() as slot:
            slot.bind((LOOPBACK, 0))
            port = slot.getsockname()[1]
        args = website_arguments(device, known_hosts, self.route.password, port)
        if self.stop.is_set() or not self.route.current():
            return
        with subprocess.Popen(  # nosec B603
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True, env=env, shell=False,
        ) as process:
            self.process = process
            try:
                if not self._bound(process) or self.stop.is_set():
                    return
                self.result = "Could not confirm the password screen. Check the website settings."
                if not password_challenge(port) or not self.route.current() or process.poll() is not None:
                    return
                self.deadline = time.monotonic() + 3540
                self.port = port
                self.result = "Website closed. Open it again to reconnect."
                self.ready.set()
                while self.alive() and not self.stop.wait(1):
                    if not self.route.current():
                        break
            finally:
                self.stop.set()
                # Also close an outstanding password dialog if ssh exited first.
                kill_group(process)

    def _bound(self, process):
        deadline = time.monotonic() + 80
        line = b""
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while not self.stop.is_set() and time.monotonic() < deadline:
                if not selector.select(timeout=0.1):
                    continue
                chunk = os.read(process.stdout.fileno(), 64)
                if not chunk or not READY.startswith(line + chunk):
                    return False
                line += chunk
                if line == READY:
                    return process.poll() is None
        return False

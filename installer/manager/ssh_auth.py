"""Explicit password presentation for fixed read-only probes, never a password store.

OpenSSH owns authentication and sends ASKPASS stdout directly to its own pipe.
Each ssh and its helper share an owned process group, killed even after ssh exits.
"""
import os
import re
import selectors
import signal
import subprocess
import threading
import time
from pathlib import Path

KEY = "SSH key"
PASSWORD = "Password (ask when connecting)"
CHOICES = (KEY, PASSWORD)
PROMPT_SECONDS = 60
HELPER = Path(__file__).resolve().with_name("ssh_askpass.py")


def password_environment(theme="Light"):
    """Allow only local X display configuration, never inherited SSH/Python hooks."""
    if not HELPER.is_file() or not os.access(HELPER, os.X_OK):
        raise OSError("Password presentation helper unavailable")
    display = os.environ.get("DISPLAY", "")
    if not re.fullmatch(r":[0-9]{1,5}(?:\.[0-9]{1,3})?", display):
        raise OSError("Authenticated local display required")
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "DISPLAY": display,
           "SSH_ASKPASS": str(HELPER), "SSH_ASKPASS_REQUIRE": "force",
           "CLOUDSTICK_ASKPASS_OWNED": "1",
           "CLOUDSTICK_ASKPASS_THEME": "Dark" if theme == "Dark" else "Light"}
    authority = os.environ.get("XAUTHORITY")
    if authority:
        if len(authority) > 4096 or not os.path.isabs(authority) or any(ord(c) < 32 for c in authority):
            raise OSError("Invalid display authorization context")
        env["XAUTHORITY"] = authority
    else:
        # Xlib's usual authority lookup needs HOME; do not inherit other variables.
        env["HOME"] = str(Path.home())
    return env


def kill_group(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class ProbeOutputLimit(ValueError):
    """A fixed SSH command exceeded its allowed output."""


def bounded_probe_output(process, timeout, limit):
    """Collect both pipes under one byte limit and deadline."""
    deadline = time.monotonic() + timeout
    streams = {process.stdout: bytearray(), process.stderr: bytearray()}
    remaining = limit
    with selectors.DefaultSelector() as selector:
        for stream in streams:
            selector.register(stream, selectors.EVENT_READ)
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                raise subprocess.TimeoutExpired(process.args, timeout)
            for key, _ in selector.select(left):
                chunk = os.read(key.fd, min(8192, remaining + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                remaining -= len(chunk)
                if remaining < 0:
                    raise ProbeOutputLimit("Diagnostic response exceeded its byte limit")
                streams[key.fileobj].extend(chunk)
        process.wait(timeout=max(0, deadline - time.monotonic()))
    return (streams[process.stdout].decode("utf-8", "replace"),
            streams[process.stderr].decode("utf-8", "replace"))


def run_bounded_probe(arguments, *, timeout, output_limit, stdin=subprocess.DEVNULL, agent=None):
    """Stream an optional open package descriptor. Never buffer the input."""
    env = None
    if agent is not None:
        if not isinstance(agent, str) or not agent.startswith('/') or not agent.isprintable():
            raise ValueError("Invalid SSH agent")
        env = {"SSH_AUTH_SOCK": agent, "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"}
    with subprocess.Popen(arguments, stdin=stdin, stdout=subprocess.PIPE, env=env,
                          stderr=subprocess.PIPE, start_new_session=True, shell=False) as process:
        try:
            stdout, stderr = bounded_probe_output(process, timeout, output_limit)
            return subprocess.CompletedProcess(arguments, process.returncode, stdout, stderr)
        finally:
            kill_group(process)


class PasswordSession:
    """One UI request; cancellation also prevents a later route from starting."""
    def __init__(self, theme="Light"):
        self.theme = theme
        self.lock = threading.Lock()
        self.process = None
        self.cancelled = False
        self.requests = 0

    def cancel(self):
        with self.lock:
            self.cancelled = True
            if self.process is not None:
                kill_group(self.process)

    def run(self, arguments, *, timeout, output_limit=16384):
        env = password_environment(self.theme)
        deadline = time.monotonic() + timeout + PROMPT_SECONDS
        with self.lock:
            if self.cancelled:
                raise OSError("Check cancelled")
            if self.requests >= 2:
                raise OSError("Request limit reached")
            self.requests += 1
            process = subprocess.Popen(arguments, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       text=True, encoding="utf-8", errors="replace",
                                       env=env, start_new_session=True, shell=False)
            self.process = process
        try:
            left = max(0, deadline - time.monotonic())
            stdout, stderr = bounded_probe_output(process, left, output_limit)
            if process.returncode < 0:
                # Helper cancellation kills this owned ssh before it can send an
                # empty response. Surface only a fixed authentication failure.
                stderr = "Permission denied (password check stopped)."
            return subprocess.CompletedProcess(arguments, process.returncode, stdout, stderr)
        finally:
            # Includes ssh success, auth failure, timeout, cancellation and orphaned helper.
            with self.lock:
                kill_group(process)
                self.process = None
            process.wait()
            process.stdout.close()
            process.stderr.close()


def probe_arguments(device, known_hosts, password_session=None):
    from ssh_connection import ssh_arguments
    if password_session is not None and known_hosts is None:
        raise ValueError("Registered host identity required for password mode")
    arguments = ssh_arguments(device, known_hosts=known_hosts)
    if password_session is None:
        return arguments
    replacements = {"BatchMode=yes": "BatchMode=no",
                    "PasswordAuthentication=no": "PasswordAuthentication=yes",
                    "NumberOfPasswordPrompts=0": "NumberOfPasswordPrompts=1"}
    arguments = [replacements.get(item, item) for item in arguments]
    # Insert before -- / destination. Never offer keys or keyboard-interactive.
    index = arguments.index("--")
    arguments[index:index] = ["-o", "PreferredAuthentications=password",
                              "-o", "PubkeyAuthentication=no",
                              "-o", "IdentityAgent=none"]
    return arguments


def selected_probe(probe, authentication=KEY, session=None):
    """Wrap only fixed read-only UI probes. Legacy/key callers keep their exact API."""
    if authentication not in CHOICES:
        raise ValueError("Invalid authentication selection")
    if authentication == KEY:
        return probe
    from compatibility import inspect_remote as compatibility_probe
    from ssh_connection import inspect_device
    from setup_diagnostics import inspect_remote as diagnostic_probe
    from system_monitor import inspect_remote as monitor_probe
    if probe not in (inspect_device, compatibility_probe, monitor_probe, diagnostic_probe):
        raise ValueError("Password mode is limited to read-only UI probes")
    session = session if session is not None else PasswordSession()

    def inspect(device, known_hosts):
        return probe(device, known_hosts=known_hosts, password_session=session)
    return inspect

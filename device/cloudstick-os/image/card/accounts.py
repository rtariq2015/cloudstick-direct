"""CloudStick desktop account conversations. Never relay raw terminal output."""
import os
import pty
import select
import subprocess
import sys
import termios
import time
from pathlib import Path

KIT = Path("/usr/share/cloudstick-card")
sys.path.append(str(KIT / "product/setup"))
import account_events as events


class Conversation:
    def __init__(self, action, prompt):
        if action not in ("guide-filen", "guide-private", "guide-website", "guide-name"):
            raise ValueError
        self.action, self.prompt = action, prompt
        self.phase = "start"
        self.identity = self.destination = self.result = ""
        self.choices = []
        self.private = None
        self.origin = ""

    def reply(self, token, kind, label, following):
        value = self.prompt(kind, label)
        if value is None:
            raise InterruptedError
        if not value or not value.isprintable() or len(value.encode()) > 470:
            raise ValueError
        if (kind in ("confirm", "publish") or kind.startswith("confirm-name-")) and value != "approve":
            raise ValueError
        self.phase = following
        return token.encode() + b" " + value.encode() + b"\n"

    def handle(self, line):
        code, value = events.parse(line)
        phase = self.phase
        token, _, action = value.partition(" ")
        if code == "account-error":
            raise RuntimeError(value)
        if self.action in ("guide-website", "guide-name"):
            if phase == "start" and code == "confirm-connect" and self.private is None:
                self.private = Conversation("guide-private", self.prompt)
            if self.private is not None:
                answer = self.private.handle(line)
                if self.private.phase == "done":
                    self.private = None
                    self.phase = "connected"
                return answer
            if self.action == "guide-name":
                if code == "name-error":
                    raise RuntimeError("name-" + value)
                if code == "choose-name" and phase in ("start", "connected"):
                    self.mode, _, old = action.partition(" ")
                    name = self.prompt("name-" + self.mode, old)
                    if name is None:
                        raise InterruptedError
                    self.origin = events.named_origin(old, name)
                    self.phase = "chosen"
                    return (token + " " + name + "\n").encode("ascii")
                if code == "approve-name" and phase == "chosen" and action == self.origin:
                    return self.reply(token, "confirm-name-" + self.mode, action, "saving")
                if code == "name-step" and phase == "saving":
                    self.prompt(code, value)
                elif code == "name-saved" and phase == "saving" and value == self.origin:
                    self.result, self.phase = (self.mode, value), "done"
                else:
                    raise ValueError
                return None
            if code == "website-error":
                raise RuntimeError("website-" + value)
            if code == "confirm-public" and phase in ("start", "connected"):
                self.origin = action
                return self.reply(token, "publish", action, "publishing")
            if code in ("website-step", "website-permission") and phase == "publishing":
                self.prompt(code, value)
            elif code == "helper-finished" and phase == "publishing" and value == "public-configured":
                self.phase = "verify"
            elif code == "website-verified" and (phase in ("start", "connected")
                                                or (phase == "verify" and value == self.origin)):
                self.phase, self.result = "done", value
            else:
                raise ValueError
            return None
        if self.action == "guide-private":
            if code == "confirm-connect" and phase == "start":
                return self.reply(token, "confirm", "Connect this Pi to your private Tailscale network?", "browser")
            if code == "browser" and phase in ("browser", "waiting"):
                self.prompt("browser", value)
                self.phase = "waiting"
            elif code == "helper-finished" and ((phase == "start" and value == "preserved") or
                                                 (phase in ("browser", "waiting") and value == "connected")):
                self.phase = "verify"
            elif code == "private-verified" and phase == "verify":
                self.phase, self.result = "done", "Tailscale is connected."
            else:
                raise ValueError
            return None
        # The helper verifies the stopped unit before asking for renewal.
        # Only pause-repair emits a separate filen-paused event.
        if code == "filen-login" and (phase in ("start", "paused") or
                                     (phase == "renew" and action == "expired")):
            return self.reply(token, "confirm", "Sign in to Filen on this Pi?", "email")
        if code == "filen-email" and phase == "email":
            return self.reply(token, "text", "Filen email address", "password")
        if code == "filen-password" and phase == "password":
            return self.reply(token, "secret", "Filen password", "mfa")
        if code == "filen-mfa" and phase == "mfa":
            return self.reply(token, "secret", "Filen verification code", "signing")
        if code == "filen-identity" and phase in ("start", "mfa", "signing", "paused") and value.isprintable():
            self.identity, self.phase = value, "identified"
        elif code == "filen-destination" and phase in ("start", "identified", "selecting"):
            self.destination = value
            self.phase = "selected" if phase == "selecting" else "destination"
        elif code == "filen-option" and phase == "destination" and self.identity and len(self.choices) < 60:
            self.choices.append(value)
        elif code in ("filen-folder", "filen-existing") and phase == "destination" and self.identity:
            return self.reply(token, "existing" if code == "filen-existing" else "folder", (self.identity, self.destination, self.choices), "selecting")
        elif code == "filen-review" and phase in ("destination", "selected"):
            if (action == "enable") != (phase == "selected"):
                raise ValueError
            if bool(self.identity) == (action in ("pause-offline", "pause-expired", "pause-repair")):
                raise ValueError
            if action == "pause-expired":
                return self.reply(token, "confirm", "Filen sign-in expired. Pause backup for " +
                                  self.destination + " and sign in again? Backup stays paused until you approve resuming.", "renew")
            pause = action.startswith("pause")
            message = ("Pause backup for " + self.destination + "?" if pause else
                       "Back up the entire USB drive to " + self.destination + "?\n"
                       "This includes files outside the website folder. The Pi saves account access "
                       "and uploads automatically after restarts until you pause backup.")
            return self.reply(token, "confirm", self.identity + "\n" + message, "pausing" if pause else "enabling")
        elif code == "filen-paused" and phase == "pausing":
            self.phase = "paused"
        elif code == "filen-running" and phase == "enabling":
            self.phase = "checking"
        elif code == "filen-result" and (phase, value) in (("checking", "running"), ("pausing", "paused"), ("paused", "paused")):
            self.phase, self.result = "done", "Filen backup is " + value + "."
        else:
            raise ValueError
        return None


def connect(action, prompt):
    flow = Conversation(action, prompt)
    master, slave = pty.openpty()
    try:
        flags = termios.tcgetattr(slave)
        flags[3] &= ~(termios.ECHO | termios.ECHONL)
        termios.tcsetattr(slave, termios.TCSANOW, flags)
        child = subprocess.Popen(["/usr/bin/pkexec", "--disable-internal-agent",
                                  str(KIT / "connect.py"), action],
                                 stdin=slave, stdout=slave, stderr=slave, cwd="/")
    finally:
        os.close(slave)
    buf = bytearray()
    # Login, permission, DNS and cleanup have separate bounded waits.
    deadline = time.monotonic() + (2300 if action in ("guide-website", "guide-name") else 900)
    try:
        while time.monotonic() < deadline:
            if not select.select([master], [], [], 1)[0]:
                if child.poll() is not None:
                    break
                continue
            try:
                chunk = os.read(master, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf.extend(chunk)
            while b"\n" in buf:
                line, _, buf = buf.partition(b"\n")
                if line.startswith(events.PREFIX):
                    answer = flow.handle(bytes(line.rstrip(b"\r")))
                    if answer is not None and (
                            child.poll() is not None or os.write(master, answer) != len(answer)):
                        raise ValueError
            if len(buf) > events.LINE_LIMIT:
                raise ValueError
        if child.wait(timeout=5) != 0 or flow.phase != "done":
            raise ValueError
        return flow.result
    finally:
        os.close(master)
        if child.poll() is None:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass

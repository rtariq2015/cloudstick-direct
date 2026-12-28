"""One isolated first-boot VM. Only validated wizard messages cross the serial link."""
import json
import os
import subprocess
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STATE = BASE / "current.json"
REQUEST = BASE / "request.json"
STOP = BASE / "shutdown"


def publish(data):
    temporary = STATE.with_suffix(".tmp")
    temporary.write_text(json.dumps({**data, "ts":time.time()}))
    temporary.replace(STATE)


def transmit(vm):
    while vm.poll() is None:
        if STOP.exists():
            vm.stdin.write(b"poweroff\r")
            vm.stdin.flush()
            return
        if REQUEST.exists():
            try:
                payload = json.loads(REQUEST.read_text())
                REQUEST.unlink()
                vm.stdin.write(b"SET " + json.dumps(payload, ensure_ascii=True).encode() + b"\r")
                vm.stdin.flush()
            except (OSError, ValueError):
                return
        time.sleep(0.1)


def run():
    os.umask(0o077)
    STOP.unlink(missing_ok=True)
    REQUEST.unlink(missing_ok=True)
    publish({"status":"starting"})
    clean = False
    started = False
    with subprocess.Popen([str(BASE / "boot")], cwd=BASE, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as vm:
        for raw in iter(vm.stdout.readline, b""):
            if b"Power down" in raw:
                clean = True
            if b"CSSET " not in raw:
                continue
            try:
                publish(json.loads(raw.split(b"CSSET ", 1)[1]))
            except (ValueError, UnicodeError):
                continue
            if not started:
                threading.Thread(target=transmit, args=(vm,), daemon=True).start()
                started = True
    publish({"status":"off" if clean and vm.returncode == 0 else "interrupted"})


if __name__ == "__main__":
    run()

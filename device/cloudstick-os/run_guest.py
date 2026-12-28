"""Relay only the disposable VM's serial status to its private lab directory."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def run(slot):
    if slot not in ("north", "south"):
        raise ValueError("Unknown lab slot")
    os.umask(0o077)
    status = Path(slot + ".json")
    stop = Path(slot + ".stop")
    stop.unlink(missing_ok=True)

    def publish(state, metrics=None):
        temp = status.with_suffix(".tmp")
        temp.write_text(json.dumps(dict(state=state, at=time.time(), metrics=metrics)))
        temp.replace(status)

    publish("starting")
    stopping = False
    clean = False
    with subprocess.Popen(["./boot", slot], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as vm:
        for raw in iter(vm.stdout.readline, b""):
            if b"Power down" in raw:
                clean = True
            if b"CSOS1 " not in raw:
                continue
            try:
                metrics = json.loads(raw.split(b"CSOS1 ", 1)[1])
            except (ValueError, UnicodeError):
                continue
            if stop.exists() and not stopping:
                vm.stdin.write(b"poweroff\r")
                vm.stdin.flush()
                stopping = True
            publish("stopping" if stopping else "online", metrics)
    publish("off" if clean and vm.returncode == 0 else "interrupted")


if __name__ == "__main__":
    run(sys.argv[1])


import subprocess
import json
import time
import sys
import fcntl
from pathlib import Path

BASE = Path("/opt/cloudstick-guardian")
STATE = Path.home() / ".cloudstick-wifi-state.json"
LOCK = Path.home() / ".cloudstick-wifi.lock"

COOLDOWN = 300
REQUIRED_FAILURES = 3
OBSERVATION_INTERVAL = 45
MAX_OBSERVATION_GAP = 180

def run(*args, timeout=20):
    try:
        p = subprocess.run(
            args, capture_output=True,
            text=True, timeout=timeout
        )
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""

def load():
    try:
        return json.loads(STATE.read_text())
    except FileNotFoundError:
        return {}

def save(state):
    temp = STATE.with_suffix(".tmp")
    temp.write_text(json.dumps(state))
    temp.chmod(0o600)
    temp.replace(STATE)

def active_uuid():
    rc, output = run(
        "nmcli", "-t", "-f", "UUID,DEVICE",
        "connection", "show", "--active"
    )

    if rc:
        return None

    matches = [
        line.split(":")[0]
        for line in output.splitlines()
        if line.endswith(":wlan0")
    ]

    return matches[0] if len(matches) == 1 else None

def candidate_uuid(ssid):
    rc, output = run(
        "nmcli", "-t", "-f", "UUID,TYPE",
        "connection", "show"
    )

    if rc:
        return None

    matches = []

    for line in output.splitlines():
        fields = line.split(":")

        if len(fields) != 2:
            continue

        uuid, kind = fields

        if kind not in ("wifi", "802-11-wireless"):
            continue

        rc1, name = run(
            "nmcli", "-g", "802-11-wireless.ssid",
            "connection", "show", uuid
        )

        rc2, auto = run(
            "nmcli", "-g", "connection.autoconnect",
            "connection", "show", uuid
        )

        if rc1 == rc2 == 0 and name == ssid and auto == "yes":
            matches.append(uuid)

    return matches[0] if len(matches) == 1 else None

def online():
    for url in (
        "https://www.google.com/generate_204",
        "https://www.cloudflare.com/cdn-cgi/trace"
    ):
        rc, code = run(
            "curl", "--interface", "wlan0",
            "-sS", "-o", "/dev/null",
            "-w", "%{http_code}",
            "--max-time", "6", url,
            timeout=8
        )

        expected = "204" if "google.com" in url else "200"

        if rc == 0 and code == expected:
            return True

    return False

def switch(uuid):
    rc, _ = run(
        "nmcli", "--wait", "25",
        "connection", "up", "uuid", uuid,
        "ifname", "wlan0",
        timeout=30
    )

    return rc == 0 and active_uuid() == uuid

def ready(failures, elapsed):
    return failures >= REQUIRED_FAILURES and elapsed >= COOLDOWN

def self_test():
    assert not ready(1, 600)
    assert not ready(2, 600)
    assert ready(3, 600)
    assert not ready(3, 100)
    assert ready(3, 300)
    print("V152_CONTROLLER_SELF_TEST_PASS")

def main():
    if "--self-test" in sys.argv:
        self_test()
        return

    execute = "--apply" in sys.argv

    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        state = load()
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        now = time.monotonic()

        if state.get("boot") != boot:
            state = {"boot": boot, "failures": 0}

        previous = active_uuid()

        if not previous:
            print("WAIT_FOR_NETWORKMANAGER")
            return

        if state.get("connection") != previous:
            state["failures"] = 0
            state["connection"] = previous

        rc, output = run(
            "/usr/bin/python3", "-I",
            str(BASE / "wifi_decision.py"),
            timeout=120
        )

        if rc:
            print("STOP: Wi-Fi decision unavailable")
            return

        data = json.loads(output)
        connected = online()

        weak_signal = (
            data.get("decision") == "CONSIDER_SIGNAL_SWITCH"
        )

        if connected and not weak_signal:
            state["failures"] = 0
            state.pop("last_observation", None)
            state.pop("observation_reason", None)
            save(state)
            print("KEEP_CURRENT_CONNECTION: internet working")
            return

        reason = "weak_signal" if connected else "internet_failure"
        observation_time = time.monotonic()
        last = state.get("last_observation")

        if (
            last is None
            or observation_time - last > MAX_OBSERVATION_GAP
            or state.get("observation_reason") != reason
        ):
            state["failures"] = 0
            last = None

        if last is None or observation_time - last >= OBSERVATION_INTERVAL:
            state["failures"] = state.get("failures", 0) + 1
            state["last_observation"] = observation_time

        state["observation_reason"] = reason
        save(state)

        candidate = data.get("alternative_network")

        if not candidate:
            print("NO_ELIGIBLE_ALTERNATIVE")
            return

        target = candidate_uuid(candidate["ssid"])

        if not target or target == previous:
            print("STOP: Alternative profile uncertain")
            return

        elapsed = now - state.get("last_attempt", -COOLDOWN)

        if not ready(state["failures"], elapsed):
            print("OBSERVING:", state["failures"], "failures")
            return

        if not execute:
            print("FAILOVER_ELIGIBLE: observation only")
            return

        if weak_signal:
            print("SIGNAL_SWITCH_ELIGIBLE: observation only")
            return

        if active_uuid() != previous or online():
            print("STOP: Connection state changed")
            return

        state["last_attempt"] = time.monotonic()
        save(state)

        print("Attempting eligible alternative", flush=True)

        if switch(target) and online():
            state["failures"] = 0
            state["connection"] = target
            save(state)
            print("WIFI_FAILOVER_PASS")
            return

        print("Alternative failed; restoring previous network", flush=True)

        if switch(previous):
            state["connection"] = previous
            save(state)
            print("PREVIOUS_CONNECTION_RESTORED")
        else:
            print("ROLLBACK_FAILED: local attention required")

if __name__ == "__main__":
    main()

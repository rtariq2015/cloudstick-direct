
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

# Cooperative deadlines leave 10s below Guardian's 150s child timeout.
# The trial gets 80s; rollback retains 60s (30s activation + 20s identity
# verification + 10s margin). Scheduling and blocked filesystem I/O are not
# hard real-time bounded by these subprocess deadlines.
TOTAL_BUDGET = 140
ROLLBACK_RESERVE = 60

class BudgetExpired(Exception):
    pass

class ActivationDeferred(BudgetExpired):
    pass

class Budget:
    def __init__(self):
        self.end = time.monotonic() + TOTAL_BUDGET
        self.trial_end = self.end - ROLLBACK_RESERVE

    def remaining(self, rollback=False):
        left = (self.end if rollback else self.trial_end) - time.monotonic()
        if left <= 0:
            raise BudgetExpired()
        return left

def run(*args, timeout=20, budget=None, rollback=False, minimum_timeout=0):
    if budget is not None:
        try:
            timeout = min(timeout, budget.remaining(rollback))
        except BudgetExpired:
            if minimum_timeout:
                raise ActivationDeferred()
            raise
    # Check immediately before process creation; never truncate target activation.
    if timeout < minimum_timeout:
        raise ActivationDeferred()
    try:
        p = subprocess.run(
            args, capture_output=True,
            text=True, timeout=timeout
        )
        return p.returncode, p.stdout.removesuffix("\n")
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

def active_uuid(budget=None, rollback=False):
    rc, output = run(
        "nmcli", "-t", "-f", "UUID,DEVICE",
        "connection", "show", "--active", budget=budget, rollback=rollback
    )

    if rc:
        return None

    matches = [
        line.split(":")[0]
        for line in output.splitlines()
        if line.endswith(":wlan0")
    ]

    return matches[0] if len(matches) == 1 else None

def candidate_uuid(ssid, budget=None):
    rc, output = run(
        "nmcli", "-t", "-f", "UUID,TYPE",
        "connection", "show", budget=budget
    )

    if rc:
        return None

    # nmcli -g emits one escaped field. Compare its canonical wire form
    # without trimming significant spaces or accepting extra fields/rows.
    if not ssid or "\n" in ssid or "\r" in ssid:
        return None
    escaped_ssid = ssid.replace("\\", "\\\\").replace(":", "\\:")
    matches = []

    for line in output.splitlines():
        if budget is not None:
            budget.remaining()
        fields = line.split(":")

        if len(fields) != 2:
            continue

        uuid, kind = fields

        if kind not in ("wifi", "802-11-wireless"):
            continue

        rc1, name = run(
            "nmcli", "-g", "802-11-wireless.ssid",
            "connection", "show", uuid, budget=budget
        )

        rc2, auto = run(
            "nmcli", "-g", "connection.autoconnect",
            "connection", "show", uuid, budget=budget
        )

        if rc1 == rc2 == 0 and name == escaped_ssid and auto == "yes":
            matches.append(uuid)

    return matches[0] if len(matches) == 1 else None

def online(budget=None):
    for url in (
        "https://www.google.com/generate_204",
        "https://www.cloudflare.com/cdn-cgi/trace"
    ):
        rc, code = run(
            "curl", "--interface", "wlan0",
            "-sS", "-o", "/dev/null",
            "-w", "%{http_code}",
            "--max-time", "6", url,
            timeout=8, budget=budget
        )

        expected = "204" if "google.com" in url else "200"

        if rc == 0 and code == expected:
            return True

    return False

def switch(uuid, budget=None, rollback=False):
    rc, _ = run(
        "nmcli", "--wait", "25",
        "connection", "up", "uuid", uuid,
        "ifname", "wlan0",
        timeout=30, budget=budget, rollback=rollback,
        minimum_timeout=0 if rollback else 30
    )

    return rc == 0 and active_uuid(budget, rollback) == uuid

def ready(failures, elapsed):
    return failures >= REQUIRED_FAILURES and elapsed >= COOLDOWN

def self_test():
    assert not ready(1, 600)
    assert not ready(2, 600)
    assert ready(3, 600)
    assert not ready(3, 100)
    assert ready(3, 300)
    print("V152_CONTROLLER_SELF_TEST_PASS")



def skipped_switch(target, previous):
    """Explain a rejected candidate without disclosing network identifiers."""
    if target and target == previous:
        return ("WIFI_SAME_PROFILE: The scan suggested the same saved network. "
                "No switch attempted. Guardian will check again.")
    return ("WIFI_PROFILE_UNRESOLVED: Could not confirm a unique saved Wi-Fi profile. "
            "No switch attempted. Guardian will check again.")


def disconnected(state, now, execute, budget, run, save):
    if not execute:
        return "WAIT_FOR_NETWORKMANAGER"
    rc, raw = run("/usr/bin/env", "LC_ALL=C", "/usr/bin/nmcli", "-g",
                  "GENERAL.STATE,GENERAL.AUTOCONNECT", "device", "show", "wlan0",
                  timeout=5, budget=budget)
    lines = raw.splitlines()
    if rc or len(lines) != 2 or lines[0].split(" ")[0] != "30" or lines[1] != "yes":
        return "WAIT_FOR_NETWORKMANAGER"
    # Do not count an earlier connected-state failure toward a later failover.
    state["failures"] = 0
    state.pop("last_observation", None)
    state.pop("observation_reason", None)
    first = state.get("disconnected_at")
    if first is None:
        state["disconnected_at"] = now
        save(state)
        return "WIFI_DISCONNECTED: waiting for automatic reconnect"
    if state.get("scans", 0) >= 2:
        return "WIFI_DISCONNECTED: check Wi-Fi settings or sign-in"
    if now - first < 45 or now - state.get("last_scan", -300) < 300:
        return "WAIT_FOR_NETWORKMANAGER"
    state["last_scan"] = now
    state["scans"] = state.get("scans", 0) + 1
    save(state)
    rc, _ = run("/usr/bin/nmcli", "device", "wifi", "rescan", "ifname", "wlan0",
                timeout=10, budget=budget)
    return "WIFI_SCAN_UNAVAILABLE" if rc else "WIFI_SCAN_REQUESTED"


def main():
    try:
        control(Budget())
    except BudgetExpired:
        print("STOP: Wi-Fi trial time budget exhausted")

def control(budget):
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

        previous = active_uuid(budget)

        if not previous:
            print(disconnected(state, now, execute, budget, run, save))
            return

        if execute and "disconnected_at" in state:
            state.pop("disconnected_at")
            state.pop("scans", None)
            save(state)

        if state.get("connection") != previous:
            state["failures"] = 0
            state["connection"] = previous

        rc, output = run(
            "/usr/bin/python3", "-I",
            str(BASE / "wifi_decision.py"),
            timeout=120, budget=budget
        )

        if rc:
            print("STOP: Wi-Fi decision unavailable")
            return

        data = json.loads(output)
        connected = online(budget)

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
            print("NO_ELIGIBLE_ALTERNATIVE: No other eligible saved network is visible.")
            return

        target = candidate_uuid(candidate["ssid"], budget)

        if not target or target == previous:
            print(skipped_switch(target, previous))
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

        if active_uuid(budget) != previous or online(budget):
            print("WIFI_RECHECK: Connection changed during the check. No switch attempted.")
            return

        state["last_attempt"] = time.monotonic()
        save(state)

        print("Attempting eligible alternative", flush=True)

        # Require the full existing activation allowance after state I/O.
        if budget.remaining() < 30:
            raise BudgetExpired()
        passed = False
        deferred = False
        try:
            # Even a failure/timeout/exception can follow partial activation.
            if switch(target, budget) and online(budget):
                state["failures"] = 0
                state["connection"] = target
                save(state)
                passed = True
        except ActivationDeferred:
            deferred = True
            print("STOP: Insufficient activation window", flush=True)
        except Exception:
            passed = False
        finally:
            if not passed and not deferred:
                print("Alternative failed; restoring previous network", flush=True)
                try:
                    restored = switch(previous, budget, rollback=True)
                except Exception:
                    restored = False
                if restored:
                    print("PREVIOUS_CONNECTION_RESTORED", flush=True)
                    state["connection"] = previous
                    save(state)
                else:
                    print("ROLLBACK_FAILED: local attention required", flush=True)

        if passed:
            print("WIFI_FAILOVER_PASS")

if __name__ == "__main__":
    main()

"""Request discovery only. NetworkManager owns saved profiles and association."""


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

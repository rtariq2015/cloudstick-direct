
import subprocess
import json

SELECTOR = "/opt/cloudstick-guardian/wifi_selection.py"

def internet_available():
    urls = [
        "https://www.google.com/generate_204",
        "https://connectivitycheck.gstatic.com/generate_204"
    ]

    for url in urls:
        try:
            result = subprocess.run(
                ['/usr/bin/curl', "-sS", "-o", "/dev/null",
                 "-w", "%{http_code}",
                 "--max-time", "5", url],
                capture_output=True,
                text=True,
                timeout=7
            )

            if result.returncode == 0 and result.stdout.strip() == "204":
                return True

        except (OSError, subprocess.TimeoutExpired):
            continue

    return False

def decide(data, online):
    current = data.get("current")
    candidates = data.get("eligible_networks", [])

    alternatives = [
        c for c in candidates
        if not current or c["ssid"] != current["ssid"]
    ]

    best = alternatives[0] if alternatives else None

    if not current:
        return "WAIT_FOR_NETWORKMANAGER", best

    if not best:
        return "NO_ALTERNATIVE", None

    if not online:
        return "CONSIDER_INTERNET_FAILOVER", best

    if (
        current["signal"] < 40
        and best["signal"] >= 50
        and best["signal"] - current["signal"] >= 20
    ):
        return "CONSIDER_SIGNAL_SWITCH", best

    return "KEEP_CURRENT_CONNECTION", best

def self_test():
    data = {
        "current": {"ssid": "A", "signal": 60},
        "eligible_networks": [
            {"ssid": "B", "signal": 92},
            {"ssid": "A", "signal": 60}
        ]
    }

    assert decide(data, True)[0] == "KEEP_CURRENT_CONNECTION"
    assert decide(data, False)[0] == "CONSIDER_INTERNET_FAILOVER"

    data["current"]["signal"] = 30

    assert decide(data, True)[0] == "CONSIDER_SIGNAL_SWITCH"

    data["eligible_networks"] = [
        {"ssid": "A", "signal": 30}
    ]

    assert decide(data, False)[0] == "NO_ALTERNATIVE"

    data["current"] = None

    assert decide(data, False)[0] == "WAIT_FOR_NETWORKMANAGER"

    print("V151_WIFI_DECISION_SELF_TEST_PASS")

def main():
    import sys

    if "--self-test" in sys.argv:
        self_test()
        return

    output = subprocess.check_output(
        ['/usr/bin/python3', "-I", SELECTOR],
        text=True,
        timeout=90
    )

    data = json.loads(output)
    online = internet_available()
    decision, candidate = decide(data, online)

    print(json.dumps({
        "version": "1.5.1",
        "mode": "OBSERVATION_ONLY",
        "internet_available": online,
        "current_network": data.get("current"),
        "alternative_network": candidate,
        "decision": decision,
        "automatic_switching": False
    }, indent=2))

if __name__ == "__main__":
    main()

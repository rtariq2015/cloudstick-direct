
import subprocess
import json

def run(*args):
    return subprocess.check_output(
        args, text=True, timeout=20
    ).removesuffix("\n")

def split_nmcli(line):
    fields = [""]
    escaped = False
    for ch in line:
        if escaped:
            if ch not in (":", "\\"):
                return []
            fields[-1] += ch
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("")
        else:
            fields[-1] += ch
    return [] if escaped else fields

def main():
    profiles = {}

    saved = run(
        "nmcli", "-t", "-f", "UUID,TYPE",
        "connection", "show"
    )

    for line in saved.splitlines():
        fields = split_nmcli(line)
        if len(fields) != 2:
            continue

        uuid, kind = fields

        if kind not in ("wifi", "802-11-wireless"):
            continue

        ssid = run(
            "nmcli", "-g", "802-11-wireless.ssid",
            "connection", "show", uuid
        )

        auto = run(
            "nmcli", "-g", "connection.autoconnect",
            "connection", "show", uuid
        )

        decoded = split_nmcli(ssid)
        if len(decoded) != 1 or not decoded[0] or "\n" in ssid or "\r" in ssid:
            continue
        if auto == "yes":
            profiles.setdefault(decoded[0], []).append(uuid)

    scan = run(
        "nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL",
        "device", "wifi", "list",
        "ifname", "wlan0", "--rescan", "no"
    )

    candidates = {}
    current = None

    for line in scan.splitlines():
        fields = split_nmcli(line)
        if len(fields) != 3:
            continue

        active, ssid, signal = fields

        if not signal.isdigit():
            continue

        signal = int(signal)

        if active == "*":
            current = {"ssid": ssid, "signal": signal}

        if len(profiles.get(ssid, [])) != 1:
            continue

        if ssid not in candidates or signal > candidates[ssid]["signal"]:
            candidates[ssid] = {
                "ssid": ssid,
                "signal": signal
            }

    ranked = sorted(
        candidates.values(),
        key=lambda x: x["signal"],
        reverse=True
    )

    print(json.dumps({
        "mode": "OBSERVATION_ONLY",
        "current": current,
        "eligible_networks": ranked,
        "strongest_candidate": ranked[0] if ranked else None,
        "automatic_switching": False
    }, indent=2))

if __name__ == "__main__":
    main()

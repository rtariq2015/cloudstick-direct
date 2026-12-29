"""Build an isolated Guardian candidate, leaving the pinned installer intact."""

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2] / "installer/payload/opt/cloudstick-guardian/guardian.py"
PIN = "00352ba684515c93f4681d61ad2838fb0e4c7f8e3120272918add9255c181ca9"


def build():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Review the new Guardian source before building")
    source = raw.decode()
    start = source.index("    rc, local = run(")
    end = source.index("    rc, clock = run(", start)
    source = source[:start] + "    check_local(run, report, TARGET)\n\n" + source[end:]
    functions = (HERE / "health.py").read_text().split("\n", 1)[1]
    source = source.replace(
        "def main():", functions + "\n\ndef main():\n    check_units(run, report)"
    )
    compile(source, "guardian.py", "exec")
    return source


def build_wifi():
    raw = BASE.with_name("wifi_controller.py").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "c71c9c992dc7e2069d8f49cadec07d5e7817b5ca88d2c4d98f180809b9ed40e9"
    ):
        raise ValueError("Review the Wi-Fi controller before building")
    source = raw.decode()
    functions = (HERE / "rescan.py").read_text().split("\n", 1)[1]
    source = source.replace("def main():", functions + "\n\ndef main():")
    start = source.index("        if not previous:")
    end = source.index('        if state.get("connection")', start)
    source = (
        source[:start]
        + """        if not previous:
            print(disconnected(state, now, execute, budget, run, save))
            return

        if execute and "disconnected_at" in state:
            state.pop("disconnected_at")
            state.pop("scans", None)
            save(state)

"""
        + source[end:]
    )
    # Only change the reports. Keep the pinned controller's early returns,
    # observation counts, activation checks and rollback paths intact.
    reports = {
        'print("NO_ELIGIBLE_ALTERNATIVE")': 'print("NO_ELIGIBLE_ALTERNATIVE: No other eligible saved network is visible.")',
        'print("STOP: Alternative profile uncertain")': "print(skipped_switch(target, previous))",
        'print("STOP: Connection state changed")': 'print("WIFI_RECHECK: Connection changed during the check. No switch attempted.")',
    }
    for original, replacement in reports.items():
        if source.count(original) != 1:
            raise ValueError("Unexpected Wi-Fi report in the pinned controller")
        source = source.replace(original, replacement)
    compile(source, "wifi_controller.py", "exec")
    return source


if __name__ == "__main__":
    target = Path(sys.argv[1])
    for name, renderer in (("guardian.py", build), ("wifi_controller.py", build_wifi)):
        with (target / name).open("x") as out:
            out.write(renderer())

    for artifact in (
        "radio_recovery.py",
        "cloudstick-radio.service",
        "cloudstick-radio.timer",
    ):
        with (target / artifact).open("xb") as out:
            out.write((HERE / artifact).read_bytes())

    import runpy

    radio = runpy.run_path(str(HERE / "radio_recovery.py"))
    for participant in radio["PARTICIPANTS"]:
        folder = target / (participant + ".service.d")
        folder.mkdir()
        with (folder / "90-radio.conf").open("x") as out:
            out.write(radio["DROPIN"])

    from storage_build import emit_storage

    emit_storage(target, radio["GUARDED_FILES"])

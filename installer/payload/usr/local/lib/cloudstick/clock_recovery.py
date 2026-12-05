#!/usr/bin/env python3
"""Opt-in HTTPS clock recovery when NTP is blocked. No USB or backup access.

Uses two independent TLS-verified sources, fresh uncached responses, bounded
latency/offset and agreement checks. Never claims NTP synchronization.
"""
import argparse
from datetime import timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request
import uuid

SOURCES = (
    "https://www.google.com/generate_204",
    "https://www.microsoft.com/",
    "https://www.apple.com/",
)
STATE = Path("/var/lib/cloudstick-clock/status.json")
MAX_OFFSET = 6 * 60 * 60
MAX_FORWARD_OFFSET = 30 * 24 * 60 * 60


def offset_allowed(offset):
    return -MAX_OFFSET <= offset <= MAX_FORWARD_OFFSET


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def sample(source, opener, monotonic=time.monotonic):
    address = source + "?cloudstick-clock=" + uuid.uuid4().hex
    request = urllib.request.Request(address, method="HEAD", headers={"Cache-Control": "no-cache, no-store"})
    start = monotonic()
    with opener(request, timeout=5) as response:
        finish = monotonic()
        if (response.status not in (200, 204) or response.geturl() != address
                or response.headers.get("Age", "0") != "0" or finish - start > 5):
            raise ValueError("Time source response was cached, redirected or too slow")
        dates = response.headers.get_all("Date", [])
        if len(dates) != 1:
            raise ValueError("A single Date header is required")
        date = parsedate_to_datetime(dates[0])
        if date.tzinfo is None or date.utcoffset() != timezone.utc.utcoffset(None):
            raise ValueError("UTC time source required")
        return date.timestamp() + (finish - start) / 2, finish


def reference(opener=None, monotonic=time.monotonic):
    if opener is None:
        opener = urllib.request.build_opener(NoRedirect()).open
    readings = []

    for index, source in enumerate(SOURCES):
        try:
            readings.append(sample(source, opener, monotonic))
        except Exception as error:
            print(
                "Clock source", index + 1,
                "failed:", type(error).__name__,
                flush=True
            )
            continue

        if len(readings) >= 2:
            now = monotonic()
            estimates = [
                stamp + now - measured
                for stamp, measured in readings
            ]

            if max(estimates) - min(estimates) > 3:
                raise ValueError("HTTPS time sources disagree")

            return sum(estimates) / len(estimates), now

    raise ValueError("Two valid HTTPS time sources required")


def synchronized(run):
    ntp = run(["timedatectl", "show", "--property=NTPSynchronized", "--value"],
              check=True, capture_output=True, text=True, timeout=10).stdout.strip()
    if ntp not in ("yes", "no"):
        raise ValueError("Could not establish NTP synchronization state")
    return ntp == "yes"


def recover(apply=False, get_reference=reference, run=subprocess.run,
            wall=time.time, monotonic=time.monotonic):
    def ntp_result():
        return {"status": "ntp-synchronized", "corrected": False, "checked_at": int(wall())}
    if synchronized(run):
        return ntp_result()
    stamp, measured = get_reference()
    offset = stamp + monotonic() - measured - wall()
    if not offset_allowed(offset):
        raise ValueError("Clock offset exceeds automatic recovery limits")
    corrected = False
    if apply and abs(offset) > 2:
        # NTP may have synchronized while HTTPS requests were in flight.
        if synchronized(run):
            return ntp_result()
        target = stamp + monotonic() - measured
        offset = target - wall()
        if not offset_allowed(offset):
            raise ValueError("Clock changed beyond automatic recovery limits")
        if abs(offset) > 2:
            run(["date", "--utc", "--set", "@%.3f" % target],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            corrected = True
            stamp, measured = get_reference()
            residual = stamp + monotonic() - measured - wall()
            if abs(residual) > 3:
                raise ValueError("Clock correction did not pass an independent recheck")
    residual = residual if corrected else offset
    return {"status": "https-checked", "corrected": corrected,
            "offset_after_seconds": round(residual, 3),
            "offset_before_seconds": round(offset, 3), "checked_at": int(wall()),
            "ntp_synchronized": False, "sources": 2}


def save(result):
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=STATE.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(result, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, STATE)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Correct and save state; root required")
    args = parser.parse_args()
    if args.apply and os.geteuid() != 0:
        parser.error("Clock correction requires root")
    try:
        result = recover(args.apply)
        if args.apply:
            save(result)
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        # Neither remote content nor environment/proxy details belong in journals.
        print(json.dumps({"status": "failed", "error_type": type(error).__name__}))
        raise SystemExit(1)


if __name__ == "__main__":
    main()

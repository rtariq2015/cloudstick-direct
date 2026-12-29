"""Fixed unprivileged status collector, including when the desktop is signed out."""
import os
import subprocess
import sys
from pathlib import Path

if __name__ == '__main__':
    if os.getuid() != 1000 or os.geteuid() != 1000 or not sys.flags.isolated or sys.argv[1:]:
        raise SystemExit(2)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import dashboard
import event_history as events


def guardian():
    try:
        cmd = ['/usr/bin/systemctl', 'show', 'cloudstick-guardian.service',
               '-p', 'Result,ActiveState,ExecMainStatus,ExecMainExitTimestampMonotonic']
        reply = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=4)
        fields = dict(line.split('=', 1) for line in reply.stdout.splitlines())
        if fields['ActiveState'] == 'activating':
            return 'Checking'
        if int(fields['ExecMainExitTimestampMonotonic']) <= 0:
            return 'No completed run'
        return 'Passed' if fields['Result'] == 'success' and fields['ExecMainStatus'] == '0' else 'Failed'
    except (OSError, KeyError, ValueError, subprocess.SubprocessError):
        return 'Unknown'


def collect():
    try:
        data = dashboard.measure()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        data = {}
    observed = events.filtered(data)
    observed.update(guardian_run=guardian(), collector='Checked' if data else 'Unavailable')
    return events.record(observed)


if __name__ == '__main__':
    os.umask(0o077)
    raise SystemExit(0 if collect() else 1)

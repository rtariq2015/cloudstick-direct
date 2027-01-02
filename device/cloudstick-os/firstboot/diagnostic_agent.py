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


def guardian(result):
    # Keep the history vocabulary readable by older releases after rollback.
    if result in dashboard.readings.WARNINGS.values():
        return 'Failed'
    return result if result in ('Passed', 'Failed', 'Checking', 'No completed run') else 'Unknown'


def collect():
    try:
        data = dashboard.measure(connection_info=False)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        data = {}
    observed = events.filtered(data)
    observed.update(guardian_run=guardian(data.get('guardian_result')), collector='Checked' if data else 'Unavailable')
    return events.record(observed)


if __name__ == '__main__':
    os.umask(0o077)
    raise SystemExit(0 if collect() else 1)

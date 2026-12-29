#!/bin/bash
# Synthetic guest only. Run after checking the unmodified startup.
set -euo pipefail
grep -qw 'cloudstickqa=normal' /proc/cmdline
test -f /root/qa-second
test -d /run/lab-udc/virtual
python3 -IB /p41/check_guest.py
unit=cloudstick-backup-status.service
timer=cloudstick-backup-status.timer
snapshot=/var/lib/cloudstick-public-status/backup-status.json
override=/run/systemd/system/cloudstick-backup-status.service.d/99-inventory-test.conf
saved=$(sha256sum "$snapshot")
test ! -e "$override"

check_reader() {
    runuser -u pi -- python3 -ISB - "$1" <<'PY'
import sys
sys.path.insert(0, '/opt/cloudstick-guardian')
from storage_manager import backup_status
data = backup_status()
assert data['has_snapshot'] and data['snapshot_only'] and not data['restore_enabled']
assert data['refresh_state'] == sys.argv[1], data['refresh_state']
assert data['available'] == (sys.argv[1] == 'current')
PY
}
check_reader current
systemctl stop "$timer"
mkdir -p "$(dirname "$override")"
# Delay startup of just this guest job. Shorten the deadline for this fault
# only. The unmodified timer and simultaneous boots exercise the real budget.
( set -C
  printf '%s\n' '[Service]' 'ExecStartPre=/usr/bin/sleep 90' 'TimeoutStartSec=45' >"$override"
)
systemctl daemon-reload
systemctl start --no-block "$unit"
for _ in $(seq 1 12); do
    if test "$(systemctl show -p ActiveState --value "$unit")" = activating; then break; fi
    sleep 1
done
check_reader refreshing
echo DELAY_VISIBLE
for _ in $(seq 1 60); do
    if test "$(systemctl show -p Result --value "$unit")" = timeout; then break; fi
    sleep 1
done
test "$(systemctl show -p Result --value "$unit")" = timeout
test "$(sha256sum "$snapshot")" = "$saved"
check_reader failed
echo TIMEOUT_VISIBLE_LIST_PRESERVED
rm -- "$override"
systemctl daemon-reload
systemctl start "$unit"
test "$(sha256sum "$snapshot")" != "$saved"
check_reader current
systemctl start "$timer"
systemctl is-active --quiet "$timer"
echo REFRESH_RECOVERED

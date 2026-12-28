#!/bin/bash
# Guest assertions only. The service has already finished its ExecStopPost.
set -euo pipefail
test "$#" = 2
initial=$1
phase=$2
python3 -IB /p41/check_guest.py "$initial"
# A stopped setup must never have run network recovery, even briefly.
test ! -e /var/lib/cs-direct-firstboot-status/guardian-pending
test ! -e /var/lib/cloudstick-sd-install/GUARDIAN_TIMER_ENABLED.json
test "$(systemctl is-enabled cloudstick-guardian.timer || :)" = disabled
test "$(systemctl is-active cloudstick-guardian.timer || :)" = inactive
test "$(systemctl is-active cloudstick-guardian.service || :)" = inactive
test "$(systemctl show -p ExecMainStartTimestampMonotonic --value cloudstick-guardian.service)" = 0
echo GUARDIAN_NEVER_STARTED
case "$phase" in
  immediate)
    grep -q ACTUAL_SIGKILL_BEFORE_MARKER /run/qa-commission
    test "$(systemctl show cloudstick-sd-finalize.service -p ExecMainStatus --value)" = 9
    systemctl show cloudstick-sd-finalize.service -p ExecStopPost |grep 'status=0' >/dev/null
    ;;
  reboot)
    test "$(cat /root/qa-second)" != "$(cat /proc/sys/kernel/random/boot_id)"
    test "$(stat -c '%i:%s' /piusb.img)" = "$(cat /root/qa-storage)"
    sha256sum -c --quiet /root/qa-records
    test "$(systemctl show -p ConditionResult --value cloudstick-sd-finalize.service)" = no
    test "$(systemctl show -p ExecMainStartTimestampMonotonic --value cloudstick-sd-finalize.service)" = 0
    test "$(systemctl show -p ExecMainStartTimestampMonotonic --value ssh.service)" = 0
    echo NO_REPLAY
    ;;
  *) exit 1 ;;
esac
test "$(systemctl is-active ssh.socket || :)" = inactive
test "$(systemctl is-enabled ssh.socket || :)" = disabled
test "$(systemctl is-enabled ssh.service || :)" = disabled
test -z "$(systemctl show -p Job --value ssh.service)"
if test "$phase" = immediate && test "$initial" = started; then
    test "$(systemctl is-active ssh.service)" = active
    test "$(systemctl show -p MainPID --value ssh.service)" = "$(cat /run/qa-previous-pid)"
    test "$(systemctl show -p NRestarts --value ssh.service)" = 0
    ss -H -lnt 'sport = :22' |grep LISTEN >/dev/null
    echo EXISTING_SSH_PROCESS_UNCHANGED
else
    test "$(systemctl is-active ssh.service || :)" = inactive
    test -z "$(ss -H -lnt 'sport = :22')"
    echo NO_SSH_LISTENER
fi
echo "SSH_ROLLBACK_PASS $initial $phase"

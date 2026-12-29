"""Validate synthetic serial test results. Return only named checks and timings."""
import json
import re
from datetime import UTC, datetime
from pathlib import Path

PROFILE = 'GUEST_PROFILE_OK ARM64 4_CORES 64_GiB OFFLINE'
ISOLATED = {
    'arm/setup64': (
        'CLEAN_CARD_CONFIRMED', 'CLEAN_SSH_DEFAULTS', 'DESKTOP_INSTALLED',
        'CARD_TRANSACTION_OK', 'PREPARE_OK',
    ),
    'running/interrupt': (
        'SSH_MANUALLY_RUNNING', 'INTERRUPT_STATE running-disabled', 'GUARDIAN_INACTIVE_BEFORE_MARKER',
        'ACTUAL_SIGKILL_BEFORE_MARKER', 'ExecMainStatus=9', 'SSH_FILES_RESTORED DRIVE_PRESERVED ACCOUNTS_LOCKED',
        'GUARDIAN_NEVER_STARTED', 'EXISTING_SSH_PROCESS_UNCHANGED', 'SSH_ROLLBACK_PASS started immediate', 'INTERRUPTED_INSTALL_PASS',
    ),
    'stopped/interrupt': (
        'SSH_INITIALLY_STOPPED', 'INTERRUPT_STATE stopped-disabled', 'GUARDIAN_INACTIVE_BEFORE_MARKER',
        'ACTUAL_SIGKILL_BEFORE_MARKER',
        'ExecMainStatus=9', 'SSH_FILES_RESTORED DRIVE_PRESERVED ACCOUNTS_LOCKED',
        'GUARDIAN_NEVER_STARTED', 'NO_SSH_LISTENER', 'SSH_ROLLBACK_PASS stopped immediate', 'INTERRUPTED_INSTALL_PASS',
    ),
    'arm/commissioning': (
        'SSH_MANUALLY_RUNNING', 'FRESH_COMMISSION_OK', 'SSH_PID_UNCHANGED', 'DRIVE_SNAPSHOT_VERIFIED',
        'DRIVE_16G_READY', 'SSH_LISTENING', 'ACCOUNTS_READY', 'FULL_INSTALL_PASS',
    ),
    'cleanup/remove': (
        'SSH_MANUALLY_RUNNING', 'SIMULATED_POSTCOMMIT_CLEANUP_ERROR', 'SETUP_REPORTED_CLEANUP_FAILURE',
        'SSH_PID_UNCHANGED', 'FAILED_UNIT_ACCOUNTS_LOCKED', 'GUARDIAN_STILL_ACTIVE', 'CLEANUP_FAULT_PASS',
    ),
    'arm/reboot': (
        'NO_REPLAY', 'INVENTORY_JOB_FINISHED', 'LOCAL_INVENTORY_FRESH', 'DRIVE_SNAPSHOT_VERIFIED',
        'ACCOUNTS_READY', 'LOCAL_WEBSITE_OK', 'FRESH_REBOOT_PASS', 'UNCONFIGURED_UPDATER_SAFE',
        'ACCOUNT_LOCK_RESPECTED', 'PAUSED_BACKUP_STAYED_OFF', 'ENABLED_BACKUP_RESUMED',
        'BACKUP_PREFERENCE_PASS', 'NO_FAILED_CLOUDSTICK_UNITS',
    ),
    'cleanup/reboot': (
        'NO_REPLAY', 'INVENTORY_JOB_FINISHED', 'LOCAL_INVENTORY_FRESH', 'DRIVE_SNAPSHOT_VERIFIED',
        'ACCOUNTS_READY', 'DELAY_VISIBLE', 'TIMEOUT_VISIBLE_LIST_PRESERVED',
        'REFRESH_RECOVERED', 'GUARDIAN_CLEANUP_REBOOT_PASS',
    ),
}
for folder, state in [('running', 'started'), ('stopped', 'stopped')]:
    ISOLATED[folder + '/reboot'] = (
        'SSH_FILES_RESTORED DRIVE_PRESERVED ACCOUNTS_LOCKED', 'GUARDIAN_NEVER_STARTED', 'NO_REPLAY', 'NO_SSH_LISTENER',
        f'SSH_ROLLBACK_PASS {state} reboot', 'RECOVERY_STATE_PERSISTED',
    )
STRESS = {
    f'stress-{number}/stress': (
        'NO_REPLAY', 'INVENTORY_JOB_FINISHED', 'LOCAL_INVENTORY_FRESH', 'DRIVE_SNAPSHOT_VERIFIED',
        'ACCOUNTS_READY', 'NO_FAILED_CLOUDSTICK_UNITS', 'INVENTORY_STRESS_PASS',
    ) for number in range(1, 4)
}


def check_log(text, markers):
    lines = re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', text).splitlines()
    if any(re.search(r'Kernel panic|LAB_INSPECT|TEST_FAILED|CHECK_FAILED|OBSERVATION_ERROR|^STOP |^Traceback ', line)
           for line in lines):
        raise ValueError('Failed or manually resumed guest')
    cursor = 0
    for marker in (PROFILE, *markers):
        cursor = lines.index(marker, cursor) + 1
    if not any('reboot: Power down' in line for line in lines[cursor:]):
        raise ValueError('Missing clean power down')
    report = {'result': 'passed'}
    if 'INVENTORY_JOB_FINISHED' in markers:
        # The cleanup guest forces a separate timeout AFTER this check.
        # Measure the automatic run only. Keep a real first failure visible.
        start = lines.index('INVENTORY_JOB_FINISHED')
        end = lines.index('LOCAL_INVENTORY_FRESH', start)
        interval = lines[start:end]
        times = {}
        for line in interval:
            match = re.fullmatch('ExecMain(Start|Exit)TimestampMonotonic=([0-9]+)', line)
            if match:
                if match[1] in times:
                    raise ValueError('Ambiguous service timing')
                times[match[1]] = int(match[2])
        samples = [line.split() for line in interval if line.startswith('CATALOG_TIMING ')]
        if len(samples) != 1 or len(samples[0]) != 3 or times.keys() != {'Start', 'Exit'}:
            raise ValueError('Missing or duplicate timing sample')
        _, start_us, duration_ms = samples[0]
        catalog = int(start_us)
        elapsed = int(duration_ms)
        if not (0 < times['Start'] <= catalog < times['Exit'] and
                0 <= elapsed * 1000 <= times['Exit'] - catalog):
            raise ValueError('Inventory timings do not match this run')
        report['inventory_seconds'] = round((times['Exit'] - times['Start']) / 1_000_000, 2)
        report['before_catalog_seconds'] = round((catalog - times['Start']) / 1_000_000, 2)
        report['catalog_ms'] = elapsed
        if any('FIRST_INVENTORY_JOB_FAILED' in line or
               ('Failed to start' in line and 'Inventory Publisher' in line) for line in lines[:start]):
            report['result'] = 'recovered after a failure'
    return report


def compare_drive(folder):
    before = (folder / 'drive-before.sha256').read_bytes()
    after = (folder / 'drive-after.sha256').read_bytes()
    if before != after or not re.fullmatch(rb'17179869184 [0-9a-f]{64}\n', before):
        raise ValueError('Drive comparison incomplete or changed')


def verify(lab, scenarios):
    reports = {}
    for scenario, markers in scenarios.items():
        log = lab / (scenario + '.log')
        if log.is_symlink() or log.stat().st_size > 4 * 1024**2:
            raise ValueError('Unexpected result file')
        data = log.read_bytes()
        entry = check_log(data.decode('utf8', 'replace'), markers)
        entry['checked_utc'] = datetime.fromtimestamp(log.stat().st_mtime, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
        if scenario.endswith(('/reboot', '/stress')):
            compare_drive(log.parent)
            entry['identical_drive_bytes'] = 17179869184
        reports[scenario] = entry
    return reports


if __name__ == '__main__':
    print(json.dumps({'isolated': verify(Path.cwd(), ISOLATED), 'stress': verify(Path.cwd(), STRESS)}, indent=2))

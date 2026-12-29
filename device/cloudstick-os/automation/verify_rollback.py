"""Offline guest only. Require both the health process and its explicit pass record."""
import subprocess
import sys
from pathlib import Path


def verify():
    check = subprocess.run([sys.executable, '-ISBu', '/p41/health.py', 'rollback'],
                           stdout=subprocess.PIPE, text=True, timeout=300, check=False)
    print(check.stdout, end='', flush=True)
    outcomes = [line for line in check.stdout.splitlines() if line.startswith('HEALTH_RESULT')]
    if check.returncode or outcomes != ['HEALTH_RESULT PASS']:
        raise SystemExit('ROLLBACK_HEALTH_FAILED')


if __name__ == '__main__':
    if 'cloudstickqa=normal' not in Path('/proc/cmdline').read_text().split():
        raise SystemExit('Virtual Pi fixture required.')
    verify()

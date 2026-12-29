"""Fixed command for a paired Pi with the existing private updater installed."""
import re
import shlex

RECEIVER = '/usr/bin/python3 -ISB /usr/lib/cloudstick-updater/private_review.py --receive'
RESULTS = {
    'confirmed': 'Update verified. The drive may reappear. Reopen CloudStick Home to use the new version.',
    'current': 'The Pi verified that this version is already installed.',
    'recovered': ('The Pi restored the earlier version. The drive may reappear. '
                  'Check update history before trying again.'),
    'waiting': ('The Pi is not ready. Safely eject CloudStick on the computer using it and wait for backups. '
                'Keeping the USB data cable connected requires Pi updater dev18.1.'),
    'busy': 'An update is already running. Wait for it to finish.',
    'replay': 'This revision was already processed. Check update history for the result.',
    'recovery-disabled': 'The Pi needs its startup recovery services before it can update.',
    'recovery-required': ('Recovery needs attention. Keep power connected. Do not use or reconnect the drive. '
                          'Get help before retrying.'),
    'blocked': 'The installed files need review. Check the Pi before updating.',
    'unconfirmed': ('Install result unknown. Keep power connected and leave the drive alone. '
                    'Choose Check now, then Check install.'),
}
SUCCESS = ('confirmed', 'current')

# Runs as the ordinary Pi user. Only the installed updater receives administrator
# rights. Its own signature, revision, idle and recovery checks remain mandatory.
# sudo reads from the controlling terminal. Its stdin is exclusively package bytes.
REVIEW = """import subprocess,sys
sys.path.insert(0,'/usr/lib/cloudstick-updater')
import private_review as review
digest=sys.argv[1]
blob,_,actual=review.inspect_file(review.inbox()/(digest+'.csupdate'))
if actual!=digest:
    raise SystemExit(2)
out=subprocess.run(['/usr/bin/sudo','-k','-p','CloudStick administrator password: ','--',
                    '/usr/bin/python3','-ISB',review.INSTALL,digest],
                   input=blob,stdout=subprocess.PIPE,check=False)
if out.returncode not in (0,1) or out.stdout not in [(k+'\\n').encode() for k in review.RESULTS]:
    raise SystemExit(2)
print('CLOUDSTICK',digest,out.stdout.decode().strip(),flush=True)
raise SystemExit(out.returncode)
"""


def install_command(digest):
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError
    return shlex.join(['/usr/bin/python3', '-ISB', '-c', REVIEW, digest])


# Older updaters treat their sole argument as a file digest. Give them
# an extra argument so they exit at the argv guard before reading stdin.
CHECK = shlex.join(['/usr/bin/sudo', '-k', '-p', 'CloudStick administrator password: ', '--',
                    '/usr/bin/python3', '-ISB', '/usr/lib/cloudstick-updater/private_install.py',
                    '--check', 'result'])


def result(line, code, digest, revision=None):
    if revision is not None:
        for tag in ('confirmed', 'recovered'):
            if code == 0 and line == f'CLOUDSTICK CHECK {digest} {revision} {tag}'.encode():
                return tag
        return 'unconfirmed'
    for tag in RESULTS:
        if line == f'CLOUDSTICK {digest} {tag}'.encode() and code == (0 if tag in SUCCESS else 1):
            return tag
    return 'unconfirmed'

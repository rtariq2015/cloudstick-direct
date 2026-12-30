"""Fixed command for a paired Pi with the existing private updater installed."""
import re
import shlex

from update_plan import partial_step

RECEIVER = '/usr/bin/python3 -ISB /usr/lib/cloudstick-updater/private_review.py --receive'
RESULTS = {
    'confirmed': 'Update verified. The drive may reappear. Reopen CloudStick Home to use the new version.',
    'current': 'The Pi verified that this version is already installed.',
    'low-space': 'Update did not start. Free space on the Pi, then choose the file and select Install on Pi again.',
    'recovered': ('The Pi restored the earlier version. The drive may reappear. '
                  'Check update history before trying again.'),
    'waiting': ('The Pi is not ready. Safely eject CloudStick on the computer using it and wait for backups. '
                'Keeping the USB data cable connected requires Pi updater dev19 or later.'),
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


def message(tag):
    step = partial_step(tag)
    if step:
        return (f'Update paused after revision {step}. The full update is unfinished. '
                'Check free space, safely eject the drive and wait for backups. Choose Review pause.')
    return RESULTS[tag]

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
tag=out.stdout.removesuffix(b'\\n').decode('ascii')
if (out.returncode not in (0,1) or out.stdout!=(tag+'\\n').encode()
        or not (tag in review.RESULTS or (hasattr(review,'update_plan') and review.update_plan.partial_step(tag)))):
    raise SystemExit(2)
print('CLOUDSTICK',digest,out.stdout.decode().strip(),flush=True)
raise SystemExit(out.returncode)
"""


def install_command(digest):
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError
    return shlex.join(['/usr/bin/python3', '-ISB', '-c', REVIEW, digest])


# Both forms have at least two arguments, so even a reader predating
# --check will fail its argument guard before it can read package bytes.
_CHECK = ('/usr/bin/sudo', '-k', '-p', 'CloudStick administrator password: ', '--',
          '/usr/bin/python3', '-ISB', '/usr/lib/cloudstick-updater/private_install.py', '--check')
CHECK = shlex.join([*_CHECK, 'result'])

# Choose the syntax as the ordinary Pi user, before the one administrator
# prompt. Never retry a failed check or pass package metadata to sudo.
SELECT_CHECK = rf"""import os,re,subprocess,sys
digest,revision = sys.argv[1:]
options = dict(env=dict(LC_ALL='C',PATH='/usr/bin:/bin'),stdin=subprocess.DEVNULL,
               stdout=subprocess.PIPE,check=False)
query = subprocess.run(['/usr/bin/dpkg-query','-W','-f=${{Status}} ${{Version}}','cloudstick-updater'],**options)
# A refused removal can leave the desired action as deinstall or purge.
# For a read-only lookup use the actual state. Do not change that selection.
match = re.fullmatch(rb'(?:install|hold|deinstall|purge) ok installed ([0-9][0-9A-Za-z.+:~-]*)',query.stdout)
if query.returncode or not match:
    raise SystemExit(2)
version = match[1].decode('ascii')
if version in ('0.7.1~rc42.16~dev18.1','0.7.1~rc42.16~dev19'):
    request = ['result']
elif subprocess.run(['/usr/bin/dpkg','--compare-versions',version,'ge','0.7.1~rc42.16~dev20'],**options).returncode == 0:
    request = [digest,revision]
else:
    raise SystemExit(2)
os.execv('/usr/bin/sudo', [*{_CHECK!r}, *request])
"""


def check_command(digest, revision):
    if (not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)
            or type(revision) is not int or not 0 < revision < 2**53):
        raise ValueError
    return shlex.join(['/usr/bin/python3', '-ISB', '-c', SELECT_CHECK, digest, str(revision)])


def result(line, code, digest, revision=None):
    if not isinstance(line, bytes):
        return 'unconfirmed'
    tag = line.rsplit(b' ', 1)[-1].decode('ascii', errors='replace')
    if revision is not None:
        if (code == 0 and (tag in ('confirmed', 'recovered', 'low-space') or partial_step(tag, revision))
                and line == f'CLOUDSTICK CHECK {digest} {revision} {tag}'.encode()):
            return tag
        return 'unconfirmed'
    if ((tag in RESULTS or partial_step(tag)) and line == f'CLOUDSTICK {digest} {tag}'.encode()
            and code == (0 if tag in SUCCESS else 1)):
        return tag
    return 'unconfirmed'

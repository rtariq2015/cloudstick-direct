"""Version-independent, bounded CloudStick app paths. Shared by Link and the Pi."""
import re
import subprocess
from pathlib import Path

import release
from release import need

PUBLIC = 'cloudstick-device-arm64-v3'
PRIVATE = 'cloudstick-private-arm64-v3'
CAPABILITY = 'pi-app-arm64-v1'
APPROVAL = {False: Path('/etc/cloudstick-approval.pub'), True: Path('/etc/cloudstick-private-approval.pub')}
MAX_STEPS = 4
MAX_BYTES = len(release.NAMES) * release.LIMIT
MAX_HEADER = 16384


def fields(value, names):
    need(type(value) is dict and set(value) == set(names.split()))


def checksum(value):
    need(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value))


def number(value):
    need(type(value) is int and 0 < value < 2**53)


def partial_step(tag, target=2**53):
    """A progress report names the last verified revision, never the target."""
    if isinstance(tag, str) and re.fullmatch(r'partial-[1-9][0-9]{0,15}', tag):
        step = int(tag[8:])
        if type(target) is int and step < target <= 2**53:
            return step
    return None


def descriptor(value):
    fields(value, 'kit watch core core_sha256 site')
    need(re.fullmatch(r'cloudstick-installer_[0-9][a-zA-Z0-9.+~]{0,61}_all\.deb', value['core']))
    need(type(value['site']) is list and len(value['site']) == 2)
    for h in (value['kit'], value['watch'], value['core_sha256'], *value['site']):
        checksum(h)


def asset_name(item):
    checksum(item['sha256'])
    return item['sha256'] + '.deb'


def assets(body):
    """Deduplicate intermediate releases in a fixed wire order."""
    if 'steps' not in body:
        return {name: body['files'][name] for name in release.NAMES}
    result = {}
    for step in body['steps']:
        for name in release.NAMES:
            item = step['files'][name]
            need(result.setdefault(asset_name(item), item) == item)
    need(sum(x['size'] for x in result.values()) <= MAX_BYTES)
    return result


def side(step, new):
    names = release.NAMES[2:] if new else release.NAMES[:2]
    return (step['after' if new else 'before'], *(step['files'][n] for n in names))


def transition(step):
    fields(step, 'before after files revision')
    number(step['revision'])
    for item in (step['before'], step['after']):
        descriptor(item)
    files = step['files']
    need(type(files) is dict and set(files) == set(release.NAMES))
    for item in files.values():
        fields(item, 'version sha256 size')
        checksum(item['sha256'])
        need(re.fullmatch(r'[0-9][0-9A-Za-z.+~]{0,62}', item['version']))
        need(type(item['size']) is int and 0 < item['size'] <= release.LIMIT)
    for a, b in zip(release.NAMES[:2], release.NAMES[2:], strict=True):
        src, dest = files[a], files[b]
        if src == dest:
            need(a == 'old-helper.deb')
        else:
            need(src['sha256'] != dest['sha256'])
            need(subprocess.run(['/usr/bin/dpkg', '--compare-versions', src['version'], 'lt',
                                 dest['version']], timeout=10, capture_output=True, check=False).returncode == 0)


def schema(body, now, private):
    fields(body, 'channel capability revision issued expires steps')
    need(body['channel'] == (PRIVATE if private else PUBLIC) and body['capability'] == CAPABILITY)
    for field in ('revision', 'issued', 'expires'):
        number(body[field])
    need(body['issued'] <= now < body['expires'] <= body['issued'] + 90 * 86400)
    steps = body['steps']
    need(type(steps) is list and 1 <= len(steps) <= MAX_STEPS)
    prev = None
    for step in steps:
        transition(step)
        if prev is not None:
            need(prev['revision'] < step['revision'] and side(prev, True) == side(step, False))
        prev = step
    need(prev['revision'] == body['revision'])
    assets(body)
    return body


def verify(envelope, publisher, now, private, approval=None):
    """Both keys are locally provisioned. The incoming offer cannot choose them."""
    fields(envelope, 'body signature approval')
    if approval is None:
        from private_bundle import read_file
        approval = read_file(APPROVAL[private], 512, trusted=True).decode('ascii').strip()
    need(approval != publisher)
    channel = PRIVATE if private else PUBLIC
    body = envelope['body']
    release.verify_signature(body, publisher, channel, envelope['signature'])
    release.verify_signature(body, approval, channel + '-approval', envelope['approval'])
    return schema(body, now, private)

"""Send-only delivery and separately confirmed supervised installation."""
import os
import re
import subprocess
from contextlib import nullcontext

import cloudstick_link as link
import install_protocol as protocol
import install_session
import pi_login
import saved_session
import private_bundle as bundle
import release
import remote

HOSTS = install_session.HOSTS
RECEIVER = protocol.RECEIVER
LOGIN_GUIDE = ('Install on Pi lets you sign in with your password in a terminal. '
               'Send only uses a default SSH key or SSH agent. Neither uses a custom SSH configuration.')


def check_file(path):
    try:
        key = bundle.publisher()
    except bundle.ERRORS:
        return None, 'A trusted private publisher needs to be set up on this laptop first.'
    try:
        blob = bundle.read_file(path)
        offer, _ = bundle.verify(blob, key)
        return (blob, offer['revision'], release.digest(blob)), ''
    except bundle.ERRORS:
        return None, 'Could not verify this file. Check the publisher, expiry date and recovery files.'


def host_alias(profile):
    fingerprint = link.fingerprint(profile['cert']).replace(' ', '').lower()
    release.need(re.fullmatch('[0-9a-f]{64}', fingerprint))
    return 'cloudstick-' + fingerprint


def destination(profile):
    alias = host_alias(profile)
    hosts = bundle.read_file(HOSTS, 65536, trusted=True).decode('ascii').splitlines()
    # Only a provisioned entry for this exact TLS pairing is eligible.
    release.need(all(re.fullmatch(r'cloudstick-[0-9a-f]{64} ssh-ed25519 [A-Za-z0-9+/]{68}', line)
                     for line in hosts))
    matches = [line for line in hosts if line.startswith(alias + ' ')]
    release.need(len(matches) == 1)
    return alias, matches[0]


def transmit(ip, alias, blob):
    # A fixed receiver, no shell arguments from the bundle and no password fallback.
    ssh = ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-4',
           '-oBatchMode=yes', '-oConnectionAttempts=1', '-oConnectTimeout=10',
           '-oStrictHostKeyChecking=yes', '-oUpdateHostKeys=no',
           '-oGlobalKnownHostsFile=/dev/null', '-oUserKnownHostsFile=' + str(HOSTS),
           '-oHostKeyAlias=' + alias, '-oHostKeyAlgorithms=ssh-ed25519',
           '-oPreferredAuthentications=publickey', '-oForwardAgent=no',
           '-oClearAllForwardings=yes', '-oControlMaster=no', 'pi@' + ip, RECEIVER]
    env = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}
    if os.environ.get('SSH_AUTH_SOCK'):
        env['SSH_AUTH_SOCK'] = os.environ['SSH_AUTH_SOCK']
    return subprocess.run(ssh, input=blob, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          timeout=100, check=False, env=env)


def hold_reason(last, reviewed=None):
    """The dashboard and the final status check use the same decision."""
    if last is None:
        return ''
    if last.open or last.status in ('interrupted', 'review_required'):
        return 'Finish the task on the Pi in AI access → Review, then choose Check now.'
    if last.status == 'unconfirmed' and last != reviewed:
        return 'The last task has no confirmed result. Check the Pi before sending a file.'
    return ''


def last_transfer(target):
    """Display-only receipt. No file contents, address, profile or login secrets."""
    try:
        saved = link.read(target.with_name('last-delivery.json'))
        current = link.revision(target)
        if not current or saved['pairing'] != list(current) or not re.fullmatch('[0-9a-f]{16}', saved['id']):
            return ''
        if 'install' in saved:
            step = protocol.partial_step(saved['install'], saved.get('revision'))
            if step and saved.get('pause_reviewed') is True:
                return (f"File {saved['id']} paused after revision {step}. "
                        "Choose the same file to continue, or another signed file to replace it.")
            return f"Last install · {saved['id']} · " + protocol.message(saved['install'])
        if saved['received'] is True:
            return f"Last transfer · Pi received {saved['id']}. Check installation on the Pi."
        if saved.get('reviewed') is True:
            return f"Last transfer · You reviewed {saved['id']}. Choose a file for a new update."
        return f"Last transfer · Check the Pi’s inbox for {saved['id']} before retrying."
    except link.FAILURES:
        return ''


REVIEW_TRANSFER = 'Check the last transfer before sending again. Choose Check now, then Review transfer.'
REVIEW_PAUSE = 'Choose Check now, then Review pause before choosing another update.'
INSTALL_HOLDS = ('unconfirmed', 'recovery-required')
NO_TERMINAL = 'Install and Check install need x-terminal-emulator on this laptop.'
INVALID_RECEIPT = 'Check the saved update receipt before continuing.'


ONLINE_HOLD = 'Open Updates and choose Check result before changing the Pi.'


def install_hold(target):
    """An interrupted, durable intent cannot be overwritten by a new transfer."""
    try:
        if os.path.lexists(target.with_name('online-update.json')):
            from hub_client import pending
            if pending(target):
                return ONLINE_HOLD
        saved = link.read(target.with_name('last-delivery.json'))
    except FileNotFoundError:
        return ''
    except link.FAILURES:
        return INVALID_RECEIPT
    if not isinstance(saved, dict) or not isinstance(saved.get('pairing'), list):
        return INVALID_RECEIPT
    if saved['pairing'] != list(link.revision(target) or ()):
        return ''
    if (not isinstance(saved.get('id'), str) or not re.fullmatch('[a-f0-9]{16}', saved['id'])
            or type(saved.get('received')) is not bool):
        return INVALID_RECEIPT
    if 'install' in saved:
        tag = saved['install']
        partial = protocol.partial_step(tag, saved.get('revision'))
        if not saved['received'] or not isinstance(tag, str) or not (tag in protocol.RESULTS or partial):
            return INVALID_RECEIPT
        if tag in INSTALL_HOLDS or partial:
            digest = saved.get('digest')
            revision = saved.get('revision')
            if (not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)
                    or digest[:16] != saved['id'] or type(revision) is not int or not 0 < revision < 2**53):
                return INVALID_RECEIPT
            if partial:
                return '' if saved.get('pause_reviewed') is True else REVIEW_PAUSE
            return protocol.RESULTS[tag]
    elif not saved['received'] and saved.get('reviewed') is not True:
        return REVIEW_TRANSFER
    return ''


def reconcile(target, profile, expected):
    """One user-requested read. Never replay package bytes or acknowledge an unknown result."""
    path = target.with_name('last-delivery.json')
    try:
        with link.profile_lock(target):
            identity = link.revision(target)
            pin = destination(profile)
            saved = link.read(path)
            release.need(identity and saved == expected and saved['install'] in INSTALL_HOLDS
                         and install_hold(target) == protocol.RESULTS[saved['install']]
                         and (pi_login.enabled(target) or install_session.available()))
            # Older receipts have no pin hash. Their exact pairing must still
            # match and have a provisioned host entry for its TLS fingerprint.
            pin_hash = release.digest(pin[1].encode('ascii'))
            release.need(saved.get('pin', pin_hash) == pin_hash)
            paired_status(target, profile, identity, pin)
            if pi_login.enabled(target):
                session = saved_session.connect(target, profile, pin, saved['digest'], saved['revision'])
            else:
                session = install_session.terminal(link.address(profile['ip']), pin[0], saved['digest'],
                                                   revision=saved['revision'])
            with session as transport:
                tag = transport.check()
            release.need(tag in ('confirmed', 'recovered', 'low-space')
                         or protocol.partial_step(tag, saved['revision']))
            paired_status(target, profile, identity, pin)
            release.need(link.read(path) == saved and install_hold(target) == protocol.RESULTS[saved['install']])
            result = dict(saved, install=tag)
            if protocol.partial_step(tag):
                result.update(pin=pin_hash, pause_reviewed=False)
            link.save(path, result)
            return True, last_transfer(target)
    except pi_login.Unavailable:
        return False, pi_login.NOTICE
    except (*link.FAILURES, *bundle.ERRORS):
        return False, ('No matching result verified. Check recovery on the Pi. '
                       'Older updaters may lack the file record. Nothing was sent or installed.')


def acknowledge_pause(target, profile, expected):
    """Allow another selection, without changing progress or authorizing installation."""
    path = target.with_name('last-delivery.json')
    with link.profile_lock(target):
        saved = link.read(path)
        release.need(saved == expected and remote.profile(target) == profile
                     and install_hold(target) == REVIEW_PAUSE
                     and saved['pin'] == release.digest(destination(profile)[1].encode('ascii')))
        link.save(path, dict(saved, pause_reviewed=True))


def acknowledge_transfer(target, profile, expected):
    # Human review of an uncertain *delivery* only. No authority to clear an
    # install hold, send a file, or turn an unknown result into a success.
    path = target.with_name('last-delivery.json')
    with link.profile_lock(target):
        saved = link.read(path)
        release.need(remote.profile(target) == profile and install_hold(target) == REVIEW_TRANSFER
                     and saved == expected and 'install' not in saved and saved['received'] is False)
        link.save(path, dict(saved, reviewed=True))


def paired_status(target, profile, identity, pin):
    release.need(remote.profile(target) == profile and link.revision(target) == identity)
    with remote.session(target, profile) as request:
        release.need(remote.STATUS in remote.capabilities(request))
        pending = remote.request_state(remote.call(request, remote.STATUS))
    release.need(remote.profile(target) == profile and link.revision(target) == identity
                 and destination(profile) == pin)
    return pending


def check_ready(target, profile, reviewed, identity, pin):
    pending = paired_status(target, profile, identity, pin)
    reason = hold_reason(pending, reviewed)
    if not reason and reviewed is not None and pending != reviewed:
        reason = 'Task status changed. Choose Check now.'
    return reason


def send(target, profile, selected, *, reviewed=None):
    return _deliver(target, profile, selected, reviewed, None)


def install(target, profile, selected, *, reviewed, progress):
    """Only the laptop confirmation dialog may call this path. Never exposed to MCP."""
    return _deliver(target, profile, selected, reviewed, progress)


def _deliver(target, profile, selected, reviewed, progress):
    blob, revision, digest = selected
    supervised = progress is not None
    if supervised and not pi_login.enabled(target) and not install_session.available():
        return False, NO_TERMINAL
    try:
        offer, _ = bundle.verify(blob, bundle.publisher())
        release.need(offer['revision'] == revision and release.digest(blob) == digest)
        ip = link.address(profile['ip'])
        pin = destination(profile)
    except bundle.ERRORS:
        return False, 'Check the signed file and the trusted SSH identity for this pairing. No transfer started.'
    started = received = installing = False
    try:
        with link.profile_lock(target):
            identity = link.revision(target)
            release.need(identity is not None)
            reason = install_hold(target) or check_ready(target, profile, reviewed, identity, pin)
            if reason:
                return False, 'No transfer started. ' + reason
            saved = pi_login.enabled(target)
            if supervised:
                progress('Using saved Pi login…' if saved else
                         'Sign in on the laptop. Enter your Pi password only in the terminal.')
            if saved:
                session = saved_session.connect(target, profile, pin, digest)
            else:
                session = install_session.terminal(ip, pin[0], digest) if supervised else nullcontext()
            with session as transport:
                if supervised or saved:
                    reason = check_ready(target, profile, reviewed, identity, pin)
                    if reason:
                        return False, 'No transfer started. ' + reason
                    if supervised:
                        progress('Sending the signed file and checking its receipt…')
                receipt = target.with_name('last-delivery.json')
                record = {'pairing': list(identity), 'id': digest[:16], 'received': False}
                link.save(receipt, record)
                release.need(link.revision(target) == identity)
                started = True
                done = transport.transfer(blob) if supervised or saved else transmit(ip, pin[0], blob)
                release.need(remote.profile(target) == profile and link.revision(target) == identity
                             and done.returncode == 0 and done.stdout == (digest + '\n').encode('ascii'))
                record['received'] = True
                link.save(receipt, record)
                received = True
                if supervised:
                    # Recheck after sign-in and upload. A receipt is never approval.
                    reason = check_ready(target, profile, reviewed, identity, pin)
                    if reason:
                        return False, 'File received. Installation stopped. ' + reason
                    progress('File verified. Installing and checking the result…' if saved else
                             'File verified. Approve in the terminal if asked. Installing and checking the result…')
                    record.update(install='unconfirmed', digest=digest, revision=revision,
                                  pin=release.digest(pin[1].encode('ascii')))
                    link.save(receipt, record)
                    release.need(link.revision(target) == identity)
                    installing = True
                    tag = transport.install()
                    release.need((tag in protocol.RESULTS or protocol.partial_step(tag, revision))
                                 and link.revision(target) == identity
                                 and remote.profile(target) == profile and destination(profile) == pin)
                    link.save(receipt, dict(record, install=tag))
                    return tag in protocol.SUCCESS, protocol.message(tag)
        return True, ('File received. On the Pi, open CloudStick – Review update and choose the file '
                      f'starting with {digest[:16]}. Installation still needs your approval there.')
    except pi_login.Unavailable:
        return False, protocol.RESULTS['unconfirmed'] if installing else pi_login.NOTICE
    except (*link.FAILURES, *bundle.ERRORS):
        if installing:
            return False, protocol.RESULTS['unconfirmed']
        if received:
            return False, 'File received. Installation stopped before approval. Check the Pi.'
        if not started:
            return False, ('No transfer started. Check your terminal, pairing and Pi status. Choose Check now.'
                           if supervised else 'No transfer started. Check the pairing, laptop storage and Pi status. Choose Check now.')
        return False, 'Delivery unconfirmed. Check the Pi’s inbox before retrying. ' + LOGIN_GUIDE

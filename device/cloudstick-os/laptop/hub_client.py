"""One selected device, one confirmed offer. Link never receives a Pi installer."""
import os
import secrets
import shlex
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated or len(sys.argv) != 2:
        raise SystemExit(2)
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloudstick_link as link
import delivery
import install_session as session
import pi_login
import saved_session
from hub_protocol import ACTIVE, SCRIPT, Reply, identifier, version

from release import digest, need


class SignInStopped(ValueError):
    """The terminal ended before a command could be sent."""


class IdentityUnavailable(ValueError):
    """The paired device has no usable, verified SSH entry."""


@dataclass(frozen=True)
class Offer:
    reply: Reply
    identity: tuple
    host: str
    expires: float


def command(parts):
    if len(parts) == 3 and parts[0] == 'start':
        identifier(parts[1])
        identifier(parts[2], 64)
    elif len(parts) == 2 and parts[0] == 'result':
        identifier(parts[1])
    else:
        need(parts == ['check'])
    fixed = shlex.join(['/usr/bin/sudo', '-k', '-p', 'CloudStick administrator password: ',
                        '--', '/usr/bin/python3', '-ISB', SCRIPT, *parts])
    # Older cards have no hub entry. Read only the two installed package versions there.
    if parts == ['check']:
        return (f'if test -f {SCRIPT}; then exec {fixed}; else '
                'set -- $(/usr/bin/dpkg-query -W -f=\'${Version} \' cloudstick-first-setup) '
                '$(/usr/bin/dpkg-query -W -f=\'${Version} \' cloudstick-installer); '
                'test "$#" = 2 && printf "CLOUDSTICK HUB1 missing %s %s - -\\n" "$1" "$2"; fi')
    return fixed


def supervise(path):
    need(os.isatty(0) and os.isatty(2) and path.parent.parent == session.runtime() and path.name == 'link')
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
        peer.settimeout(150)
        peer.connect(str(path))
        session.check_peer(peer)
        ip, alias = peer.recv(192).decode('ascii').split()
        control = str(path.parent / 'ssh')
        login = session.connection(control, ip, alias)
        print('CloudStick Link  |  Pi updates\nSign in to your Pi here. Keep this window open.', flush=True)
        with subprocess.Popen(login, env=session.environment(), stdout=subprocess.DEVNULL) as master:
            try:
                if not session.connected(master, control, ip, peer):
                    return
                peer.sendall(b'ready')
                parts = peer.recv(160).decode('ascii').split()
                action = command(parts)
                need(master.poll() is None)
                args = session.channel(control, ip)
                raw, code = session.prompt([*args[:-1], '-tt', args[-1], action])
                need(code == 0 and raw)
                Reply.parse(raw, job=parts[1] if len(parts) > 1 else None)
                peer.sendall(raw)
                peer.settimeout(2500)
                peer.recv(1)  # Keep just this master alive until observation stops.
            finally:
                if master.poll() is None:
                    master.terminate()


@contextmanager
def connect(target, profile, pin):
    if pi_login.enabled(target):
        with saved_session.connect(target, profile, pin) as transport:
            def call(parts):
                raw, code = transport.admin(command(parts))
                need(code == 0)
                return raw
            yield call, transport.args
    else:
        ip = link.address(profile['ip'])
        with ExitStack() as terminal:
            try:
                peer, control = terminal.enter_context(session.terminal_peer(Path(__file__).resolve()))
                peer.sendall(f'{ip} {pin[0]}'.encode('ascii'))
                ready = peer.recv(64)
            except (OSError, subprocess.SubprocessError) as exc:
                raise SignInStopped from exc
            if ready != b'ready':
                raise SignInStopped

            def request(parts):
                command(parts)
                peer.settimeout(600)
                peer.sendall(' '.join(parts).encode('ascii'))
                return peer.recv(256)

            yield request, session.channel(control, ip)


def observe(args, job):
    action = shlex.join(['/usr/bin/python3', '-ISB', SCRIPT, 'observe', identifier(job)])
    output = subprocess.run([*args[:-1], '-T', args[-1], action], env=session.environment(),
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=20, check=True).stdout
    return Reply.parse(output.removesuffix(b'\n'), job=job)


def pending(target):
    try:
        item = link.read(target.with_name('online-update.json'))
    except FileNotFoundError:
        return None
    need(type(item) is dict and isinstance(item.get('pairing'), list))
    if item['pairing'] != list(link.revision(target) or ()):
        return None
    identifier(item['job'])
    identifier(item['host'], 64)
    version(item['target'])
    if 'result' in item:
        need(isinstance(item['result'], str))
        result = Reply.parse(item['result'].encode('ascii'), job=item['job'])
        need(result.state != 'confirmed' or result.desktop == item['target'])
        need(result.state not in ACTIVE)
        if result.state not in ('unavailable', 'recovery'):
            return None
    return item


def run(target, profile, offer, report, stop):
    """Read the last job first on ambiguous delivery. Never submit a second start."""
    with link.profile_lock(target):
        identity = link.revision(target)
        try:
            pin = delivery.destination(profile)
        except delivery.bundle.ERRORS as exc:
            raise IdentityUnavailable from exc
        host = digest(pin[1].encode('ascii'))
        need(identity is not None)
        old = pending(target)
        if old:
            need(not offer and old['host'] == host)

        def guard():
            need(not stop.is_set() and link.read(target) == profile and link.revision(target) == identity)
            need(delivery.destination(profile) == pin and pending(target) == old)
            if not old:
                need(not delivery.install_hold(target))
                need(not delivery.check_ready(target, profile, None, identity, pin))
            if offer:
                need(offer.identity == identity and offer.host == host and offer.expires > time.monotonic())
                need(offer.reply.state == 'available')
                offer.reply.wire()

        guard()
        with connect(target, profile, pin) as (request, args):
            guard()
            if old is None and not offer:
                answer = Reply.parse(request(['check']))
                need(answer.desktop != '-' or answer.state not in ('current', 'unsupported', 'missing'))
                need(link.revision(target) == identity and delivery.destination(profile) == pin)
                return Offer(answer, identity, host, time.monotonic() + 300)
            path = target.with_name('online-update.json')
            if old:
                item = old
                parts = ['result', old['job']]
            else:
                item = {'pairing': list(identity), 'job': secrets.token_hex(16),
                        'target': offer.reply.target, 'host': host}
                parts = ['start', item['job'], offer.reply.key]
                link.save(path, item)
            job = item['job']
            answer = Reply.parse(request(parts), job=job)
            deadline = time.monotonic() + 40 * 60
            while answer.state in ACTIVE:
                report(answer)
                if stop.wait(5) or time.monotonic() >= deadline:
                    raise TimeoutError
                answer = observe(args, job)
            need(answer.state != 'confirmed' or answer.desktop == item['target'])
            need(link.revision(target) == identity and link.read(path) == item)
            link.save(path, dict(item, result=answer.wire().decode('ascii')))
            return Offer(answer, identity, host, 0)


if __name__ == '__main__':
    try:
        supervise(Path(sys.argv[1]))
    except (*link.FAILURES, subprocess.SubprocessError):
        raise SystemExit(1) from None

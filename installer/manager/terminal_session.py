"""Byte-only, single-use OpenSSH PTY owner; no Qt, terminal parsing or persistence.

create() reads only the supplied registry/routes. An optional agent_resolver must
be the caller's approved ssh_context.resolve_context (tests use a disposable
agent). Without it, identity files and agents are disabled. No default user key
is read. SSH login passwords flow only through existing external forced ASKPASS.

Nonblocking UI API: start(), send(bytes)->bool (atomic bounded acceptance),
resize(cols, rows)->bool (coalesced), output()->Output|None, acknowledge(sequence)
->bool, events()->tuple[Status,...], status()->Status, close()/cancel(). Output
returns the same chunk until acknowledged; its bytes count against HIGH_WATER.
Acknowledge only after the renderer consumed it. wait(0) is a nonblocking cleanup
query suitable for the UI; positive waits (at most10seconds) must stay off its
thread. Creation can do local I/O.

Status never infers authentication from bytes, banners, exit code or process
liveness. 'unconfirmed' means process started, not authenticated. Output remains
untrusted even when it looks like OpenSSH diagnostics. No auto reconnect.
"""
import errno
import importlib.util
import fcntl
import os
import re
import secrets
import select
import shlex
import signal
import struct
import subprocess
import termios
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from device_integration import identity_context
from device_registry import fingerprint, validate_name, validate_public_key
from ssh_auth import CHOICES, KEY, PASSWORD, password_environment, probe_arguments
from ssh_connection import ConnectionBlocked

HIGH_WATER = 1024 * 1024
CHUNK = 32768
INPUT_LIMIT = 65536
DRAIN_SECONDS = 2.0
TERM_SECONDS = 0.3
FILEN_SIGN_IN = (
    "/usr/bin/sudo /usr/bin/python3 -I -B "
    "/usr/lib/cloudstick-installer/setup/privileged_helper.py authenticate-filen-ssh"
)
FILEN_BACKUP = (
    "/usr/bin/sudo /usr/bin/python3 -I -B "
    "/usr/lib/cloudstick-installer/setup/privileged_helper.py activate-filen-ssh"
)
GRAPHICAL_ACCOUNT_COMMAND = (
    'SUDO_ASKPASS=/usr/lib/cloudstick-installer/setup/account_askpass.py '
    '/usr/bin/sudo -A -- /usr/bin/python3 -I -B '
    '/usr/lib/cloudstick-installer/setup/privileged_helper.py '
)
ACCOUNT_ACTIONS = ('guide-filen', 'guide-check', 'guide-sample', 'guide-private', 'guide-website')
GRAPHICAL_PURPOSES = frozenset({'tailscale-graphical', 'public-graphical', *ACCOUNT_ACTIONS})
SAMPLE_PROMPT = b'CS-SAMPLE-ADMIN-1 '
# Run unprivileged in the same SSH session, before the administrator prompt.
# The installed helper must still repeat its full guard after authentication.
SAMPLE_PREFLIGHT = """from pathlib import Path
try:
    controllers = list(Path('/sys/class/udc').iterdir())
    ready = controllers and all(
        (controller / 'state').read_text(encoding='ascii').strip() == 'not attached'
        for controller in controllers
    )
except (OSError, UnicodeError):
    ready = False
if not ready:
    print('\\nCS-ACCOUNT-1 {"code":"account-error","value":"usb-detach"}', flush=True)
    raise SystemExit(1)
"""
GUIDED_COMMANDS = {**{name: GRAPHICAL_ACCOUNT_COMMAND + name for name in ACCOUNT_ACTIONS if name != 'guide-sample'},
                   'guide-sample': '/usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py guide-sample',
                   'tailscale-graphical': GRAPHICAL_ACCOUNT_COMMAND + 'authenticate-tailscale-gui-ssh',
                   'public-graphical': GRAPHICAL_ACCOUNT_COMMAND + 'activate-funnel-gui-ssh',
                   'filen-signin': FILEN_SIGN_IN, 'filen-backup': FILEN_BACKUP,
                   'tailscale-signin': '/usr/bin/sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py authenticate-tailscale-ssh',
                   'filen-folder': '/usr/bin/sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py prepare-filen-folder-ssh',
                   'public-website': '/usr/bin/sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py activate-funnel-ssh'}



@dataclass(frozen=True)
class FrozenContext:
    name: str
    mode: str
    endpoint: object
    identity: tuple
    public_key: str
    authentication: str
    agent: tuple | None
    environment: tuple
    purpose: str = 'shell'


@dataclass(frozen=True)
class Output:
    sequence: int
    data: bytes


@dataclass(frozen=True)
class Status:
    state: str
    code: str | None
    returncode: int | None
    queued_output: int
    queued_input: int
    output_incomplete: bool
    authentication: str = 'unconfirmed'


def existing_agent_context():
    """Lazy native-only reuse of the existing readiness helper on explicit connect.

    No call at startup; no private path or identity count goes to QML/WebChannel.
    The transport invokes this again before spawn to revalidate frozen context.
    """
    path = Path(__file__).resolve().parents[2] / 'tools' / 'ssh_context.py'
    spec = importlib.util.spec_from_file_location('cloudstick_terminal_ssh_context', path)
    if spec is None or spec.loader is None:
        raise RuntimeError('Existing SSH context helper unavailable')
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except OSError:
        raise RuntimeError('Existing SSH context helper unavailable') from None
    try:
        if module.check_context().get('status') != 'ready':
            raise RuntimeError('Existing SSH context unavailable')
        return module.resolve_context()
    except (OSError, module.ContextError):
        raise RuntimeError('Existing SSH context unavailable') from None


def terminal_arguments(device, known_hosts, authentication, agent=None, *, purpose='shell', sample_nonce=None):
    """Reuse the probe's password transform, without widening selected_probe."""
    if authentication not in CHOICES or known_hosts is None or purpose not in ('shell', *GUIDED_COMMANDS):
        raise ConnectionBlocked('Invalid terminal authentication')
    args = probe_arguments(device, known_hosts,
                           object() if authentication == PASSWORD else None)
    args[args.index('-T')] = '-tt'
    options = ['EscapeChar=none', 'PermitLocalCommand=no', 'ProxyCommand=none',
               'ProxyJump=none', 'ForwardX11Trusted=no', 'Tunnel=no',
               'ControlPersist=no', 'IdentityFile=none']
    if authentication == KEY:
        options += ['PreferredAuthentications=publickey', 'PubkeyAuthentication=yes',
                    'IdentityAgent=' + (agent[0] if agent else 'none')]
    index = args.index('--')
    args[index:index] = [part for option in options for part in ('-o', option)]
    if purpose == 'guide-sample':
        # sudo reads directly from the allocated terminal. Delimit its explicit
        # prompt even after a banner, and require the enrolled login via %p.
        if not isinstance(sample_nonce, str) or not re.fullmatch('[0-9a-f]{32}', sample_nonce):
            raise ConnectionBlocked('Missing sample authentication context')
        prompt = '\n' + SAMPLE_PROMPT.decode('ascii') + sample_nonce + ' %p\n'
        args.append('/usr/bin/python3 -I -B -c ' + shlex.quote(SAMPLE_PREFLIGHT)
                    + ' && exec /usr/bin/sudo -k -p ' + shlex.quote(prompt) + ' -- ' + GUIDED_COMMANDS[purpose])
    elif purpose in GUIDED_COMMANDS:
        args.append(GUIDED_COMMANDS[purpose])
    return ['/usr/bin/setsid', '--ctty', *args]


def _dimensions(cols, rows):
    return (type(cols) is int and type(rows) is int
            and 1 <= cols <= 1000 and 1 <= rows <= 1000)


class TerminalSession:
    """One explicit start, worker, PTY and lifecycle owner per frozen device."""

    @classmethod
    def create(cls, routes, name, *, mode, authentication=KEY, approved=False,
               agent_resolver=None, theme='Light', cols=80, rows=24, purpose='shell'):
        if os.geteuid() == 0 or approved is not True:
            raise ConnectionBlocked('Explicit unprivileged session approval required')
        validate_name(name)
        if mode not in ('local', 'tailscale') or authentication not in CHOICES:
            raise ConnectionBlocked('Explicit terminal route/authentication required')
        if purpose not in ('shell', *GUIDED_COMMANDS):
            raise ConnectionBlocked('Unsupported guided account action')
        if not _dimensions(cols, rows):
            raise ValueError('Invalid terminal dimensions')
        candidates = routes.candidates(name, mode)
        if len(candidates) != 1 or candidates[0][0] != mode:
            raise ConnectionBlocked('Ambiguous terminal route')
        record = routes.registry.get(name)
        key = validate_public_key(record['public_key'])
        if fingerprint(key) != record['fingerprint']:
            raise ConnectionBlocked('Invalid enrolled identity')
        agent = agent_resolver() if authentication == KEY and agent_resolver else None
        if agent is not None:
            agent = tuple(agent)
            if (len(agent) != 2 or not isinstance(agent[0], str)
                    or not agent[0].startswith('/') or any(ord(c) < 32 for c in agent[0])):
                raise ConnectionBlocked('Invalid resolved agent context')
        env = (password_environment(theme) if authentication == PASSWORD else
               {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8'})
        env['TERM'] = 'xterm-256color'
        if authentication == PASSWORD:
            env['CLOUDSTICK_ASKPASS_PURPOSE'] = 'account' if purpose in ACCOUNT_ACTIONS else 'interactive-terminal'
            env['CLOUDSTICK_ASKPASS_DEVICE'] = name
        if agent:
            env['SSH_AUTH_SOCK'] = agent[0]
        frozen = FrozenContext(name, mode, candidates[0][1],
                               identity_context(routes.registry, routes, name, mode),
                               key, authentication, agent, tuple(sorted(env.items())), purpose)
        return cls(routes, frozen, agent_resolver, theme, cols, rows)

    def __init__(self, routes, context, resolver, theme, cols, rows):
        self._routes, self._context = routes, context
        self._sample_nonce = secrets.token_hex(16) if context.purpose == 'guide-sample' else None
        self._resolver, self._theme = resolver, theme
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._started = False
        self._state, self._code, self._returncode = 'created', None, None
        self._out, self._input, self._events = deque(), bytearray(), deque()
        self._queued, self._sequence = 0, 0
        self._size, self._incomplete = (cols, rows), False

    @property
    def context(self):
        return self._context

    def matches_sample_prompt(self, line):
        if self._sample_nonce is None:
            return False
        expected = self._sample_nonce + ' ' + self._context.endpoint.username
        return line == SAMPLE_PROMPT + expected.encode('ascii')

    def _snapshot(self):
        return Status(self._state, self._code, self._returncode, self._queued,
                      len(self._input), self._incomplete)

    def _transition(self, state, code=None):
        with self._lock:
            self._state, self._code = state, code
            # At most six transitions per single-use owner; no output events.
            self._events.append(self._snapshot())

    def status(self):
        with self._lock:
            return self._snapshot()

    def events(self):
        with self._lock:
            result = tuple(self._events)
            self._events.clear()
            return result

    def start(self):
        with self._lock:
            if self._started or self._stop.is_set():
                return False
            self._started = True
            self._state = 'starting'
            self._events.append(self._snapshot())
            self._thread = threading.Thread(target=self._run, name='terminal-session', daemon=False)
            try:
                self._thread.start()
            except RuntimeError:
                self._thread = None
                self._state, self._code = 'error', 'SESSION_UNAVAILABLE'
                self._events.append(self._snapshot())
                return False
            return True

    def send(self, data):
        if not isinstance(data, bytes) or not data or len(data) > CHUNK:
            return False
        with self._lock:
            if (self._state not in ('starting', 'unconfirmed') or self._stop.is_set()
                    or len(self._input) + len(data) > INPUT_LIMIT):
                return False
            self._input.extend(data)
            return True

    def resize(self, cols, rows):
        if not _dimensions(cols, rows):
            return False
        with self._lock:
            if self._stop.is_set() or self._state in ('disconnected', 'error'):
                return False
            self._size = cols, rows
            return True

    def output(self):
        with self._lock:
            return self._out[0] if self._out else None

    def acknowledge(self, sequence):
        with self._lock:
            if type(sequence) is not int or not self._out or self._out[0].sequence != sequence:
                return False
            self._queued -= len(self._out.popleft().data)
            return True

    def close(self):
        with self._lock:
            self._stop.set()
            if not self._started and self._state == 'created':
                self._state = 'disconnected'
                self._events.append(self._snapshot())

    cancel = close

    def wait(self, timeout=0):
        if type(timeout) not in (int, float) or not 0 <= timeout <= 10:
            raise ValueError('Invalid wait bound')
        with self._lock:
            thread = self._thread
        if thread:
            thread.join(timeout)
            return not thread.is_alive()
        return True

    def _revalidate(self, device, known_hosts):
        c = self._context
        if (self._routes.candidates(c.name, c.mode) != [(c.mode, c.endpoint)]
                or identity_context(self._routes.registry, self._routes, c.name, c.mode) != c.identity
                or self._routes.registry.get(c.name)['public_key'] != c.public_key
                or device != c.endpoint
                or Path(known_hosts).read_bytes() != ('cloudstick-enrolled ' + c.public_key + '\n').encode()):
            raise ConnectionBlocked('Terminal context changed')
        if c.agent is not None and tuple(self._resolver()) != c.agent:
            raise ConnectionBlocked('Terminal agent context changed')
        if c.authentication == PASSWORD:
            env = password_environment(self._theme)
            env['TERM'] = 'xterm-256color'
            env['CLOUDSTICK_ASKPASS_PURPOSE'] = 'account' if c.purpose in ACCOUNT_ACTIONS else 'interactive-terminal'
            env['CLOUDSTICK_ASKPASS_DEVICE'] = c.name
            if tuple(sorted(env.items())) != c.environment:
                raise ConnectionBlocked('Terminal authentication context changed')

    def _run(self):
        try:
            if not self._stop.is_set():
                self._routes.registry.inspect_with_endpoint(
                    self._context.name, self._inside_trust, endpoint=self._context.endpoint)
            if self.status().state != 'error':
                status = self.status()
                if status.output_incomplete and not self._stop.is_set():
                    self._transition('error', 'OUTPUT_INCOMPLETE')
                elif status.returncode not in (None, 0) and not self._stop.is_set():
                    self._transition('error', 'PROCESS_EXIT')
                else:
                    self._transition('disconnected')
        except Exception:  # noqa: BLE001 - sanitize all failures at worker boundary
            self._transition('error', 'SESSION_UNAVAILABLE')
        finally:
            with self._lock:
                self._input.clear()

    @staticmethod
    def _exited(process):
        # Unlike poll()/wait(), this reserves the PID against reuse through cleanup.
        return os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None

    @staticmethod
    def _signal_owned(process, sig):
        # Child is never reaped here. Before setsid, signal only the reserved PID.
        try:
            if os.getpgid(process.pid) == process.pid and os.getsid(process.pid) == process.pid:
                os.killpg(process.pid, sig)
            else:
                os.kill(process.pid, sig)
        except ProcessLookupError:
            pass

    def _cleanup(self, process):
        self._signal_owned(process, signal.SIGTERM)
        deadline = time.monotonic() + TERM_SECONDS
        while time.monotonic() < deadline:
            time.sleep(0.01)
        # Even an exited leader remains reserved; kill owned helper group first.
        self._signal_owned(process, signal.SIGKILL)
        deadline = time.monotonic() + 1
        quarantined = False
        while True:
            try:
                alive = self._group_alive(process)
            except OSError:
                # Fail closed: never release trust/reserved PID on unverifiable
                # cleanup. No additional signals or automatic reconnect.
                alive = True
            if not alive:
                break
            if time.monotonic() >= deadline and not quarantined:
                self._transition('error', 'CLEANUP_UNVERIFIED')
                quarantined = True
            # Kernel D-state or unavailable /proc can prevent proof of cleanup.
            # Keep this worker/trust alive; bounded wait() honestly returns False.
            time.sleep(0.05 if quarantined else 0.01)
        process.wait(timeout=2)
        with self._lock:
            self._returncode = process.returncode

    @staticmethod
    def _group_alive(process):
        """Linux process IDs/state only; no environ, command lines or agent I/O.

        Keep the leader reserved while checking group members, including helpers
        reparented after leader exit. Zombies have terminated and cannot execute.
        The scan is necessary because killpg(0) includes our reserved zombie.
        """
        if os.getpgid(process.pid) != process.pid or os.getsid(process.pid) != process.pid:
            return not TerminalSession._exited(process)
        for entry in Path('/proc').iterdir():
            if not entry.name.isdigit():
                continue
            try:
                member = int(entry.name)
                if os.getpgid(member) != process.pid or os.getsid(member) != process.pid:
                    continue
                fields = (entry / 'stat').read_text().rsplit(')', 1)[1].split()
            except (FileNotFoundError, ProcessLookupError):
                continue
            if (int(fields[2]) == process.pid and int(fields[3]) == process.pid
                    and fields[0] not in ('Z', 'X')):
                return True
        return False

    def _inside_trust(self, device, known_hosts):
        master = slave = None
        process = None
        try:
            master, slave = os.openpty()
            with self._lock:
                size = self._size
            self._winsize(slave, size)
            self._revalidate(device, known_hosts)
            args = terminal_arguments(device, known_hosts, self._context.authentication,
                                      self._context.agent, purpose=self._context.purpose,
                                      sample_nonce=self._sample_nonce)
            if self._stop.is_set():
                return
            process = subprocess.Popen(args, stdin=slave, stdout=slave, stderr=slave,
                                       env=dict(self._context.environment), close_fds=True,
                                       shell=False)
            os.close(slave)
            slave = None
            os.set_blocking(master, False)
            self._transition('unconfirmed')
            self._pump(process, master, size)
        finally:
            try:
                if process is not None:
                    self._transition('closing')
                    self._cleanup(process)
            finally:
                for fd in (master, slave):
                    if fd is not None:
                        os.close(fd)
        # Return only after child/group/helpers and descriptors have been cleaned.

    @staticmethod
    def _winsize(fd, size):
        cols, rows = size
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))

    def _pump(self, process, master, size):
        exit_at = None
        eof_at = None
        eof = False
        while not self._stop.is_set():
            exited = self._exited(process)
            now = time.monotonic()
            if exited and exit_at is None:
                exit_at = now
            if exited and eof:
                return
            if exit_at is not None and now - exit_at >= DRAIN_SECONDS:
                with self._lock:
                    self._incomplete = not eof
                return
            if eof_at is not None and now - eof_at >= DRAIN_SECONDS:
                return
            with self._lock:
                room = HIGH_WATER - self._queued
                pending = bytes(self._input[:CHUNK])
                new_size = self._size
            if size != new_size:
                self._winsize(master, new_size)
                size = new_size
            readable, writable, _ = select.select(
                [master] if room and not eof else [], [master] if pending and not eof else [], [], 0.02)
            if writable:
                try:
                    count = os.write(master, pending)
                    with self._lock:
                        del self._input[:count]
                except BlockingIOError:
                    pass
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    eof = True
            if readable:
                try:
                    data = os.read(master, min(CHUNK, room))
                except BlockingIOError:
                    continue
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    data = b''
                if not data:
                    eof = True
                else:
                    with self._lock:
                        # The published head must stay immutable until ack. The
                        # unpublished tail can coalesce tiny reads to bound object
                        # overhead as well as byte count (at most 66 chunks).
                        if len(self._out) > 1 and len(self._out[-1].data) + len(data) <= CHUNK:
                            tail = self._out.pop()
                            self._out.append(Output(tail.sequence, tail.data + data))
                        else:
                            self._sequence += 1
                            self._out.append(Output(self._sequence, data))
                        self._queued += len(data)
            if eof and eof_at is None:
                # Allow normal exit to become observable before cleanup signals.
                eof_at = time.monotonic()
        with self._lock:
            self._incomplete = not eof

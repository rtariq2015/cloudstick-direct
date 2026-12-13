"""Single-use graphical file manager backend over pinned OpenSSH subsystem stdio.

Only the non-daemon owner performs I/O. Public calls are bounded and nonblocking
(except explicitly documented create/local_listing/wait). No reconnect, SSH engine,
remote exec, key discovery or password handling. Cooperative metadata observations
are not a hostile-account sandbox, remote snapshot or crash-durability guarantee.
"""
import copy
import errno
import os
import posixpath
import queue
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

from device_integration import identity_context
from paramiko import SSHException
from sftp_policy import (
    MAX_ITEMS,
    USB_ROOT,
    Refused,
    WorkspacePolicy,
    absolute,
    entry,
    kind,
    local_chain,
    local_destination,
    local_parent,
    local_stat,
    local_write_parent,
    manifest,
    metadata,
    missing,
    recheck_local_write,
    remote_chain,
    remote_read_source,
    safe_content,
)
from sftp_policy import (
    name as valid_name,
)
from sftp_transfer import (
    CheckedClient,
    Handle,
    Interrupted,
    PipeStream,
    UnknownCommit,
    download,
    upload,
)
from ssh_auth import KEY, PASSWORD, password_environment
from ssh_connection import ConnectionBlocked
from terminal_session import TerminalSession, terminal_arguments

QUEUE_LIMIT = 16
EVENT_LIMIT = 64
# Process-wide serialization across owners bound to the same identity/workspace.
_MUTATIONS = threading.Lock()
_ACTIVE = set()


def check_usb_mount(client):
    """Observe Linux mount metadata only. Never retain or display the raw records."""
    raw = bytearray()
    with Handle(client, '/proc/self/mountinfo') as stream:
        while block := stream.read():
            raw.extend(block)
            if len(raw) > 262144:
                raise Refused('USB storage could not be checked.')
    matches = []
    for line in raw.splitlines():
        left, _, right = line.partition(b' - ')
        fields = left.split()
        if len(fields) >= 6 and fields[4] == USB_ROOT.encode():
            matches.append(fields[3] == b'/' and b'ro' in fields[5].split(b',') and right.startswith(b'vfat '))
        elif len(fields) >= 5 and fields[4].startswith(USB_ROOT.encode() + b'/'):
            raise Refused('Unexpected drive inside USB storage.')
    if matches != [True]:
        raise Refused('The read-only USB drive is unavailable. Check device storage.')


def safe_error(error):
    """Present fixed native failures without paths, diagnostics or cause guesses."""
    if isinstance(error, PermissionError) or (isinstance(error, OSError) and error.errno in (errno.EACCES, errno.EPERM)):
        return dict(code='PERMISSION_DENIED', message='Permission denied by current SSH account or local filesystem; privileges unchanged')
    if isinstance(error, OSError) and error.errno == errno.ENOENT:
        return dict(code='ENTRY_UNAVAILABLE', message='File or folder unavailable; refresh')
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return dict(code='STORAGE_FULL', message='Storage full on remote or local filesystem; free space before a fresh explicit retry')
    if isinstance(error, UnicodeError):
        return dict(code='INVALID_UTF8', message='Invalid UTF-8 name refused')
    if isinstance(error, Refused):
        # Refused is raised only with local policy literals, never server text.
        return dict(code='OPERATION_REFUSED', message=str(error))
    if isinstance(error, ConnectionBlocked):
        return dict(code='CONTEXT_CHANGED', message='Enrolled session context changed or unavailable; verify the selected route, sign-in method and enrolled identity')
    if isinstance(error, (EOFError, Interrupted, ConnectionError, SSHException)):
        return dict(code='CONNECTION_INTERRUPTED', message='SSH/SFTP connection interrupted; completed entries remain. Inspect unverified outcomes before a fresh explicit retry')
    return dict(code='OPERATION_REFUSED', message='File operation failed safely')


def local_listing(path):
    absolute(path)
    # Browsing exposes metadata only, never content. Refuse undecodable names.
    fd = local_parent(posixpath.join(path, '.listing'))
    try:
        result = []
        for child in os.listdir(fd):
            valid_name(child)
            if len(result) >= MAX_ITEMS:
                raise Refused('Directory entry limit exceeded')
            info = os.stat(child, dir_fd=fd, follow_symlinks=False)
            result.append(entry(posixpath.join(path, child), info))
        return {'path': path, 'entries': result}
    finally:
        os.close(fd)


def sftp_arguments(device, known_hosts, authentication, agent=None):
    args = terminal_arguments(device, known_hosts, authentication, agent)[2:]
    args[args.index('-tt')] = '-T'
    args.insert(args.index('--'), '-s')
    return [*args, 'sftp']


@dataclass(frozen=True)
class Plan:
    id: str
    operation: str
    sources: tuple
    destination: str
    items: tuple
    targets: tuple
    observations: tuple
    chains: tuple
    local_chains: tuple
    grant: int
    conflict: str
    conflicts: tuple
    total: int


class FileSession:
    @classmethod
    def create(cls, routes, name, *, mode, authentication=KEY, approved=False,
               agent_resolver=None, theme='Light'):
        # Reuse existing frozen-context validation, not a second SSH engine.
        base = TerminalSession.create(routes, name, mode=mode, authentication=authentication,
                                      approved=approved, agent_resolver=agent_resolver, theme=theme)
        context = base.context
        env = dict(context.environment)
        env.pop('TERM', None)
        if authentication == PASSWORD:
            env['CLOUDSTICK_ASKPASS_PURPOSE'] = 'sftp-session'
        context = replace(context, environment=tuple(sorted(env.items())))
        return cls(routes, context, agent_resolver, theme)

    def __init__(self, routes, context, resolver, theme):
        self._routes, self._context, self._resolver, self._theme = routes, context, resolver, theme
        self.generation = uuid.uuid4().hex
        self._lock = threading.RLock()
        self._stop, self._cancelled = threading.Event(), threading.Event()
        self._thread, self._process = None, None
        self._started, self._returncode = False, None
        self._state, self._code = 'created', None
        self._events, self._plans = [], {}
        self._requests = queue.Queue(QUEUE_LIMIT)
        self._pending_confirms = {}
        self._batch_terminal = False
        self._home, self._workspace = '', ''
        self._grant, self._writable = 0, False
        self._active_job = self._batch_job = None
        self._active_mutation = False
        self._client = self._stream = self._policy = None
        self._known_hosts = None

    @property
    def context(self):
        return self._context

    def status(self):
        with self._lock:
            return {'state': self._state, 'code': self._code, 'writable': self._writable,
                        'workspace': self._workspace, 'home': self._home, 'generation': self.generation}

    def _emit(self, event, **fields):
        deadline = time.monotonic() + 30
        # Freeze on the owner, outside the lock; UI event consumption transfers
        # these detached snapshots without copying a potentially large listing.
        value = copy.deepcopy(dict(event=event, generation=self.generation, **fields))
        while True:
            with self._lock:
                if event == 'job':
                    self._events[:] = [e for e in self._events if not
                                       (e['event'] == 'job' and e['job_id'] == fields['job_id'])]
                if len(self._events) < EVENT_LIMIT - 1:
                    self._events.append(value)
                    return
            # Backpressure on owner only; UI methods never wait for queue room.
            if (threading.current_thread() is not self._thread or self._stop.is_set()
                    or self._cancelled.is_set() or time.monotonic() >= deadline):
                raise Refused('Event queue full; consume events before continuing')
            self._stop.wait(0.05)

    def _transition(self, state, code=None):
        with self._lock:
            self._state, self._code = state, code
            if state != 'ready':
                self._writable = False
            # State replaces prior state events; bounded even during cleanup.
            self._events[:] = [e for e in self._events if e['event'] != 'state']
            if len(self._events) >= EVENT_LIMIT:
                self._events.pop(0)
            self._events.append(dict(event='state', **self.status()))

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
            self._transition('connecting')
            self._thread = threading.Thread(target=self._run, name='sftp-owner', daemon=False)
            try:
                self._thread.start()
            except RuntimeError:
                self._thread = None
                self._transition('error', 'SESSION_UNAVAILABLE')
                return False
            return True

    def request(self, action, **payload):
        # Bound strings/containers before copying or enqueueing untrusted UI input.
        allowed = {'list': {'path'}, 'plan': {'operation', 'sources', 'destination', 'name', 'conflict'},
                   'confirm': {'plan_id', 'approved', 'overwrite'}, 'discard': {'plan_id'}}
        if action not in allowed or set(payload) - allowed[action]:
            return None
        if any(not isinstance(v, (str, bool, list)) for v in payload.values()):
            return None
        for value in payload.values():
            if isinstance(value, str) and len(value) > 4096:
                return None
            if isinstance(value, list) and (len(value) > MAX_ITEMS or any(not isinstance(s, str) or len(s) > 4096 for s in value)):
                return None
        if sum(len(s) for value in payload.values() for s in
               (value if isinstance(value, list) else [value] if isinstance(value, str) else [])) > 65536:
            return None
        with self._lock:
            if self._state != 'ready' or self._stop.is_set() or len(self._events) > EVENT_LIMIT - 4:
                return None
            request_id = uuid.uuid4().hex
            if action == 'discard':
                plan_id = payload.get('plan_id', '')
                if not isinstance(plan_id, str):
                    return None
                self._plans.pop(plan_id, None)
                return request_id
            if action == 'confirm' and (not isinstance(payload.get('plan_id'), str)
                                        or payload['plan_id'] not in self._plans):
                return None
            try:
                self._requests.put_nowait((request_id, action, copy.deepcopy(payload)))
            except queue.Full:
                return None
            if action == 'confirm':
                self._pending_confirms[request_id] = (False, self._plans[payload['plan_id']])
            return request_id

    def cancel(self, job_id):
        with self._lock:
            if isinstance(job_id, str) and job_id in self._pending_confirms:
                self._pending_confirms[job_id] = (True, self._pending_confirms[job_id][1])
                return True
            if not isinstance(job_id, str) or job_id not in (self._active_job, self._batch_job):
                return False
            self._cancelled.set()
            return True

    def revoke_writes(self):
        with self._lock:
            self._grant += 1
            self._writable = False
            if self._active_mutation:
                self._cancelled.set()
            self._transition(self._state, self._code)

    def close(self):
        with self._lock:
            self._stop.set()
            self._grant += 1
            self._writable = False
            if not self._started:
                self._transition('disconnected')

    def wait(self, timeout=0):
        if type(timeout) not in (int, float) or not 0 <= timeout <= 10:
            raise ValueError('Invalid wait bound')
        thread = self._thread
        if thread:
            thread.join(timeout)
            return not thread.is_alive()
        return True

    def password_busy(self):
        with self._lock:
            return self.context.authentication == PASSWORD and self._started and not self.wait(0)

    def _context_check(self):
        c = self.context
        if (self._routes.candidates(c.name, c.mode) != [(c.mode, c.endpoint)]
                or identity_context(self._routes.registry, self._routes, c.name, c.mode) != c.identity
                or self._routes.registry.get(c.name)['public_key'] != c.public_key):
            raise ConnectionBlocked('File session context changed')
        if c.agent is not None and tuple(self._resolver()) != c.agent:
            raise ConnectionBlocked('Agent context changed')
        if c.authentication == PASSWORD:
            env = password_environment(self._theme)
            env['CLOUDSTICK_ASKPASS_PURPOSE'] = 'sftp-session'
            env['CLOUDSTICK_ASKPASS_DEVICE'] = c.name
            if tuple(sorted(env.items())) != c.environment:
                raise ConnectionBlocked('Authentication context changed')
        if self._known_hosts is not None and Path(self._known_hosts).read_bytes() != ('cloudstick-enrolled ' + c.public_key + '\n').encode():
            raise ConnectionBlocked('Pinned trust changed')

    _exited = staticmethod(TerminalSession._exited)
    _signal_owned = staticmethod(TerminalSession._signal_owned)
    _group_alive = staticmethod(TerminalSession._group_alive)
    def _cleanup(self, process):
        try:
            TerminalSession._cleanup(self, process)
        except (OSError, subprocess.TimeoutExpired):
            # Never release the enclosing pinned trust after uncertain cleanup.
            # No new signals/reconnects: reserve PID and quarantine this owner.
            self._transition('error', 'CLEANUP_UNVERIFIED')
            while True:
                try:
                    if not self._group_alive(process):
                        process.wait(timeout=0)
                        self._returncode = process.returncode
                        return
                except (OSError, subprocess.TimeoutExpired):
                    pass
                time.sleep(0.05)


    def _run(self):
        try:
            self._routes.registry.inspect_with_endpoint(self.context.name, self._inside_trust,
                                                       endpoint=self.context.endpoint)
            if self._state != 'error':
                self._transition('disconnected')
        except Exception:  # noqa: BLE001 - worker sanitization boundary; never leak raw exceptions/diagnostics.
            self._transition('error', 'SFTP_SESSION_UNAVAILABLE')
        finally:
            self._plans.clear()
            self._pending_confirms.clear()
            while not self._requests.empty():
                self._requests.get_nowait()

    def _inside_trust(self, device, known_hosts):
        process = None
        self._known_hosts = known_hosts
        try:
            self._context_check()
            if device != self.context.endpoint or self._stop.is_set():
                return
            process = subprocess.Popen(sftp_arguments(device, known_hosts, self.context.authentication,
                                                     self.context.agent),
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       env=dict(self.context.environment), start_new_session=True,
                                       close_fds=True, shell=False, bufsize=0)
            self._process = process
            self._stream = PipeStream(process, self._stop, self._cancelled)
            self._client = CheckedClient(self._stream)
            self._home = absolute(self._client.normalize('.'))
            # Unsafe homes may still be browsed read-only; authorization fails closed.
            self._transition('ready')
            while not self._stop.is_set():
                self._stream.drain()
                if self._exited(process):
                    raise EOFError('SSH exited')
                try:
                    request_id, action, payload = self._requests.get(timeout=0.05)
                except queue.Empty:
                    continue
                try:
                    if action != 'confirm':
                        self._context_check()
                    if action == 'list':
                        self._list(request_id, payload.get('path', ''))
                    elif action == 'plan':
                        self._plan(request_id, **payload)
                    else:
                        self._confirm(request_id, **payload)
                except (Refused, OSError, ValueError, ConnectionBlocked) as error:
                    self._emit('error', request_id=request_id, **safe_error(error))
                    if self._stream.poisoned:
                        raise Interrupted('Interrupted protocol') from error
                finally:
                    with self._lock:
                        self._active_job = self._batch_job = None
                        self._cancelled.clear()
        finally:
            if process is not None:
                self._transition('closing')
                self._cleanup(process)  # Trust remains pinned through helper/group cleanup.
                for stream in (process.stdin, process.stdout, process.stderr):
                    stream.close()
            self._process = None
            self._known_hosts = None

    def _list(self, request_id, path):
        path = absolute(path or self._home)
        if path == USB_ROOT or path.startswith(USB_ROOT + '/'):
            remote_read_source(path)
            check_usb_mount(self._client)
        remote_chain(self._client, path)
        entries = [entry(posixpath.join(path, a.filename), a) for a in self._client.directory(path)]
        if len({e['name'] for e in entries}) != len(entries):
            raise Refused('Duplicate directory names')
        self._emit('listing', request_id=request_id, path=path, entries=entries)

    def _remote_children(self, path):
        remote_chain(self._client, path)
        return [a.filename for a in self._client.directory(path)]

    def _local_children(self, path):
        return [e['name'] for e in local_listing(path)['entries']]

    def _observed(self, path, remote):
        info = missing(self._client.lstat if remote else local_stat, path)
        if info is not None and kind(info) not in ('file', 'directory'):
            raise Refused('Link or special target refused')
        return None if info is None else metadata(info)

    def _local_destination(self, path):
        local_destination(path)
        # The enrolled backend registry is trusted context, never a request field.
        registry = self._routes.registry.directory.resolve()
        target = Path(path)
        if target == registry or registry in target.parents:
            raise Refused('Protected active registry destination')

    def _plan(self, request_id, operation='', sources=None, destination='', name='', conflict='ask'):
        if len(self._plans) >= QUEUE_LIMIT:
            raise Refused('Plan limit reached; discard abandoned plans')
        if operation not in ('authorize', 'upload', 'download', 'mkdir', 'rename', 'delete') or conflict not in ('ask', 'skip', 'keep-both', 'replace'):
            raise Refused('Invalid operation or conflict choice')
        sources = sources or []
        if operation == 'download' and any(path.startswith(USB_ROOT + '/') for path in sources):
            check_usb_mount(self._client)
        items, total, targets, observations, conflicts, chains = (), 0, [], [], [], []
        local_chains = {}
        if operation == 'authorize':
            policy = WorkspacePolicy(self._client)
            if (policy.home != self._home or self._policy is not None and
                    (policy.owner != self._policy.owner or policy.home_binding != self._policy.home_binding)):
                raise Refused('Implicit server-home binding changed; reconnect explicitly')
            destination = policy.workspace
            policy.target(destination, workspace_required=False)
            observations.append((destination, self._observed(destination, True)))
            chains = list(policy.check_home())
            self._policy = policy
        else:
            remote = operation != 'download'
            if remote and not self._writable:
                raise Refused('Explicit workspace authorization is required')
            if operation in ('upload', 'download'):
                absolute(destination)
                safe_content(destination)
                if remote:
                    self._policy.target(destination)
                else:
                    self._local_destination(destination)
                    fd = local_write_parent(posixpath.join(destination, '.destination-check'))
                    os.close(fd)
                    if kind(local_stat(destination)) != 'directory':
                        raise Refused('Local destination must be a real directory')
                if operation == 'download':
                    local_chains.update((p, m[:3] + m[5:7]) for p, m in local_chain(destination))
                if operation == 'upload':
                    items, total = manifest(sources, local_stat, self._local_children)
                else:
                    for source in sources:
                        remote_chain(self._client, posixpath.dirname(absolute(source)))
                    items, total = manifest(sources, self._client.lstat, self._remote_children,
                                            source_rule=remote_read_source)
                roots = {}
                for item in items:
                    root = item.relative.split('/')[0]
                    if root not in roots:
                        candidate = posixpath.join(destination, root)
                        observed = self._observed(candidate, remote)
                        if observed is not None and conflict == 'keep-both':
                            for index in range(1, 101):
                                candidate = posixpath.join(destination, root + f' ({index})')
                                if self._observed(candidate, remote) is None:
                                    break
                            else:
                                raise Refused('Keep Both alternatives exhausted')
                        roots[root] = candidate
                    target = roots[root] + item.relative[len(root):]
                    if not remote:
                        self._local_destination(target)
                    observed = self._observed(target, remote)
                    if observed is not None:
                        conflicts.append(target)
                        if item.type == 'directory' and conflict != 'skip':
                            raise Refused('Directory merges and replacement unavailable')
                    targets.append(target)
                    observations.append((target, observed))
                # Record every existing destination/source parent; directories to
                # be created by this exact manifest are checked when created.
                for item in items:
                    parent = posixpath.dirname(item.source)
                    if operation == 'download':
                        chains.extend(remote_chain(self._client, parent))
                    else:
                        local_chains.update((p, m[:3] + m[5:7]) for p, m in local_chain(parent))
            elif operation == 'mkdir':
                destination = posixpath.join(absolute(destination), valid_name(name))
                self._policy.target(destination)
                if self._observed(destination, True) is not None:
                    raise Refused('Directory already exists')
                targets = [destination]
                observations = [(destination, None)]
            else:
                if len(sources) != 1:
                    raise Refused('Select exactly one source for rename/delete')
                source = absolute(sources[0])
                if source == self._workspace:
                    raise Refused('Workspace itself cannot be renamed or deleted')
                info = self._policy.target(source)
                if info is None:
                    raise Refused('Source is absent')
                if operation == 'delete' and kind(info) == 'directory' and self._client.directory(source):
                    raise Refused('Only empty directories can be deleted')
                observations = [(source, metadata(info))]
                if operation == 'rename':
                    destination = posixpath.join(absolute(destination), valid_name(name))
                    self._policy.target(destination)
                    observed = self._observed(destination, True)
                    if observed is not None and conflict == 'keep-both':
                        original_destination = destination
                        for index in range(1, 101):
                            destination = original_destination + f' ({index})'
                            self._policy.target(destination)
                            observed = self._observed(destination, True)
                            if observed is None:
                                break
                        else:
                            raise Refused('Keep Both alternatives exhausted')
                    if observed is not None:
                        conflicts.append(destination)
                        if conflict != 'skip' and (kind(info) == 'directory' or observed[0] & 0o170000 != 0o100000):
                            raise Refused('Directory replacement unavailable')
                    observations.append((destination, observed))
                    targets = [destination]
        requires = bool(conflicts and conflict == 'replace')
        if requires and operation != 'download' and self._client.extensions.get('posix-rename@openssh.com') != '1':
            raise Refused('Atomic replacement extension unavailable; use Keep Both or Skip')
        if conflicts and conflict == 'ask':
            # Reviewable conflict plan; confirmation still refuses until replanned.
            pass
        plan_id = uuid.uuid4().hex
        plan = Plan(plan_id, operation, tuple(sources), destination, items, tuple(targets),
                    tuple(observations), tuple(dict(chains).items()), tuple(local_chains.items()), self._grant,
                    conflict, tuple(conflicts), total)
        with self._lock:
            self._plans[plan_id] = plan
        self._emit('plan', request_id=request_id, plan_id=plan_id, operation=operation,
                   summary={
                       'authorize': f'Allow changes in this exact private workspace: {destination}',
                       'upload': f'Upload {len(sources)} selected entries to: {destination}',
                       'download': f'Download {len(sources)} selected entries to: {destination}',
                       'mkdir': f'Create folder: {destination}',
                       'rename': f'Rename selected entry to: {destination}',
                       'delete': f'Permanently delete the selected file or empty folder: {sources[0] if sources else ""}. This cannot be undone.',
                   }[operation],
                   destination=destination, item_count=len(items) or 1, total_bytes=total,
                   conflicts=list(conflicts), requires_overwrite=requires)

    def _check(self, plan):
        if self._stop.is_set() or self._cancelled.is_set():
            raise Interrupted('Operation cancelled')
        self._context_check()
        for path, observed in plan.local_chains:
            current = metadata(local_stat(path))
            if current[:3] + current[5:7] != observed:
                raise Refused('Local ancestor changed after planning')
        if plan.operation != 'download':
            if plan.grant != self._grant or (plan.operation != 'authorize' and not self._writable):
                raise Refused('Write grant expired or revoked')
            self._policy.check_home()
            if plan.operation != 'authorize' and self._workspace != self._policy.workspace:
                raise Refused('Workspace grant binding changed')

    def _confirm(self, request_id, plan_id='', approved=False, overwrite=False):
        with self._lock:
            cancelled, accepted_plan = self._pending_confirms.pop(request_id, (False, None))
            self._active_job = self._batch_job = request_id
            self._batch_terminal = False
            plan = self._plans.pop(plan_id, None)
        reported_plan = plan or accepted_plan
        try:
            if cancelled:
                if reported_plan is not None:
                    self._job(request_id, request_id, reported_plan, reported_plan.operation, 'cancelled',
                              0, reported_plan.total, time.monotonic(), 'unverified',
                              detail='Cancelled while queued; no effects')
                return
            self._confirmed(request_id, plan, approved, overwrite)
        except Exception:
            if reported_plan is not None and not self._batch_terminal:
                self._job(request_id, request_id, reported_plan, reported_plan.operation, 'failed',
                          0, reported_plan.total, time.monotonic(), 'unverified',
                          detail='Confirmation refused before execution; no effects')
            raise

    def _confirmed(self, request_id, plan, approved=False, overwrite=False):
        if plan is None or approved is not True:
            raise Refused('An exact single-use explicit confirmation is required')
        if plan.conflicts and (plan.conflict == 'ask' or (plan.conflict == 'replace' and overwrite is not True)):
            raise Refused('Replan conflict choice and explicitly confirm overwrite')
        self._check(plan)
        key = (self.context.public_key, self._policy.workspace if self._policy else '')
        mutation = plan.operation != 'download'
        if mutation:
            with _MUTATIONS:
                if key in _ACTIVE:
                    raise Refused('Another mutation owns this identity/workspace')
                _ACTIVE.add(key)
            with self._lock:
                self._active_mutation = True
        try:
            for path, observed in plan.chains:
                if metadata(self._client.lstat(path)) != observed:
                    raise Refused('Planned remote ancestor changed')
            for path, observed in plan.observations:
                if self._observed(path, plan.operation != 'download') != observed:
                    raise Refused('Plan is stale; review a fresh plan')
            for item in plan.items:
                lstat = local_stat if plan.operation == 'upload' else self._client.lstat
                if metadata(lstat(item.source)) != item.metadata:
                    raise Refused('Transfer manifest is stale')
            # Rebuild to detect newly added children, preserving full frozen manifest.
            if plan.items:
                lstat, children = ((local_stat, self._local_children) if plan.operation == 'upload'
                                   else (self._client.lstat, self._remote_children))
                fresh, _ = manifest(plan.sources, lstat, children, source_rule=(
                    remote_read_source if plan.operation == 'download' else safe_content))
                if set(fresh) != set(plan.items):
                    raise Refused('Transfer tree changed after planning')
            self._execute(request_id, plan)
        finally:
            if mutation:
                with self._lock:
                    self._active_mutation = False
                with _MUTATIONS:
                    _ACTIVE.discard(key)

    def _job(self, request_id, job_id, plan, label, state, count, total, start,
             verification='pending', detail='', sha256=None):
        fields = {'request_id': request_id, 'job_id': job_id, 'batch_id': request_id,
                      'role': 'batch' if job_id == request_id else 'entry', 'operation': plan.operation,
                      'name': label, 'state': state, 'bytes': count, 'total': total,
                      'speed_bps': count / max(time.monotonic() - start, 0.001),
                      'detail': detail, 'verification': verification}
        if sha256 is not None:
            fields['sha256'] = sha256
        if job_id == request_id and state in ('complete', 'skipped', 'failed', 'cancelled', 'unknown'):
            self._batch_terminal = True
        self._emit('job', **fields)

    def _execute(self, request_id, plan):
        client = self._client
        if plan.operation == 'download' and any(path.startswith(USB_ROOT + '/') for path in plan.sources):
            check_usb_mount(client)
        count = 0
        job_id, start = request_id, time.monotonic()
        with self._lock:
            self._active_job = self._batch_job = job_id
        label = posixpath.basename(plan.destination) or plan.operation
        self._job(request_id, job_id, plan, label, 'queued', 0, plan.total, start)
        uncertain = False
        active_item, item_count = None, 0
        completed, skipped = 0, 0
        try:
            self._check(plan)
            if plan.operation == 'authorize':
                if plan.destination != self._policy.workspace:
                    raise Refused('Workspace binding changed')
                self._policy.target(plan.destination, workspace_required=False)
                if plan.observations[0][1] is None:
                    uncertain = True
                    client.mkdir(plan.destination, 0o700)
                    uncertain = False
                self._policy.target(plan.destination)
                with self._lock:
                    if (plan.grant != self._grant or self._stop.is_set()
                            or self._cancelled.is_set()):
                        raise Refused('Write grant expired, revoked or cancelled')
                    self._grant += 1
                    self._writable = True
                    self._workspace = plan.destination
                    self._transition('ready')
            elif plan.operation == 'mkdir':
                self._policy.target(plan.destination)
                uncertain = True
                client.mkdir(plan.destination, 0o700)
                uncertain = False
            elif plan.operation in ('rename', 'delete'):
                source, original = plan.observations[0]
                self._policy.target(source)
                if metadata(client.lstat(source)) != original:
                    raise Refused('Mutation source changed')
                self._check(plan)
                self._job(request_id, job_id, plan, label, 'committing', 0, 0, start)
                try:
                    if plan.operation == 'delete':
                        if kind(client.lstat(source)) == 'directory':
                            if client.directory(source):
                                raise Refused('Directory is no longer empty')
                            client.rmdir(source)
                        else:
                            client.remove(source)
                    else:
                        self._policy.target(plan.destination)
                        if self._observed(plan.destination, True) != plan.observations[1][1]:
                            raise Refused('Rename destination changed before commit')
                        if plan.conflicts and plan.conflict == 'skip':
                            self._job(request_id, job_id, plan, label, 'skipped', 0, 0, start, 'not-applicable')
                            return
                        if plan.conflict == 'replace' and plan.conflicts:
                            client.posix_rename(source, plan.destination)
                        else:
                            client.rename(source, plan.destination)
                except (EOFError, Interrupted, ConnectionError, SSHException) as error:
                    raise UnknownCommit('Mutation outcome unknown') from error
            else:
                skipped_roots = set()
                for item, target in zip(plan.items, plan.targets):
                    active_item, item_count = None, 0
                    self._check(plan)
                    item_job = uuid.uuid4().hex
                    with self._lock:
                        self._active_job = item_job
                    active_item = (item_job, item)
                    root = item.relative.split('/')[0]
                    original = dict(plan.observations)[target]
                    if root in skipped_roots or (original is not None and plan.conflict == 'skip'):
                        skipped_roots.add(root)
                        skipped += 1
                        self._job(request_id, item_job, plan, item.relative, 'skipped', 0,
                                  item.metadata[3] if item.type == 'file' else 0, start, 'not-applicable')
                        active_item = None
                        continue
                    if plan.operation == 'upload':
                        self._policy.target(target)
                    else:
                        self._local_destination(target)
                    if item.type == 'directory':
                        if original is not None:
                            raise Refused('Directory merge unavailable')
                        if plan.operation == 'upload':
                            uncertain = True
                            client.mkdir(target, 0o700)
                            uncertain = False
                        else:
                            fd = local_write_parent(target)
                            try:
                                self._check(plan)
                                self._local_destination(target)
                                recheck_local_write(target, fd)
                                os.mkdir(posixpath.basename(target), 0o700, dir_fd=fd)
                            finally:
                                os.close(fd)
                        self._job(request_id, item_job, plan, item.relative, 'complete', 0, 0,
                                  start, 'not-applicable')
                        completed += 1
                        active_item = None
                        continue

                    def progress(state, current, item_job=item_job, item=item, base_count=count):
                        nonlocal item_count
                        item_count = current
                        self._job(request_id, item_job, plan, item.relative, state, current,
                                  item.metadata[3], start)
                        self._job(request_id, job_id, plan, label, state, base_count + current,
                                  plan.total, start)

                    def check(target=target):
                        self._check(plan)
                        if plan.operation == 'upload':
                            self._policy.target(target)
                        else:
                            self._local_destination(target)

                    if plan.operation == 'upload':
                        amount, digest = upload(client, item, target, original, check=check,
                                                progress=progress, replace=original is not None)
                        verification = 'sha256-readback'
                    else:
                        amount, digest = download(client, item, target, original,
                                                  check=check, progress=progress)
                        verification = 'sha256-local-reread'
                    count += amount
                    self._job(request_id, item_job, plan, item.relative, 'complete', amount,
                              item.metadata[3], start, verification, sha256=digest)
                    completed += 1
                    active_item, item_count = None, 0
            self._job(request_id, job_id, plan, label, 'skipped' if skipped and not completed else 'complete',
                      count, plan.total, start, 'not-applicable',
                      detail=f'{completed} completed; {skipped} skipped' if plan.items else '')
        except Exception as error:
            state = 'unknown' if (isinstance(error, UnknownCommit) or
                                  uncertain and isinstance(error, (EOFError, Interrupted, ConnectionError, SSHException))) else (
                'cancelled' if self._stop.is_set() or self._cancelled.is_set() else 'failed')
            if active_item is not None:
                item_job, item = active_item
                self._job(request_id, item_job, plan, item.relative, state, item_count,
                          item.metadata[3] if item.type == 'file' else 0, start, 'unverified')
            self._job(request_id, job_id, plan, label, state, count + item_count, plan.total, start,
                      'unverified', detail='Outcome unknown; inspect before a fresh explicit retry' if state == 'unknown'
                      else 'Stopped; completed entries remain. Parts may remain after transport loss; inspect before a fresh explicit retry')
            raise

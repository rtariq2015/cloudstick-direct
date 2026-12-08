import hashlib
import hmac
import json
import os
import re
import secrets
import select
import socket
import stat
import subprocess
import threading
import time
import signal
import struct
import pwd
import selectors
import urllib.request
import unicodedata
from urllib.parse import quote
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

AUTH = json.loads(Path(
    "/opt/cloudstick-maintenance/auth.json"
).read_text())

STATE = Path("/run/cloudstick-maintenance-state")

ALLOWED = {
    "refresh": "cloudstick-direct-refresh.timer",
    "website": "cloudstick-direct-ui.service",

}

START_ALLOWED = {
    "clock": "cloudstick-clock.service",
    "guardian": "cloudstick-guardian.service"
}

state_lock = threading.RLock()
active_job = None

# Experimental manual Filen adapter. Qualification is a source-controlled gate,
# never a browser preference or a private configuration assertion.
MANUAL_CONFIG = Path('/var/lib/cloudstick-maintenance/manual-filen.json')
MANUAL_BINARY = Path('/opt/cloudstick-filen/filen')
MANUAL_NATIVE_CONFIG = Path('/var/lib/cloudstick-maintenance/filen/config')
MANUAL_AUTH = MANUAL_NATIVE_CONFIG / 'filen-cli-auth-config.txt'
MANUAL_CWD = Path('/var/lib/cloudstick-maintenance/filen/home')
MANUAL_POLICY = MANUAL_CONFIG.parent / 'manual-filen-runtime.json'
manual_last_preflight = None
MANUAL_RECORD = 'manual-filen-jobs.json'
manual_sessions = {}
manual_previews = {}
manual_cancel = threading.Event()
manual_thread = None
# Process-lifetime uncertainty latch. Recovery writes never clear it.
manual_publication_error = False


def manual_paths(paths):
    if not isinstance(paths, list) or not 1 <= len(paths) <= 32:
        raise ValueError('selection')
    seen, total = set(), 0
    for path in paths:
        if not isinstance(path, str):
            raise ValueError('selection')
        parts = path.split('/')
        encoded = path.encode('utf-8')
        total += len(encoded) + 1
        if (len(encoded) > 256 or total > 2048 or len(parts) > 8
                or any(not p or p.startswith(('.', '-')) or ':' in p or p.endswith((' ', '.')) for p in parts)
                or any(unicodedata.category(c).startswith('C') or c in '\\:*?[]' for c in path)
                or path.casefold() in seen):
            raise ValueError('selection')
        seen.add(path.casefold())
    return paths


def manual_private(path, directory=False, read=False, limit=16384, owner=None, mode=None):
    # Walk every component without following links; never read native auth bytes.
    with __import__('contextlib').ExitStack() as stack:
        parent = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
        stack.callback(os.close, parent)
        for component in path.parts[1:-1]:
            parent = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                             dir_fd=parent)
            stack.callback(os.close, parent)
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                     | (os.O_DIRECTORY if directory else 0), dir_fd=parent)
        stack.callback(os.close, fd)
        info = os.fstat(fd)
        valid_type = stat.S_ISDIR if directory else stat.S_ISREG
        if (not valid_type(info.st_mode) or info.st_uid != (os.geteuid() if owner is None else owner)
                or stat.S_IMODE(info.st_mode) != (mode if mode is not None else 0o700 if directory else 0o600)
                or (not directory and (info.st_nlink != 1 or info.st_size > limit))):
            raise ValueError('private-config')
        if read:
            raw = os.read(fd, limit + 1)
            after = os.fstat(fd)
            fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
            if len(raw) > limit or any(getattr(info, f) != getattr(after, f) for f in fields):
                raise ValueError('private-config')
            return raw


def manual_configuration():
    value = json.loads(manual_private(MANUAL_CONFIG, read=True),
                       object_pairs_hook=cloud_backup_object)
    if (not isinstance(value, dict) or set(value) != {
            'schema_version', 'enabled', 'binary_sha256', 'destination'}
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or type(value['enabled']) is not bool
            or not isinstance(value['binary_sha256'], str)
            or not re.fullmatch('[0-9a-f]{64}', value['binary_sha256'])):
        raise ValueError('private-config')
    manual_paths([value['destination']])
    if not value['enabled']:
        raise ValueError('disabled')
    try:
        policy = json.loads(manual_private(MANUAL_POLICY, read=True, owner=0, mode=0o444),
                            object_pairs_hook=cloud_backup_object)
    except FileNotFoundError:
        raise ValueError('runtime-unqualified') from None
    if (not isinstance(policy, dict) or set(policy) != {
            'schema_version', 'binary_sha256', 'environment', 'qualification_id',
            'machine_id_sha256', 'max_job_bytes'}
            or type(policy['schema_version']) is not int or policy['schema_version'] != 1
            or policy['binary_sha256'] != value['binary_sha256']
            or policy['environment'] not in ('local-qualified', 'target-qualified')
            or not isinstance(policy['qualification_id'], str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', policy['qualification_id'])
            or type(policy['max_job_bytes']) is not int
            or not 1 <= policy['max_job_bytes'] <= 128 * 1024 * 1024
            or policy['machine_id_sha256'] != hashlib.sha256(
                Path('/etc/machine-id').read_bytes()).hexdigest()):
        raise ValueError('runtime-unqualified')
    manual_private(MANUAL_CONFIG.parent, directory=True)
    manual_private(MANUAL_NATIVE_CONFIG.parent, directory=True)
    manual_private(MANUAL_NATIVE_CONFIG, directory=True)
    manual_private(MANUAL_CWD, directory=True)
    for name in ('config', 'cache', 'data'):
        manual_private(MANUAL_CWD / name, directory=True)
    manual_private(MANUAL_AUTH)
    # The executable is a fixed trusted reference, never supplied by configuration.
    parent = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in MANUAL_BINARY.parts[1:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            os.close(parent)
            parent = child
            info = os.fstat(parent)
            if info.st_uid != 0 or info.st_mode & 0o022:
                raise ValueError('binary-unavailable')
        fd = os.open(MANUAL_BINARY.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or info.st_mode & 0o022 or info.st_size > 128 * 1024 * 1024):
            raise ValueError('binary-unavailable')
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            digest.update(chunk)
        if digest.hexdigest() != value['binary_sha256']:
            raise ValueError('binary-unavailable')
    finally:
        os.close(fd)
    return {**value, 'max_job_bytes': policy['max_job_bytes']}


def manual_records():
    raw = manual_private(MANUAL_CONFIG.parent / MANUAL_RECORD, read=True, limit=65536)
    value = json.loads(raw, object_pairs_hook=cloud_backup_object)
    if not isinstance(value, list) or len(value) > 32:
        raise ValueError('receipts-unavailable')
    return value


def manual_load():
    try:
        return manual_records()
    except FileNotFoundError:
        return []


def manual_store(records):
    global manual_publication_error
    with state_lock:
        try:
            _manual_store(records)
        except Exception:
            # Includes post-replace directory-fsync and cleanup failures. Set
            # before releasing the lock so no request can publish uncertain data.
            manual_publication_error = True
            raise


def _manual_store(records):
    # Intent and final receipts survive service activation and machine restart.
    directory = os.open(MANUAL_CONFIG.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    name = '.manual-' + secrets.token_hex(16)
    try:
        cloud_backup_metadata(os.fstat(directory), directory=True)
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
        with os.fdopen(fd, 'wb') as dest:
            dest.write(json.dumps(records, separators=(',', ':')).encode())
            dest.flush()
            os.fsync(dest.fileno())
        os.replace(name, MANUAL_RECORD, src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        try:
            os.unlink(name, dir_fd=directory)
        except FileNotFoundError:
            pass
        os.close(directory)


def manual_public(job):
    return {k: job[k] for k in ('id', 'state', 'verified', 'count', 'category', 'updated')}


def manual_update(job, state, category=''):
    with state_lock:
        candidate = {**job, 'state': state, 'category': category, 'updated': int(time.time())}
        records = manual_load()
        records = [candidate if item['id'] == job['id'] else item for item in records]
        manual_store(records)
        job.update(candidate)


def manual_checkpoint(deadline):
    if manual_cancel.is_set():
        raise ValueError('cancelled')
    if time.monotonic() >= deadline:
        raise ValueError('timeout')


def manual_process(config, operation, path, deadline, source=None, expected=None):
    argv = [str(MANUAL_BINARY), '--skip-update', '--no-log-file', '--config-dir',
            str(MANUAL_NATIVE_CONFIG), '--concurrency', '1', '--memory-budget-bytes',
            '4194304', '--no-input', '--auth-config-path', str(MANUAL_AUTH)]
    if operation not in ('upload', 'download', 'list'):
        raise ValueError('native-failed')
    argv += (['upload', '-', path] if operation == 'upload' else
             ['--json', 'ls', '-l', path] if operation == 'list' else ['download', path, '-'])
    manual_checkpoint(deadline)
    env = {'HOME': str(MANUAL_CWD), 'XDG_CONFIG_HOME': str(MANUAL_CWD / 'config'),
           'XDG_CACHE_HOME': str(MANUAL_CWD / 'cache'), 'XDG_DATA_HOME': str(MANUAL_CWD / 'data')}
    proc = subprocess.Popen(argv, env=env, cwd=MANUAL_CWD, start_new_session=True,
                            stdin=subprocess.PIPE if source is not None else subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL if source is not None else subprocess.PIPE,
                            stderr=subprocess.DEVNULL, bufsize=0)
    digest, count, metadata = hashlib.sha256(), 0, bytearray()
    try:
        with selectors.DefaultSelector() as ready:
            pipe = proc.stdin if source is not None else proc.stdout
            os.set_blocking(pipe.fileno(), False)
            ready.register(pipe, selectors.EVENT_WRITE if source is not None else selectors.EVENT_READ)
            pending = b''
            while True:
                manual_checkpoint(deadline)
                if source is not None and not pending:
                    pending = source.read(min(65536, expected - count + 1))
                    if not pending:
                        break
                if not ready.select(min(0.1, max(0, deadline - time.monotonic()))):
                    continue
                if source is not None:
                    written = os.write(pipe.fileno(), pending)
                    chunk, pending = pending[:written], pending[written:]
                else:
                    chunk = os.read(pipe.fileno(), 65536)
                    if not chunk:
                        break
                count += len(chunk)
                if count > expected:
                    raise ValueError('length-mismatch')
                digest.update(chunk)
                if operation == 'list':
                    metadata.extend(chunk)
            pipe.close()
            while proc.poll() is None:
                manual_checkpoint(deadline)
                time.sleep(0.02)
            if proc.returncode != 0:
                raise ValueError('native-failed')
            if operation != 'list' and count != expected:
                raise ValueError('length-mismatch')
            return bytes(metadata) if operation == 'list' else digest.hexdigest()
    finally:
        # Kill the owned group even when its leader has already exited.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if proc.stdin is not None:
            proc.stdin.close()
        if proc.stdout is not None:
            proc.stdout.close()
        proc.wait(timeout=2)


def manual_listing(config, path, deadline):
    root = config['destination']
    if path != root and not path.startswith(root + '/'):
        raise ValueError('destination-metadata-unqualified')
    config['_calls'] = config.get('_calls', 0) + 1
    if config['_calls'] > 640:
        raise ValueError('destination-metadata-unqualified')
    raw = manual_process(config, 'list', path, min(deadline, time.monotonic() + 20), expected=65536)
    rows = json.loads(raw, object_pairs_hook=cloud_backup_object)
    if not isinstance(rows, list) or len(rows) > 256:
        raise ValueError('destination-metadata-unqualified')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not {'name', 'type', 'uuid'} <= row.keys():
            raise ValueError('destination-metadata-unqualified')
        name = row['name']
        manual_paths([name])
        if ('/' in name or name.casefold() in result or row['type'] not in ('file', 'directory')
                or not isinstance(row['uuid'], str) or not re.fullmatch(
                    r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', row['uuid'])
                or (row['type'] == 'file' and (type(row.get('size')) is not int
                    or not 0 <= row['size'] <= 128 * 1024 * 1024))):
            raise ValueError('destination-metadata-unqualified')
        result[name.casefold()] = row
    return result


def manual_parent_check(config, path, deadline, expected_size=None):
    root = config['destination']
    if not path.startswith(root + '/'):
        raise ValueError('destination-metadata-unqualified')
    parts = path[len(root) + 1:].split('/')
    manual_paths(['/'.join(parts)])
    parent = root
    for index, name in enumerate(parts):
        rows = manual_listing(config, parent, deadline)
        row = rows.get(name.casefold())
        if row is None:
            if expected_size is not None:
                raise ValueError('destination-metadata-unqualified')
            return  # Successful listing of an existing parent establishes absence.
        kind = 'file' if index == len(parts) - 1 else 'directory'
        if row['name'] != name or row['type'] != kind or (
                expected_size is not None and kind == 'file' and row['size'] != expected_size):
            raise ValueError('destination-metadata-unqualified')
        parent += '/' + name


class ManualNoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def run_manual_backup(job, preview, config):
    global manual_last_preflight
    deadline = time.monotonic() + 600
    try:
        config = dict(config)
        manual_listing(config, config['destination'], deadline)
        manual_last_preflight = int(time.time())
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), ManualNoRedirect())
        for item in preview['files']:
            manual_checkpoint(deadline)
            path = config['destination'] + '/' + item['path']
            manual_parent_check(config, path, deadline)
            manual_update(job, 'uploading')
            request = urllib.request.Request('http://127.0.0.1:8092/api/backup-source/'
                                             + quote(item['path'], safe='/'),
                                             headers={'X-CloudStick-Source': preview['source']})
            with opener.open(request, timeout=1) as source:
                if source.status != 200 or source.headers.get('Content-Length') != str(item['size']):
                    raise ValueError('source-unavailable')
                uploaded = manual_process(config, 'upload', path, deadline, source, item['size'])
            manual_update(job, 'verifying')
            received = manual_process(config, 'download', path, deadline, expected=item['size'])
            if not hmac.compare_digest(uploaded, received):
                raise ValueError('hash-mismatch')
            manual_parent_check(config, path, deadline, expected_size=item['size'])
            job['verified'] += 1
            manual_update(job, 'verifying')
        # Cancellation and completion linearize at the same reentrant lock.
        # The final verifying receipt alone does not decide the terminal state.
        with state_lock:
            manual_checkpoint(deadline)
            manual_update(job, 'completed')
    except Exception as error:
        safe = {'cancelled', 'timeout', 'length-mismatch', 'native-failed', 'hash-mismatch',
                'source-unavailable', 'destination-metadata-unqualified'}
        category = str(error) if isinstance(error, ValueError) and str(error) in safe else 'transfer-unavailable'
        manual_update(job, 'cancelled' if category == 'cancelled' else 'failed', category)


def manual_request(data):
    global manual_thread
    now = time.monotonic()
    with state_lock:
        if manual_publication_error:
            return 503, {'category': 'backup-persistence-uncertain'}, None
        try:
            action = data.get('action')
            fields = {'session': {'action', 'capability'},
                      'preview': {'action', 'capability', 'files', 'source', 'finished'},
                      'start': {'action', 'capability', 'preview', 'key'},
                      'status': {'action', 'capability', 'job'},
                      'cancel': {'action', 'capability', 'job'}}
            if action not in fields or set(data) != fields[action]:
                raise ValueError('request')
            token = data['capability']
            if not isinstance(token, str) or len(token) > 64:
                raise ValueError('capability')
            owner = hashlib.sha256(token.encode()).hexdigest()
            for old in list(manual_sessions):
                if manual_sessions[old] < now:
                    del manual_sessions[old]
            if action == 'session':
                if not token:
                    if len(manual_sessions) >= 32:
                        raise ValueError('sessions-full')
                    token = secrets.token_hex(32)
                    owner = hashlib.sha256(token.encode()).hexdigest()
                elif owner not in manual_sessions:
                    return 401, {'category': 'session-expired'}, None
                manual_sessions[owner] = now + 900
                try:
                    manual_configuration()
                    readiness = 'configured-unchecked'
                except FileNotFoundError:
                    readiness = 'disabled'
                except ValueError as error:
                    readiness = {'disabled': 'disabled', 'runtime-unqualified': 'configured-unchecked'}.get(
                        str(error), 'unavailable')
                except OSError:
                    readiness = 'unavailable'
                return 200, {'capability': token, 'readiness': readiness,
                             'last_native_preflight': manual_last_preflight}, None
            if manual_sessions.get(owner, 0) <= now:
                return 401, {'category': 'session-expired'}, None
            manual_sessions[owner] = now + 900
            for old in list(manual_previews):
                if manual_previews[old]['expires'] < now:
                    del manual_previews[old]
            records = manual_load()
            # A restarted activation cannot replay an interrupted intent.
            if manual_thread is None or not manual_thread.is_alive():
                changed = False
                for record in records:
                    if record['state'] in ('queued', 'uploading', 'verifying'):
                        record.update(state='unknown', category='interrupted', updated=int(time.time()))
                        changed = True
                if changed:
                    manual_store(records)
            if action in ('status', 'cancel'):
                job = next((r for r in records if r['id'] == data['job'] and r['owner'] == owner), None)
                if job is None:
                    return 404, {'category': 'job-unavailable'}, None
                if action == 'cancel' and job['state'] in ('queued', 'uploading', 'verifying'):
                    manual_cancel.set()
                    return 200, {**manual_public(job), 'cancel_accepted': True}, None
                if action == 'cancel':
                    return 200, {**manual_public(job), 'cancel_accepted': False}, None
                return 200, manual_public(job), None
            config = manual_configuration()
            if action == 'preview':
                files = data['files']
                if (data['finished'] is not True or not isinstance(files, list)
                        or any(not isinstance(f, dict) or set(f) != {'path', 'size'} for f in files)):
                    raise ValueError('selection')
                manual_paths([f['path'] for f in files])
                if (any(type(f['size']) is not int or f['size'] < 0 for f in files)
                        or sum(f['size'] for f in files) > config.get('max_job_bytes', 0)
                        or not isinstance(data['source'], str) or not re.fullmatch('[0-9a-f]{64}', data['source'])):
                    raise ValueError('selection')
                if len(manual_previews) >= 32:
                    raise ValueError('previews-full')
                key = secrets.token_hex(16)
                manual_previews[key] = {'files': files, 'source': data['source'], 'owner': owner,
                                        'expires': now + 120, 'config': config}
                return 200, {'preview': key, 'count': len(files)}, None
            if not isinstance(data['key'], str) or not re.fullmatch('[0-9a-f]{32}', data['key']):
                raise ValueError('request')
            binding = hashlib.sha256((owner + data['key']).encode()).hexdigest()
            previous = next((r for r in records if r['binding'] == binding), None)
            if previous is not None:
                return 202, manual_public(previous), None
            preview = manual_previews.get(data['preview'])
            if preview is None or preview['owner'] != owner or preview['config'] != config:
                return 409, {'category': 'preview-expired'}, None
            if any(r['state'] in ('queued', 'uploading', 'verifying') for r in records):
                return 409, {'category': 'backup-busy'}, None
            if (active_job is not None and active_job.is_alive()) or len(records) >= 32:
                return 409, {'category': 'capacity'}, None
            job = {'id': secrets.token_hex(16), 'binding': binding, 'owner': owner,
                   'selection': hashlib.sha256(json.dumps(preview['files'], sort_keys=True).encode()).hexdigest(),
                   'config': hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
                   'state': 'queued', 'verified': 0, 'count': len(preview['files']), 'category': '',
                   'updated': int(time.time())}
            records.append(job)
            manual_store(records)  # No child or cloud effects before durable acceptance.
            manual_cancel.clear()
            manual_thread = threading.Thread(target=run_manual_backup, args=(job, preview, config), daemon=False)
            try:
                manual_thread.start()
            except RuntimeError:
                manual_update(job, 'failed', 'worker-unavailable')
            return 202, manual_public(job), None
        except (OSError, ValueError, TypeError, KeyError, UnicodeError):
            return 503, {'category': 'backup-unavailable'}, None

# Preferences only: no provider, timer, source path or upload dispatch.
CLOUD_BACKUP = Path("/var/lib/cloudstick-maintenance/cloud-backup.json")
CLOUD_BACKUP_LIMIT = 2048


def cloud_backup_preferences(value):
    fields = {"destination_alias", "destination_folder", "timezone", "daily_time",
              "schedule_requested"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Invalid preferences")
    alias, folder, zone, daily = (value[k] for k in (
        "destination_alias", "destination_folder", "timezone", "daily_time"))
    if not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", alias):
        raise ValueError("Invalid destination alias")
    if (not isinstance(folder, str) or not 1 <= len(folder) <= 128
            or len(folder.split("/")) > 4
            or any(part in (".", "..") or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}", part) for part in folder.split("/"))):
        raise ValueError("Invalid destination folder")
    if (not isinstance(zone, str) or len(zone) > 64
            or not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+){0,2}", zone)
            or (zone != "UTC" and "/" not in zone)):
        raise ValueError("Select an IANA timezone")
    try:
        ZoneInfo(zone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Unknown IANA timezone") from exc
    if not isinstance(daily, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", daily):
        raise ValueError("Select a daily HH:MM time")
    if type(value["schedule_requested"]) is not bool:
        raise ValueError("Invalid schedule preference")
    return {k: value[k] for k in sorted(fields)}


def cloud_backup_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def cloud_backup_metadata(info, directory=False):
    expected_mode = 0o700 if directory else 0o600
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if (not expected_type(info.st_mode) or stat.S_IMODE(info.st_mode) != expected_mode
            or info.st_uid != os.geteuid() or info.st_gid != os.getegid()
            or (not directory and (info.st_nlink != 1 or info.st_size > CLOUD_BACKUP_LIMIT))):
        raise ValueError("Unsafe settings metadata")


def cloud_backup_read(directory):
    try:
        expected = os.stat(CLOUD_BACKUP.name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None
    cloud_backup_metadata(expected)
    fd = os.open(CLOUD_BACKUP.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                 dir_fd=directory)
    try:
        before = os.fstat(fd)
        cloud_backup_metadata(before)
        if (before.st_dev, before.st_ino) != (expected.st_dev, expected.st_ino):
            raise ValueError("Settings changed before read")
        raw = os.read(fd, CLOUD_BACKUP_LIMIT + 1)
        after = os.fstat(fd)
        if len(raw) > CLOUD_BACKUP_LIMIT or any(
                getattr(after, field) != getattr(before, field) for field in (
                    "st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
                    "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise ValueError("Settings changed during read")
        value = json.loads(raw, object_pairs_hook=cloud_backup_object)
        if (not isinstance(value, dict) or set(value) != {"schema_version", "revision", "preferences"}
                or type(value["schema_version"]) is not int or value["schema_version"] != 1
                or type(value["revision"]) is not int or not 1 <= value["revision"] <= 2147483647):
            raise ValueError("Invalid stored settings")
        value["preferences"] = cloud_backup_preferences(value["preferences"])
        return value
    finally:
        os.close(fd)


def cloud_backup_status(value):
    return {"configured": value is not None,
            "revision": value["revision"] if value else 0,
            "preferences": value["preferences"] if value else None,
            "readiness": {"destination_connected": False, "source_admission": "unqualified",
                          "scheduler_installed": False, "scheduler_active": False,
                          "uploads_enabled": False, "last_verified_upload": None,
                          "verified_file_count": None},
            "copy_policy": "same-path incremental copy; retain destination-only files",
            "previous_versions": "native per-job history proposed; not activated"}


def cloud_backup_request(data):
    save = data["action"] == "cloud-backup-save"
    fields = {"action", "session", "preferences", "expected_revision"} if save else {"action", "session"}
    if set(data) != fields:
        return 400, {"message": "Unrecognized settings fields"}, None
    try:
        if save:
            preferences = cloud_backup_preferences(data["preferences"])
            revision = data["expected_revision"]
            if type(revision) is not int or not 0 <= revision < 2147483647:
                raise ValueError("Invalid expected revision")
    except ValueError as exc:
        return 400, {"message": str(exc)}, None
    # Fixed unit identity and trusted root-managed /var/lib ancestors; one service
    # process plus state_lock serializes cooperating writers, not hostile root.
    with state_lock:
        directory = None
        temporary = None
        try:
            directory = os.open(CLOUD_BACKUP.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            cloud_backup_metadata(os.fstat(directory), directory=True)
            current = cloud_backup_read(directory)
            if save:
                if revision != (current["revision"] if current else 0):
                    return 409, {"message": "Preferences changed; reload before saving"}, None
                value = {"schema_version": 1, "revision": revision + 1, "preferences": preferences}
                raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
                if len(raw) > CLOUD_BACKUP_LIMIT:
                    raise ValueError("Settings too large")
                candidate = ".cloud-backup-" + secrets.token_hex(16)
                fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=directory)
                temporary = candidate
                try:
                    os.fchmod(fd, 0o600)
                    with os.fdopen(fd, "wb", closefd=False) as target:
                        target.write(raw)
                        target.flush()
                        os.fsync(fd)
                    cloud_backup_metadata(os.fstat(fd))
                finally:
                    os.close(fd)
                os.replace(temporary, CLOUD_BACKUP.name, src_dir_fd=directory, dst_dir_fd=directory)
                temporary = None
                os.fsync(directory)
                current = value
            result = cloud_backup_status(current)
            result["message"] = ("Preferences saved; automatic uploads not activated" if save
                                 else "Preferences only; uploads disabled")
            return 200, result, None
        except (OSError, ValueError, RecursionError):
            # A failed directory fsync can follow replacement: never claim save
            # success or blindly replay; reload/reconcile the current revision.
            return 503, {"message": "Settings state unavailable; reload before retrying"}, None
        finally:
            if temporary is not None and directory is not None:
                try:
                    os.unlink(temporary, dir_fd=directory)
                except OSError:
                    pass
            if directory is not None:
                os.close(directory)

def read_state(name, default):
    with state_lock:
        return _read_state(name, default)

def _read_state(name, default):
    try:
        return json.loads((STATE / name).read_text())
    except (OSError, ValueError):
        return default

def save_state(name, data):
    with state_lock:
        tmp = STATE / (name + ".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(STATE / name)

def authorized(password):
    now = time.monotonic()
    failures = read_state("failures.json", [])
    failures = [t for t in failures if 0 <= now-t < 60]

    if len(failures) >= 5:
        return False

    if not isinstance(password, str) or len(password) > 256:
        return False

    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(),
        bytes.fromhex(AUTH["salt"]), 250000
    ).hex()

    valid = hmac.compare_digest(digest, AUTH["hash"])

    if not valid:
        failures.append(now)
        save_state("failures.json", failures)
        time.sleep(1)

    return valid


# CLOUDSTICK_V43
SESSION_SECONDS = 300

def valid_session(token, touch=True):
    if not isinstance(token, str) or len(token) != 64:
        return False

    session = read_state("session.json", {})
    now = time.monotonic()

    if session.get("expires", 0) <= now:
        return False

    digest = hashlib.sha256(token.encode()).hexdigest()

    if not hmac.compare_digest(
        digest, session.get("hash", "")
    ):
        return False

    if touch:
        session["expires"] = now + SESSION_SECONDS
        save_state("session.json", session)

    return True

def request(data):

    action = data.get("action")

    if action == "unlock":
        if not authorized(data.get("password")):
            return 403, {
                "message": "Incorrect password or temporarily limited"
            }, None

        token = secrets.token_hex(32)

        save_state("session.json", {
            "hash": hashlib.sha256(token.encode()).hexdigest(),
            "expires": time.monotonic() + SESSION_SECONDS
        })

        save_state("failures.json", [])

        return 200, {
            "message": "Maintenance unlocked",
            "session": token,
            "expiresIn": SESSION_SECONDS
        }, None

    if action == "lock":
        if valid_session(data.get("session"), touch=False):
            save_state("session.json", {})

        return 200, {
            "message": "Maintenance locked"
        }, None

    if not valid_session(
        data.get("session"),
        touch=(action in ("restart", "start"))
    ):
        return 401, {
            "message": "Maintenance locked or session expired"
        }, None



    if action in ("cloud-backup-settings", "cloud-backup-status", "cloud-backup-save"):
        return cloud_backup_request(data)

    if action == "support":
        return 200, {"authorized": True}, None

    if action == "status":
        job = read_state("job.json", {})
        token = data.get("job", "")

        if not isinstance(token, str) or not token:
            return 404, {"message": "Job not found"}, None

        if not hmac.compare_digest(token, job.get("id", "")):
            return 404, {"message": "Job not found"}, None

        return 200, job, None

    allowed = (
        ALLOWED if action == "restart"
        else START_ALLOWED if action == "start"
        else {}
    )

    if data.get("service") not in allowed:
        return 400, {"message": "Action not allowed"}, None


    if active_job is not None and active_job.is_alive():
        return 429, {"message": "A maintenance repair is still running"}, None

    now = time.monotonic()
    previous = read_state("job.json", {})

    if now - previous.get("created", -1000) < 30:
        return 429, {
            "message": "Please allow 30 seconds between repairs"
        }, None

    job = {
        "id": secrets.token_hex(24),
        "unit": allowed[data["service"]],
        "verb": action,
        "created": now,
        "state": "pending",
        "message": "Maintenance request accepted"
    }

    save_state("job.json", job)
    return 202, job, job

def repair(job):
    time.sleep(2)
    try:
        r = subprocess.run(
            ["/usr/bin/systemctl", "--no-pager",
             "--no-ask-password", job.get("verb", "restart"), job["unit"]],
            capture_output=True, timeout=70
        )

        check = subprocess.run(
            ["/usr/bin/systemctl", "is-active", job["unit"]],
            capture_output=True, text=True, timeout=5
        )

        if job.get("verb") == "start" and r.returncode == 0:
            job["state"] = "success"
            job["message"] = (
                "Command completed. Run diagnostics "
                "to verify the result."
            )
        elif r.returncode == 0 and check.returncode == 0:
            job["state"] = "success"
            job["message"] = (
                "Restart completed. Service is active. "
                "Run diagnostics to verify functionality."
            )
        else:
            job["state"] = "failed"
            job["message"] = (
                "Recovery not verified. Check through SSH."
            )

    except (OSError, subprocess.TimeoutExpired):
        job["state"] = "failed"
        job["message"] = "Restart timed out or failed."


    print(
        "Maintenance result:",
        job["unit"], job.get("verb", "restart"),
        job["state"], flush=True
    )
    save_state("job.json", job)

def run_repair(job):
    try:
        repair(job)
    except Exception:
        # Unexpected worker failures must not leave accepted intent pending.
        job["state"] = "failed"
        job["message"] = "Maintenance worker failed. Check through SSH."
        save_state("job.json", job)

listener = socket.socket(fileno=3)

try:

    while True:
        if not select.select([listener], [], [], 30)[0]:
            if ((active_job is not None and active_job.is_alive())
                    or (manual_thread is not None and manual_thread.is_alive())):
                continue
            break
        conn, _ = listener.accept()
        job = None

        try:
            with conn:
                conn.settimeout(5)
                with conn.makefile("rb") as source:
                    raw = source.readline(16385)

                if len(raw) > 16384:
                    continue

                data = json.loads(raw, object_pairs_hook=cloud_backup_object)
                if isinstance(data, dict) and data.get('action') == 'manual-backup':
                    peer = struct.unpack('3i', conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                    if peer[1] != pwd.getpwnam('pi').pw_uid or set(data) != {'action', 'request'}:
                        code, result, job = 403, {'category': 'caller-denied'}, None
                    else:
                        code, result, job = manual_request(data['request'])
                elif len(raw) <= 4096:
                    code, result, job = request(data)
                else:
                    code, result, job = 400, {'message': 'Request too large'}, None

                conn.sendall(json.dumps({
                    "code": code,
                    "result": result
                }).encode() + b"\n")

        except (OSError, ValueError, TypeError, AttributeError):
            # A persisted job remains accepted even if response delivery/close fails.
            pass

        if job is not None:
            try:
                active_job = threading.Thread(target=run_repair, args=(dict(job),),
                                              daemon=False)
                active_job.start()
            except Exception:
                job["state"] = "failed"
                job["message"] = "Maintenance worker could not start."
                save_state("job.json", job)
finally:
    if manual_thread is not None and manual_thread.ident is not None:
        manual_thread.join()
    if active_job is not None and active_job.ident is not None:
        active_job.join()

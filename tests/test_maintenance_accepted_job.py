"""Execute the real socket loop with synthetic auth, memory state and fake I/O."""
import hashlib
import io
import json
import os
import threading
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('MAINTENANCE_SOURCE', str(
    ROOT / 'installer/payload/opt/cloudstick-maintenance/server.py')))
TOKEN = 'a' * 64
AUTH = '/opt/cloudstick-maintenance/auth.json'
STATE = '/run/cloudstick-maintenance-state/'
BOOT = '00000000-0000-0000-0000-000000000001'
JOBS = Path('/var/lib/cloudstick-repair-jobs')
JOB = str(JOBS / 'job.json')
PREVIOUS = {'created': 99, 'state': 'success', 'id': 'c'*48, 'boot': BOOT,
            'unit': 'cloudstick-direct-ui.service', 'verb': 'restart'}
SYNTHETIC_HASH = hashlib.pbkdf2_hmac('sha256', b'correct', b'\x00', 250000).hex()


def exercise(raw=None, transport=None, command='success', previous=None, requests=None, on_poll=None, on_sleep=None,
             on_reply=None, start_failure=False, worker_exception=False, clock=None, on_print=None):
    source = SOURCE.read_text()  # Read candidate before installing fail-closed guards.
    files = {STATE + 'session.json': json.dumps({
        'hash': hashlib.sha256(TOKEN.encode()).hexdigest(), 'expires': 1000})}
    if previous:
        files[JOB] = json.dumps(previous)
    events, calls, replies, auth_reads = [], [], [], []
    raw = raw if raw is not None else json.dumps({
        'action': 'restart', 'service': 'website', 'session': TOKEN}).encode()

    def forbidden(*args, **kwargs):
        raise AssertionError('Unexpected real I/O')

    def read(path, *args, **kwargs):
        name = str(path)
        if name == AUTH:
            auth_reads.append(name)
            return json.dumps({'salt': '00', 'hash': SYNTHETIC_HASH})
        if name == '/proc/sys/kernel/random/boot_id':
            return BOOT
        if name != JOB and not name.startswith(STATE):
            return forbidden()
        if name not in files:
            raise FileNotFoundError(name)
        return files[name]

    def require_fixture(condition):
        if not condition:
            forbidden()

    def write(path, text, *args, **kwargs):
        require_fixture(path == JOBS / 'job.tmp' or str(path).startswith(STATE))
        files[str(path)] = text
        events.append(json.loads(text))
        return len(text)

    def replace(path, dest):
        if path == JOBS / 'job.tmp':
            require_fixture(str(dest) == JOB)
        else:
            require_fixture(str(path).startswith(STATE) and str(dest).startswith(STATE))
        files[str(dest)] = files.pop(str(path))
        return dest

    # Simulate only the exact durable repair writes. No real descriptor is used.
    opened = {}

    def is_dir(path):
        require_fixture(path == JOBS)
        return True

    def sync_open(path, flags):
        require_fixture(path in (JOBS / 'job.tmp', JOBS, JOBS.parent) and not opened)
        require_fixture(flags == (os.O_RDONLY | os.O_NOFOLLOW | (0 if path.name == 'job.tmp' else os.O_DIRECTORY)))
        opened[101] = path
        return 101

    def sync(fd):
        events.append(('sync', opened[fd]))

    def close(fd):
        del opened[fd]

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args):
            if transport == 'close': raise OSError('synthetic close failure')
        def settimeout(self, value):
            assert value == 5
            if transport == 'timeout': raise OSError('synthetic setup failure')
        def makefile(self, mode):
            assert mode == 'rb'
            return io.BytesIO(requests.pop(0) if requests else raw)
        def sendall(self, value):
            replies.append(json.loads(value))
            if on_reply: on_reply(replies[-1])
            if transport == 'send': raise OSError('synthetic broken pipe')

    listener = SimpleNamespace(accept=lambda: (Connection(), None))
    polls = []
    workers = []
    real_thread = threading.Thread

    def thread_factory(*args, **kwargs):
        worker = real_thread(*args, **kwargs)
        workers.append(worker)
        return worker

    def select(readers, writers, errors, timeout):
        assert readers == [listener] and writers == errors == [] and timeout == 30
        polls.append(1)
        if on_poll:
            return ([listener] if on_poll(len(polls), files, workers) else [], [], [])
        assert len(polls) <= 2
        if len(polls) == 2:
            for worker in workers:
                if worker.ident is not None: worker.join(2)
                assert not worker.is_alive()
        return ([listener] if len(polls) == 1 else [], [], [])

    def adopt(*args, **kwargs):
        assert args == () and kwargs == {'fileno': 3}
        return listener

    def run(argv, **kwargs):
        unit = 'cloudstick-direct-ui.service'
        expected = (["/usr/bin/systemctl", "--no-pager", "--no-ask-password", "restart", unit]
                    if len(calls) % 2 == 0 else ["/usr/bin/systemctl", "is-active", unit])
        assert argv == expected and len(calls) < (4 if on_poll else 2)
        assert kwargs == ({'capture_output': True, 'timeout': 70} if len(calls) % 2 == 0 else
                          {'capture_output': True, 'text': True, 'timeout': 5})
        calls.append(argv)
        if command == 'exception': raise OSError('synthetic command failure')
        return SimpleNamespace(returncode=0 if command == 'success' else 1)

    with ExitStack() as stack:
        for target, replacement in [
            ('pathlib.Path.read_text', read), ('pathlib.Path.write_text', write),
            ('pathlib.Path.replace', replace), ('pathlib.Path.read_bytes', forbidden),
            ('builtins.open', forbidden), ('pathlib.Path.is_dir', is_dir),
            ('os.open', sync_open), ('os.fsync', sync), ('os.close', close), ('os.system', forbidden),
            ('threading.Thread', thread_factory), ('socket.socket', adopt), ('socket.create_connection', forbidden),
            ('select.select', select), ('subprocess.run', run),
            ('subprocess.Popen', forbidden), ('subprocess.check_output', forbidden),
            ('subprocess.call', forbidden), ('subprocess.check_call', forbidden),
            ('time.sleep', lambda seconds: (events.append(('sleep', seconds)),
                                           on_sleep(seconds) if on_sleep else None)),
            ('time.monotonic', clock or (lambda: 100)), ('secrets.token_hex', lambda n: 'b' * (2*n)),
            ('builtins.print', on_print or (lambda *args, **kwargs: None)),
        ]:
            stack.enter_context(patch(target, replacement))
        if start_failure:
            stack.enter_context(patch.object(real_thread, 'start', side_effect=RuntimeError('start')))
        if worker_exception:
            stack.enter_context(patch('subprocess.run', side_effect=RuntimeError('worker')))
        exec(compile(source, str(SOURCE), 'exec'), {})
    assert not opened
    assert auth_reads == [AUTH] and (on_poll or len(polls) == 2)
    return files, calls, replies, events


class AcceptedJob(unittest.TestCase):
    def test_accepted_success(self):
        self.check_completion(None)

    def test_accepted_send_failure(self):
        self.check_completion('send')

    def test_accepted_close_failure(self):
        self.check_completion('close')

    def check_completion(self, transport):
        files, calls, replies, events = exercise(transport=transport)
        self.assertEqual(replies[0]['code'], 202)
        self.assertEqual(len(calls), 2)
        self.assertEqual(json.loads(files[JOB])['state'], 'success')
        self.assertEqual([e['state'] for e in events if isinstance(e, dict) and 'state' in e],
                         ['pending', 'success'])
        syncs = [('sync', path) for path in (JOBS / 'job.tmp', JOBS, JOBS.parent)]
        self.assertEqual([e for e in events if isinstance(e, tuple)], syncs + [('sleep', 2)] + syncs)
        self.assertEqual(json.loads(files[JOB])['boot'], BOOT)
        self.assertNotIn(STATE + 'job.json', files)
        self.assertNotIn(TOKEN, files[JOB])

    def test_command_failure_recorded(self):
        for command, count in [('failed', 2), ('exception', 1)]:
            for transport in (None, 'send', 'close'):
                with self.subTest(command=command, transport=transport):
                    files, calls, _, _ = exercise(command=command, transport=transport)
                    self.assertEqual(len(calls), count)
                    self.assertEqual(json.loads(files[JOB])['state'], 'unknown' if command == 'exception' else 'failed')

    def test_preaccept_rejections(self):
        cases = [b'{', b'[]', b'null', b'x'*4097,
                 b'{"action":"restart","service":"website"}',
                 json.dumps({'action':'restart','service':'arbitrary','session':TOKEN}).encode(),
                 b'{"action":"unlock","password":"wrong"}']
        for raw in cases:
            for transport in (None, 'send', 'close', 'timeout'):
                with self.subTest(raw=raw[:60], transport=transport):
                    files, calls, _, _ = exercise(raw=raw, transport=transport)
                    self.assertEqual(calls, [])
                    self.assertNotIn(JOB, files)

    def test_rate_limit_preserves_previous_job(self):
        previous = PREVIOUS
        files, calls, replies, _ = exercise(previous=previous, transport='send')
        self.assertEqual(calls, [])
        self.assertEqual(replies[0]['code'], 429)
        self.assertEqual(json.loads(files[JOB]), previous)


    def test_prior_boot_cooldown_expires_but_unresolved_jobs_block(self):
        for state, code in [('success', 202), ('pending', 409), ('unknown', 409)]:
            previous = dict(PREVIOUS, boot='00000000-0000-0000-0000-000000000002', state=state)
            files, calls, replies, _ = exercise(previous=previous)
            self.assertEqual(replies[0]['code'], code)
            if code == 409:
                self.assertEqual(replies[0]['result']['recovery']['job'], previous['id'])
                self.assertEqual(calls, [])
                self.assertEqual(json.loads(files[JOB]), previous)
            else:
                self.assertEqual(len(calls), 2)
                self.assertEqual(json.loads(files[JOB])['boot'], BOOT)

    def test_bad_record_is_not_overwritten(self):
        previous = dict(PREVIOUS, id='invalid')
        files, calls, replies, _ = exercise(previous=previous)
        self.assertEqual(replies[0]['code'], 503)
        self.assertEqual(calls, [])
        self.assertEqual(json.loads(files[JOB]), previous)


if __name__ == '__main__':
    unittest.main()

"""Bounded event-driven maintenance concurrency; all external I/O uses shared guards."""
import json
import threading
import unittest

from test_maintenance_accepted_job import JOB, TOKEN, exercise


def raw(action, **fields):
    return json.dumps(dict(action=action, session=TOKEN, **fields)).encode()


class Responsiveness(unittest.TestCase):
    def test_responsive_busy_idle_and_later_job(self):
        entered, release = threading.Event(), threading.Event()
        now = [100]
        pending = [raw('restart', service='website'),
                   raw('status', job='b'*48), raw('support'),
                   raw('restart', service='website'), raw('lock'),
                   raw('support'), raw('unlock', password='wrong'),
                   raw('unlock', password='correct'),
                   json.dumps({'action':'support', 'session':'b'*64}).encode()]

        def sleep(seconds):
            if seconds == 2:
                entered.set()
                if not release.wait(2):
                    raise AssertionError('worker was abandoned')

        def poll(n, files, workers):
            if n == 2:
                self.assertTrue(entered.wait(2))
                now[0] = 140  # beyond old cooldown, still busy
            if n <= 9:
                return True
            if n == 10:
                self.assertFalse(release.is_set())
                self.assertEqual(json.loads(files[JOB])['state'], 'pending')
                return False  # idle timeout while worker held must not exit
            release.set()
            for worker in workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
            return False

        files, calls, replies, _ = exercise(requests=pending, on_poll=poll,
            on_sleep=sleep, clock=lambda: now[0])
        self.assertEqual([r['code'] for r in replies], [202, 200, 200, 429, 200, 401, 403, 200, 200])
        self.assertEqual(replies[1]['result']['id'], 'b'*48)
        self.assertEqual(replies[1]['result']['state'], 'pending')
        self.assertEqual(len(calls), 2)
        self.assertEqual(json.loads(files[JOB])['state'], 'success')

    def test_later_job_requires_confirmed_outcome(self):
        for failure in (False, True):
            with self.subTest(failure=failure):
                now = [100]
                pending = [raw('restart', service='website'), raw('restart', service='website')]
                def poll(n, files, workers, now=now):
                    if n == 2:
                        for worker in workers:
                            worker.join(2)
                            self.assertFalse(worker.is_alive())
                        now[0] = 140
                    if n == 3:
                        for worker in workers:
                            worker.join(2)
                            self.assertFalse(worker.is_alive())
                    return n <= 2
                # run fixture accepts two executions with identical allowlisted commands
                files, calls, replies, events = exercise(requests=pending, on_poll=poll,
                    clock=lambda now=now: now[0], worker_exception=failure)
                self.assertEqual([r['code'] for r in replies], [202, 409 if failure else 202])
                if failure:
                    self.assertEqual(replies[1]['result']['recovery']['job'], replies[0]['result']['id'])
                    self.assertEqual(len([e for e in events if isinstance(e, dict) and 'state' in e]), 1)
                else:
                    self.assertEqual(len(calls), 4)
                self.assertEqual(json.loads(files[JOB])['state'],
                                 'pending' if failure else 'success')

    def test_busy_before_final_save(self):
        saving, release = threading.Event(), threading.Event()
        now = [100]
        def before_save(*args, **kwargs):
            if args and args[0] == "Maintenance result:":
                saving.set()
                self.assertTrue(release.wait(2))
        def poll(n, files, workers):
            if n == 2:
                self.assertTrue(saving.wait(2))
                now[0] = 140
            if n == 3:
                for worker in workers:
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
            return n <= 2
        def reply(value):
            if value['code'] == 429:
                release.set()
        files, calls, replies, _ = exercise(
            requests=[raw('restart', service='website'), raw('restart', service='website')],
            on_poll=poll, on_print=before_save, on_reply=reply, clock=lambda: now[0])
        self.assertEqual([r['code'] for r in replies], [202, 429])
        self.assertEqual(len(calls), 2)
        self.assertEqual(json.loads(files[JOB])['id'], 'b'*48)

    def test_start_failure_truthful(self):
        files, calls, replies, _ = exercise(start_failure=True)
        self.assertEqual(replies[0]['code'], 202)
        self.assertEqual(calls, [])
        self.assertEqual(json.loads(files[JOB])['state'], 'failed')

    def test_unexpected_worker_exception_truthful(self):
        files, _, replies, _ = exercise(worker_exception=True)
        self.assertEqual(replies[0]['code'], 202)
        self.assertEqual(json.loads(files[JOB])['state'], 'pending')


if __name__ == '__main__':
    unittest.main()

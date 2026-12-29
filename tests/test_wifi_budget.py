"""No live processes, clocks, locks, boot/state files or network."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import types
import unittest
from unittest.mock import patch
SOURCE = Path(os.environ.get('CONTROLLER_SOURCE', str(Path(__file__).resolve().parents[1] / 'installer/payload/opt/cloudstick-guardian/wifi_controller.py')))
class WifiBudget(unittest.TestCase):
    def exercise(self, decision=0, query=0, target_time=0, target_rc=1, error=False,
                 restore_rc=0, identity=True, profiles=1, weak=False, apply=True,
                 failures=2, cooldown=False, changed=False, busy=False, boot=False,
                 connected=False, missing=False, save_error=False, probe=0, post_probe=0, disabled=False, same=False, save_delay=0):
        m = types.ModuleType('synthetic_controller')
        exec(compile(SOURCE.read_text(), str(SOURCE), 'exec'), m.__dict__)
        clock, active, active_count = [1000.0], ['previous'], [0]
        calls, mutations, saves = [], [], []
        state = dict(boot='old' if boot else 'boot', connection='previous', failures=failures,
                     last_observation=950, observation_reason='weak_signal' if connected else 'internet_failure')
        if cooldown: state['last_attempt'] = 990
        def run(args, capture_output, text, timeout):
            self.assertGreater(timeout, 0)
            self.assertTrue(capture_output and text)
            start = clock[0]
            delay, rc, output = 0, 0, ''
            if args[0] == '/usr/bin/python3':
                delay = decision
                output = json.dumps(dict(decision='CONSIDER_SIGNAL_SWITCH' if weak else 'FAIL', alternative_network={'ssid':'Synthetic'}))
            elif args[0] == 'curl':
                delay = post_probe if mutations else probe
                rc, output = (0, '204' if 'google' in args[-1] else '200') if (connected or active[0] == 'target0' and target_rc == 0) else (1, '')
            elif args[:2] == ('nmcli', '--wait'):
                uuid = args[6]
                mutations.append((uuid, start, timeout))
                active[0] = uuid  # remote failure may follow mutation
                if uuid == 'target0':
                    delay, rc = target_time, target_rc
                    if error: raise RuntimeError('synthetic post-mutation exception')
                else: delay, rc = 30, restore_rc
            elif '--active' in args:
                active_count[0] += 1
                value = active[0]
                if missing: value = ''
                if changed and active_count[0] == 2: value = 'other'
                if mutations and mutations[-1][0] == 'previous':
                    delay = 20
                    if not identity: value = 'other'
                output = value + ':wlan0' if value else ''
            elif 'UUID,TYPE' in args: output = 'previous:wifi' if same else '\n'.join('target%s:wifi'%i for i in range(profiles))
            elif '-g' in args:
                delay = query
                output = 'Synthetic' if args[2] == '802-11-wireless.ssid' else ('no' if disabled else 'yes')
            else: self.fail('Unexpected subprocess')
            calls.append((args, start, timeout))
            clock[0] += min(delay, timeout)
            if delay > timeout: raise subprocess.TimeoutExpired(args, timeout)
            return types.SimpleNamespace(returncode=rc, stdout=output)
        def save(value):
            if save_error and value.get('connection') == 'target0': raise RuntimeError('state failure')
            saves.append(dict(value))
            if value.get("last_attempt") == clock[0]: clock[0] += save_delay
        def flock(*args):
            if busy: raise BlockingIOError()
        out = io.StringIO()
        with patch.object(m.subprocess,'run',side_effect=run), patch.object(m.subprocess,'Popen',side_effect=AssertionError('No process')), patch.object(m.time,'monotonic',side_effect=lambda:clock[0]), patch.object(m.time,'sleep',side_effect=AssertionError('No wait')), patch.object(m,'load',return_value=state), patch.object(m,'save',side_effect=save), patch.object(m.Path,'read_text',return_value='boot'), patch.object(m.Path,'open',return_value=io.StringIO()), patch.object(m.Path,'write_text',side_effect=AssertionError('No file')), patch.object(m.fcntl,'flock',side_effect=flock), patch.object(m.sys,'argv',['controller']+(['--apply'] if apply else [])), contextlib.redirect_stdout(out):
            if busy:
                with self.assertRaises(BlockingIOError): m.main()
            else: m.main()
        return clock[0]-1000, mutations, calls, out.getvalue(), saves
    def test_discovery_expiry(self):
        r=self.exercise(decision=65,query=10)
        self.assertEqual(r[1],[])
        self.assertEqual(r[0],80)
        self.assertEqual(r[2][-1][2],5)
        # Check the pinned installer and the generated recovery controller.
        self.assertIn(r[3].strip(), (
            'STOP: Alternative profile uncertain',
            'WIFI_PROFILE_UNRESOLVED: Could not confirm a unique saved Wi-Fi profile. '
            'No switch attempted. Guardian will check again.',
        ))
    def test_profile_loop_expiry(self):
        r=self.exercise(profiles=1000,query=10)
        self.assertLessEqual(r[0],80)
        self.assertEqual(r[1],[])
        self.assertLess(len(r[2]),20)
    def test_partial_failure_restores_and_checks_identity(self):
        r=self.exercise(decision=20,query=5,target_time=30)
        self.assertEqual([v[0] for v in r[1]],['target0','previous'])
        self.assertLessEqual(r[1][1][1],1080)
        self.assertLessEqual(r[0],140)
        self.assertIn('PREVIOUS_CONNECTION_RESTORED',r[3])
        self.assertTrue(any('--active' in c[0] and c[1]>=r[1][1][1] for c in r[2]))
    def test_insufficient_activation_window(self):
        for kw in (dict(decision=65, query=5), dict(decision=69.999, query=5),
                   dict(decision=40, save_delay=10.001), dict(decision=49.999, save_delay=.002)):
            with self.subTest(kw=kw):
                r=self.exercise(**kw)
                self.assertEqual(r[1], [])
                self.assertNotIn('PREVIOUS_CONNECTION_RESTORED', r[3])
    def test_full_activation_window_boundary(self):
        r=self.exercise(decision=40, save_delay=10, target_time=30)
        self.assertEqual([v[0] for v in r[1]], ['target0','previous'])
        self.assertEqual(r[1][0][2],30)
        self.assertEqual(r[1][1][1],1080)
    def test_timeout_target_reserve(self):
        r=self.exercise(decision=40,target_time=31)
        self.assertEqual(r[1][0][2],30)
        self.assertEqual([v[0] for v in r[1]],['target0','previous'])
        self.assertIn('PREVIOUS_CONNECTION_RESTORED',r[3])
    def test_helper_refuses_short_activation_cap(self):
        m = types.ModuleType('helper_controller')
        exec(compile(SOURCE.read_text(), str(SOURCE), 'exec'), m.__dict__)
        with patch.object(m.time,'monotonic',return_value=0): budget=m.Budget()
        for now in (50.001, 80):
            with self.subTest(now=now), patch.object(m.time,'monotonic',return_value=now), patch.object(m.subprocess,'run',side_effect=AssertionError('No activation')):
                with self.assertRaises(m.ActivationDeferred): m.switch('target0',budget)
    def test_exception_after_mutation(self):
        self.assertIn('PREVIOUS_CONNECTION_RESTORED',self.exercise(error=True)[3])
    def test_save_exception_after_success(self):
        self.assertIn('PREVIOUS_CONNECTION_RESTORED',self.exercise(target_rc=0,save_error=True)[3])
    def test_failed_rollback_truthful(self):
        for kw in ({'restore_rc':1},{'identity':False}):
            with self.subTest(kw=kw):
                r=self.exercise(**kw)
                self.assertIn('ROLLBACK_FAILED',r[3])
                self.assertNotIn('PREVIOUS_CONNECTION_RESTORED',r[3])
    def test_success(self):
        r=self.exercise(target_rc=0)
        self.assertEqual([v[0] for v in r[1]],['target0'])
        self.assertIn('WIFI_FAILOVER_PASS',r[3])
    def test_guards(self):
        for kw in ({'apply':False},{'weak':True,'connected':True},{'failures':0},{'cooldown':True},{'changed':True},{'busy':True},{'boot':True},{'missing':True},{'profiles':2},{'connected':True},{'same':True},{'disabled':True}):
            with self.subTest(kw=kw): self.assertEqual(self.exercise(**kw)[1],[])
    def test_all_subprocess_caps(self):
        r = self.exercise(decision=40,target_time=31)
        for args, start, timeout in r[2]:
            rollback = start >= r[1][1][1]
            self.assertLessEqual(timeout, (1140 if rollback else 1080)-start)
    def test_slow_probe_discovery_no_mutation(self):
        r=self.exercise(decision=75,probe=8)
        self.assertEqual(r[1],[])
        self.assertEqual(r[0],80)
    def test_post_switch_probe_expiry_restores(self):
        r=self.exercise(decision=45,target_time=30,target_rc=0,post_probe=8)
        self.assertEqual([v[0] for v in r[1]],['target0','previous'])
        self.assertIn('PREVIOUS_CONNECTION_RESTORED',r[3])
    def test_original_crosses_parent_before_restoration_starts(self):
        # Original:100 decision+30 profile queries+30 failed activation=160
        # before restoring previous; 210 including restoration verification.
        r=self.exercise(decision=100,query=15,target_time=30)
        self.assertLess(r[0],150,'original exceeds parent before restoration')
        self.assertEqual(r[1],[])
    def test_original_parent_crossing(self):
        # Original:65 decision+20 profiles+30 failed target+30 restore+20 identity=165.
        r=self.exercise(decision=65,query=10,target_time=30)
        self.assertLess(r[0],150,'original exceeds parent deadline')
        self.assertEqual(r[1],[])
if __name__=='__main__': unittest.main(verbosity=2)

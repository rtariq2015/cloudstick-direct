"""Offline fixtures. Never bind a network interface or use saved grants."""
import io
import json
import os
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import Mock, patch

import cloudstick_link as client
import cloudstick_mcp as mcp
import direct_server as server
import link_state as state

IP = '192.168.42.10'
INIT = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
        'params': {'protocolVersion': '2025-11-25', 'capabilities': {},
                   'clientInfo': {'name': 'fixture', 'version': '1'}}}
READY = {'jsonrpc': '2.0', 'method': 'notifications/initialized'}


class Link(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for name, path in [('ROOT', root), ('CERT', root / 'device.pem'), ('KEY', root / 'identity.pem'),
                           ('STATE', root / 'grant.json')]:
            change = patch.object(state, name, path)
            change.start()
            self.addCleanup(change.stop)
        self.first = {'ip': IP, 'dev': 'wlan0', 'generation': 'fixture', 'digest': None, 'enabled': True}
        client.save(state.STATE, self.first)
        self.gate = server.Gate(self.first, '12345678', server.time.monotonic() + 300)

    def enroll(self):
        return self.gate.pair({'code': '12345678'})['token']

    def refresh_case(self):
        self.enterContext(patch.object(server, 'APP', Path(server.__file__)))
        self.identity = self.enterContext(patch.object(server, 'generation', return_value=(1, 2, 3)))
        self.history = self.enterContext(patch.object(server.event_history, 'update_events',
                                                     return_value=[[1, 'trial'], [1, 'confirmed']]))
        self.exec_call = self.enterContext(patch.object(server.os, 'execv'))

    def test_refresh_needs_replaced_receipt_and_finished_update(self):
        self.refresh_case()
        self.enroll()
        server.refresh_if_idle(self.gate, (1, 2, 3))
        self.history.assert_not_called()
        for phase in (None, 'trial', 'recovery-required', 'blocked'):
            self.history.return_value = [] if phase is None else [[10, 'confirmed'], [11, phase], [11, 'offline']]
            server.refresh_if_idle(self.gate, (1, 1, 1))
        self.exec_call.assert_not_called()
        self.history.return_value = [[12, 'trial'], [12, 'recovered'], [12, 'current']]
        server.refresh_if_idle(self.gate, (1, 1, 1))
        self.exec_call.assert_called_once_with('/usr/bin/python3',
                                         ['/usr/bin/python3', '-ISB', str(server.APP), '--resume'])

    def test_refresh_preserves_pairing_and_drains_live_sessions(self):
        self.refresh_case()
        server.refresh_if_idle(self.gate, None)
        self.identity.assert_not_called()
        self.enroll()
        grant = state.STATE.read_bytes()
        _, _, sid = self.gate.dispatch(INIT, None, None)
        server.refresh_if_idle(self.gate, None)
        self.exec_call.assert_not_called()
        expiry = self.gate.sessions[sid][0]
        with patch.object(server.time, 'monotonic', return_value=expiry):
            server.refresh_if_idle(self.gate, None)
        self.exec_call.assert_called_once()
        self.assertFalse(self.gate.sessions)
        self.assertEqual(state.STATE.read_bytes(), grant)

    def test_refresh_defers_busy_or_uncertain_maintenance_and_obeys_pause(self):
        self.refresh_case()
        self.enroll()
        for lockname in ('state.lock', 'maintenance.lock'):
            with state.lock(lockname):
                server.refresh_if_idle(self.gate, None)
        for status in ('pending', 'running', 'interrupted', 'unconfirmed', 'unexpected'):
            with patch.object(server.maintenance, 'current', return_value={'status': status}):
                server.refresh_if_idle(self.gate, None)
        paused = state.change(self.gate.grant, enabled=False)
        server.refresh_if_idle(self.gate, None)
        state.revoke(paused)
        server.refresh_if_idle(self.gate, None)
        self.exec_call.assert_not_called()
        self.assertIsNone(state.grant())

    def test_refresh_rechecks_evidence_before_exec_and_bounds_failed_attempts(self):
        self.refresh_case()
        self.enroll()
        self.identity.side_effect = [PermissionError, None, (1, 2, 3), (1, 5, 6), (1, 8, 9)]
        for _ in range(3):
            server.refresh_if_idle(self.gate, None)
        self.identity.side_effect = None
        self.history.side_effect = [[[2, 'confirmed']], [[2, 'confirmed'], [3, 'trial']]]
        server.refresh_if_idle(self.gate, None)
        self.exec_call.assert_not_called()
        self.history.side_effect = None
        self.exec_call.side_effect = OSError
        for _ in range(4):
            server.refresh_if_idle(self.gate, None)
        self.assertEqual(self.exec_call.call_count, 2)
        self.assertTrue(self.gate.valid())

    def test_generation_rejects_unsafe_sources(self):
        path = state.ROOT / 'receipt'
        self.assertIsNone(server.generation(path))
        path.symlink_to(state.STATE)
        with self.assertRaises(ValueError):
            server.generation(path)
        path.unlink()
        path.touch()
        path.chmod(0o666)
        with self.assertRaises(ValueError):
            server.generation(path)

    def test_only_private_addresses(self):
        for ip in ('10.1.1.9', '172.31.0.2', IP, '100.64.0.1'):
            self.assertEqual(client.address(ip), ip)
        for ip in ('127.0.0.1', '0.0.0.0', '8.8.8.8', '::1', 'localhost', '169.254.1.1', '10.0.0.1/path'):
            with self.assertRaises(ValueError):
                client.address(ip)

    def test_only_tailscale_interface_for_shared_range(self):
        data = [{'ifname': dev, 'addr_info': [{'local': ip}]} for dev, ip in
                [('wlan0', '100.64.0.2'), ('tailscale0', '100.64.0.3'), ('eth0', IP)]]
        with patch.object(state.subprocess, 'run', return_value=Mock(stdout=json.dumps(data))):
            self.assertEqual(state.interfaces(), {'100.64.0.3': 'tailscale0', IP: 'eth0'})

    def test_one_use(self):
        token = self.enroll()
        self.assertFalse(self.gate.pair({'code': '12345678'}))
        self.assertFalse(self.gate.authorized('Bearer ' + '0' * 64))
        self.assertTrue(self.gate.authorized('Bearer ' + token))
        self.assertNotIn(token, state.STATE.read_text())
        self.assertEqual(state.STATE.stat().st_mode & 0o777, 0o600)

    def test_two_attempts(self):
        for _ in range(2):
            self.assertIsNone(self.gate.pair({'code': '12345679'}))
        self.assertFalse(self.gate.valid())
        self.assertIsNone(self.enroll_attempt())

    def enroll_attempt(self):
        return self.gate.pair({'code': '12345678'})

    def test_shared_deadline(self):
        with patch.object(server.time, 'monotonic', return_value=50):
            code, until = server.invitation(io.StringIO('12345678 350.0\n'))
        with patch.object(server.time, 'monotonic', return_value=120):
            gate = server.Gate(self.first, code, until)
            self.assertTrue(gate.valid())
        with patch.object(server.time, 'monotonic', return_value=350):
            self.assertIsNone(gate.pair({'code': code}))
            self.assertIsNone(state.grant()['digest'])

    def test_missing_expired_or_extended_invitation(self):
        with patch.object(server.time, 'monotonic', return_value=100):
            for line in ('12345678', '12345678 nan', '12345678 100', '12345678 401', '1234 110'):
                with self.assertRaises(ValueError):
                    server.invitation(io.StringIO(line + '\n'))

    def test_no_listener_after_expiry(self):
        with patch.object(server, 'Listener') as listener, patch.object(server.signal, 'signal'):
            server.serve(self.first, '12345678', 0)
            listener.assert_not_called()

    def test_expired(self):
        self.gate.until = 0
        self.assertIsNone(self.enroll_attempt())

    def test_pause_resume_revoke(self):
        auth = 'Bearer ' + self.enroll()
        paused = state.change(state.grant(), enabled=False)
        self.assertFalse(self.gate.authorized(auth))
        resumed = state.change(paused, enabled=True)
        new = server.Gate(resumed, None)
        self.assertTrue(new.authorized(auth))
        state.revoke(resumed)
        self.assertFalse(new.authorized(auth))
        with self.assertRaises(ValueError):
            state.change(resumed, enabled=True)

    def test_stale_control(self):
        self.enroll()
        with self.assertRaises(ValueError):
            state.revoke(self.first)
        self.assertTrue(state.grant()['digest'])

    def test_protocol(self):
        gate = self.gate
        self.enroll()
        self.assertEqual(gate.dispatch(INIT, None, 'example')[0], 400)
        status, result, sid = gate.dispatch(INIT, None, None)
        self.assertEqual(status, 200)
        self.assertEqual(result['result']['serverInfo']['version'], '0.7.0-preview.33')
        self.assertEqual(gate.dispatch(READY, sid, '2024-11-05')[0], 400)
        self.assertEqual(gate.dispatch(READY, 'missing', None)[0], 404)
        self.assertEqual(gate.dispatch(READY, sid, None)[0], 202)
        _, answer, _ = gate.dispatch(dict(INIT, method='tools/list', params={}), sid, None)
        self.assertEqual(len(answer["result"]["tools"]), 9)
        self.assertIn('cloudstick_recent_events', [item['name'] for item in answer['result']['tools']])
        with patch.object(state, 'expired', return_value=True):
            self.assertEqual(gate.dispatch(READY, sid, None)[0], 404)

    def test_session_cap(self):
        self.enroll()
        for _ in range(4):
            self.assertEqual(self.gate.dispatch(INIT, None, None)[0], 200)
        self.assertEqual(self.gate.dispatch(INIT, None, None)[0], 429)

    def route(self, token, method='POST', more=(), data=None, host=None):
        body = json.dumps(INIT).encode() if data is None else data
        h = server.Handler.__new__(server.Handler)
        h.server = Mock(gate=self.gate)
        h.path, h.command, h.request_version = '/mcp', method, 'HTTP/1.1'
        h.rfile = io.BytesIO(body)
        h.headers = Message()
        for key, value in [('Host', host or IP + ':8743'), ('Content-Type', 'application/json'),
                           ('Accept', 'application/json, text/event-stream'), ('Authorization', 'Bearer ' + token),
                           ('Content-Length', str(len(body))), *more]:
            h.headers[key] = value
        h.reply = lambda status, *_: status
        return h.route()

    def test_http_constraints(self):
        token = self.enroll()
        self.assertEqual(self.route(token), 200)
        self.assertEqual(self.route(token, 'GET'), 405)
        self.assertEqual(self.route(''), 401)
        self.assertEqual(self.route(token, more=[('Origin', 'https://example.invalid')]), 403)
        self.assertEqual(self.route(token, host='example.invalid'), 400)
        for key in ('Transfer-Encoding', 'Authorization', 'Content-Length'):
            self.assertEqual(self.route(token, more=[(key, 'bad')]), 400)
        self.assertEqual(self.route(token, data=b'x' * (mcp.LIMIT + 1)), 413)
        self.assertEqual(self.route(token, data=b'{"id":1,"id":2}'), 400)

    def test_no_exchange_on_cancel(self):
        target = state.ROOT / 'profile'
        with patch.object(client.ssl, 'get_server_certificate', return_value='fixture'), \
                patch.object(client, 'fingerprint', return_value='example'), patch.object(client, 'exchange') as post:
            self.assertFalse(client.enroll(IP, '12345678', lambda _: False, target))
            post.assert_not_called()
            self.assertFalse(target.exists())

    def test_private_permissions(self):
        os.chmod(state.STATE, 0o644)
        with self.assertRaises(PermissionError):
            state.grant()

    def test_one_pairing_writer_including_forget(self):
        target = state.ROOT / 'client' / 'profile.json'
        profile = {'ip': IP, 'cert': 'fixture'}

        def send(*args, **kwargs):
            with self.assertRaises(client.ProfileChanged):
                client.complete(profile, '12345678', target)
            return {'token': 'a' * 64}, None

        with patch.object(client, 'exchange', side_effect=send) as post:
            self.assertTrue(client.complete(profile, '12345678', target))
            with self.assertRaises(client.ProfileChanged):
                client.complete(profile, '12345678', target)
            post.assert_called_once()
        original = client.revision(target)
        with client.profile_lock(target), self.assertRaises(client.ProfileChanged):
            client.forget_profile(target, original)
        self.assertEqual(client.revision(target), original)
        client.forget_profile(target, original)
        self.assertFalse(target.exists())

    def test_old_link_window_blocks_pairing_and_removal_until_closed(self):
        folder = state.ROOT / 'client'
        target = folder / 'profile.json'
        profile = {'ip': IP, 'cert': 'fixture'}
        processes = state.ROOT / 'processes'
        old = processes / '98765432'
        old.mkdir(parents=True)
        (old / 'comm').write_text('python3\n')
        with patch.object(client, 'CLIENT', folder), patch.object(client, 'PROCESSES', processes), \
                patch.object(client, 'exchange', return_value=({'token': 'a' * 64}, None)) as post:
            for command in (b'/usr/bin/python3\0-IB\0/usr/share/cloudstick-link/start.py\0',
                            b'python3\0-IB\0CloudStick-Link-33-R4.py\0--pair\0',
                            b'python3\0-IB\0cloudstick_link.py\0--pair\0'):
                (old / 'cmdline').write_bytes(command)
                with self.assertRaises(client.LinkWindowOpen):
                    client.complete(profile, '12345678', target)
                post.assert_not_called()
                self.assertFalse(target.exists())
            (old / 'cmdline').write_bytes(b'python3\0-ISB\0/usr/bin/cloudstick-link-mcp\0')
            self.assertTrue(client.complete(profile, '12345678', target))
            post.assert_called_once()
            expected = client.revision(target)
            (old / 'cmdline').write_bytes(b'python3\0-IB\0/usr/share/cloudstick-link/start.py\0')
            with self.assertRaises(client.LinkWindowOpen):
                client.forget_profile(target, expected)
            self.assertEqual(client.revision(target), expected)
            (old / 'cmdline').unlink()
            client.forget_profile(target, expected)
            self.assertFalse(target.exists())

    def test_other_window_appears_after_send(self):
        target = state.ROOT / 'client' / 'profile.json'
        with patch.object(client, 'other_link_window', side_effect=[False, True]), \
                patch.object(client, 'exchange', return_value=({'token': 'a'*64}, None)) as send:
            with self.assertRaises(OSError):
                client.complete({'ip': IP}, '12345678', target)
            send.assert_called_once()
            self.assertFalse(target.exists())

    def test_exclusive_publish_preserves_an_intervening_save(self):
        target = state.ROOT / 'client' / 'profile.json'
        other = {'ip': IP, 'token': 'b' * 64}

        def send(*args, **kwargs):
            client.save(target, other)
            return {'token': 'a' * 64}, None

        with patch.object(client, 'exchange', side_effect=send), self.assertRaises(FileExistsError):
            client.complete({'ip': IP}, '12345678', target)
        self.assertEqual(client.read(target), other)
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_legacy_client_sees_the_slot_through_the_final_save(self):
        target = state.ROOT / 'client' / 'profile.json'
        write = client.save

        def slow_write(path, data, **kwargs):
            # The 42.15 window checks exists() before sending its code.
            self.assertTrue(path.exists())
            self.assertEqual(path.read_bytes(), b'')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            write(path, data, **kwargs)

        with patch.object(client, 'exchange', return_value=({'token': 'a'*64}, None)), \
                patch.object(client, 'save', side_effect=slow_write):
            self.assertTrue(client.complete({'ip': IP}, '12345678', target))
        self.assertEqual(client.read(target)['ip'], IP)
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_reservation_never_cleans_up_another_pairing(self):
        target = state.ROOT / 'client' / 'profile.json'
        other = {'ip': IP, 'token': 'b'*64}
        write = client.save

        def change(path, data, **kwargs):
            write(path, other)
            write(path, data, **kwargs)

        with patch.object(client, 'exchange', return_value=({'token': 'a'*64}, None)), \
                patch.object(client, 'save', side_effect=change), self.assertRaises(FileExistsError):
            client.complete({'ip': IP}, '12345678', target)
        self.assertEqual(client.read(target), other)
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_reservation_released_after_interrupted_write(self):
        target = state.ROOT / 'client' / 'profile.json'
        for method in ('link', 'fsync', 'replace'):
            with self.subTest(method=method), patch.object(client.os, method, side_effect=OSError), \
                    patch.object(client, 'exchange', return_value=({'token': 'a'*64}, None)), \
                    self.assertRaises(OSError):
                client.complete({'ip': IP}, '12345678', target)
            self.assertEqual(list(target.parent.iterdir()), [])

    def test_connector_checks_profile_at_each_retry_and_before_reply(self):
        target = state.ROOT / 'client' / 'profile.json'
        profile = {'ip': IP, 'token': 'a'*64}
        ping = {'jsonrpc': '2.0', 'method': 'ping', 'id': 2}
        stream = b''.join(json.dumps(x).encode() + b'\n' for x in (INIT, READY, ping))
        for change in ('forget', 'switch', 'resave', 'keep'):
            for step in (3, 4, 5, 6):
                with self.subTest(action=change, step=step):
                    client.save(target, profile)
                    calls = []
                    out = io.StringIO()

                    def respond(current, body, sid=None, *, calls=calls, step=step, change=change):
                        self.assertEqual(current, profile)
                        calls.append(json.loads(body)['method'] if body else 'close')
                        if len(calls) == step:
                            if change == 'forget':
                                target.unlink()
                            elif change == 'switch':
                                client.save(target, dict(profile, token='b'*64))
                            elif change == 'resave':
                                client.save(target, profile)
                        if len(calls) == 3:
                            raise client.ExpiredSession
                        return ({'ok': True} if len(calls) == 6 else None), 'session'

                    with patch.object(client, 'exchange', side_effect=respond):
                        client.forward(target, io.BytesIO(stream), out)
                    if change == 'keep':
                        self.assertEqual(calls, ['initialize', 'notifications/initialized', 'ping',
                                                 'initialize', 'notifications/initialized', 'ping', 'close'])
                        self.assertTrue(json.loads(out.getvalue())['ok'])
                    else:
                        self.assertEqual(len(calls), step)
                        self.assertEqual(out.getvalue(), '')

    def test_connector_discards_first_response_after_forget(self):
        target = state.ROOT / 'client' / 'profile.json'
        client.save(target, {'ip': IP})

        def forget(*args):
            target.unlink()
            return {'ok': True}, 'session'

        output = io.StringIO()
        with patch.object(client, 'exchange', side_effect=forget) as send:
            client.forward(target, io.BytesIO(json.dumps(INIT).encode()), output)
        self.assertEqual(output.getvalue(), '')
        send.assert_called_once()

    def test_failed_saves_remove_temporary_records(self):
        target = state.ROOT / 'client' / 'profile.json'
        for method in ('fsync', 'replace', 'link'):
            with self.subTest(method=method), patch.object(client.os, method, side_effect=OSError), \
                    self.assertRaises(OSError):
                client.save(target, {'token': 'a' * 64}, replace=method != 'link')
            self.assertEqual(list(target.parent.iterdir()), [])
        with self.assertRaises(TypeError):
            client.save(target, {'token': object()})
        self.assertEqual(list(target.parent.iterdir()), [])

    def test_dangling_profile_is_never_replaced(self):
        target = state.ROOT / 'broken'
        target.symlink_to(state.ROOT / 'missing')
        with patch.object(client, 'exchange') as post, self.assertRaises(client.ProfileChanged):
            client.complete({'ip': IP}, '12345678', target)
        post.assert_not_called()
        self.assertTrue(target.is_symlink())

    def test_bounded_helper(self):
        with self.assertRaises(OSError):
            mcp.capture(['/usr/bin/python3', '-ISB', '-c', 'print("x"*40000)'])

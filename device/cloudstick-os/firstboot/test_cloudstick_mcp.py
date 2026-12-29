"""Synthetic, offline protocol and data minimization tests."""
import io
import json
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cloudstick_mcp as mcp

HELLO = {'protocolVersion': '2025-11-25', 'clientInfo': {'name': 'test', 'version': '1'}, 'capabilities': {}}


def packet(method, **params):
    return {'jsonrpc': '2.0', 'id': 'client-1', 'method': method, 'params': params}


def replay(data):
    output = io.StringIO()
    mcp.serve(io.BytesIO(data), output)
    return [json.loads(line) for line in output.getvalue().splitlines()]


def ready():
    session = mcp.Session()
    session.handle(packet('initialize', **HELLO))
    session.handle({'jsonrpc': '2.0', 'method': 'notifications/initialized'})
    return session


class Protocol(unittest.TestCase):
    def test_negotiation(self):
        for v in (*mcp.VERSIONS, 'other'):
            init = packet('initialize', **dict(HELLO, protocolVersion=v))
            result = mcp.Session().handle(init)
            self.assertEqual(result['id'], 'client-1')
            self.assertEqual(result['result']['protocolVersion'], v if v != 'other' else mcp.VERSIONS[0])
            self.assertEqual(set(result['result']['capabilities']), {'tools'})

    def test_sequence(self):
        session = mcp.Session()
        self.assertIn('error', session.handle(packet('tools/list')))
        self.assertIn('error', session.handle(packet('initialize')))
        session.handle(packet('initialize', **HELLO))
        self.assertIn('error', session.handle(packet('initialize', **HELLO)))
        self.assertIn('error', session.handle(packet('tools/list')))
        self.assertEqual(session.handle(packet('ping'))['result'], {})

    def test_readonly_contract(self):
        tools = ready().handle(packet('tools/list'))['result']['tools']
        self.assertEqual([t['name'] for t in tools], ['cloudstick_resources', 'cloudstick_health'])
        for t in tools:
            self.assertTrue(t['annotations']['readOnlyHint'])
            self.assertFalse(t['inputSchema']['additionalProperties'])
            self.assertEqual(t['inputSchema']['properties'], {})

    def test_reject_unlisted_and_extra_parameters(self):
        session = ready()
        for params in ({}, {'name': 'shell'}, {'name': ['cloudstick_health']},
                       *({'name': 'cloudstick_health', 'arguments': v}
                         for v in ('secret', [], None, {'path': 'secret'}, {'command': 'secret'})),
                       {'name': 'cloudstick_resources', 'extra': 1}):
            answer = session.handle(packet('tools/call', **params))
            self.assertEqual(answer['error']['code'], -32602)
            self.assertNotIn('secret', str(answer))
        self.assertEqual(session.handle(packet('resources/read'))['error']['code'], -32601)

    def test_bad_json_and_recovery(self):
        for bad in (b'\xff', b'{', b'{"id":1,"id":2}', b'NaN', b'[' * 1500):
            errors, reply = replay(bad + b'\n' + json.dumps(packet('ping')).encode() + b'\n')
            self.assertEqual(errors['error']['code'], -32700)
            self.assertEqual(reply['result'], {})

    def test_invalid_ids(self):
        for val in (None, True, [], {}):
            self.assertEqual(mcp.Session().handle(dict(packet('ping'), id=val))['error']['code'], -32600)

    def test_oversize_disconnect(self):
        self.assertEqual(replay(b'x' * (mcp.LIMIT + 1) + b'\n{}\n'), [])

    def test_notifications_have_no_effect(self):
        msg = packet('tools/call', name='cloudstick_resources')
        del msg['id']
        session = ready()
        self.assertIsNone(session.handle(msg))
        self.assertFalse(session.cache)

    def test_expiry_and_no_cross_session_cache(self):
        read = Mock(side_effect=[{'value': n} for n in range(3)])
        msg = packet('tools/call', name='cloudstick_health')
        with patch.dict(mcp.TOOLS, cloudstick_health=(read, 'test')), patch.object(mcp.time, 'monotonic') as clock:
            session = ready()
            for t, value, age in ((1, 0, 0), (10, 0, 9), (11, 1, 0)):
                clock.return_value = t
                result = session.handle(msg)['result']
                self.assertEqual(result['structuredContent'], {'value': value, 'age_seconds': age})
                self.assertEqual(json.loads(result['content'][0]['text']), result['structuredContent'])
            self.assertEqual(ready().handle(msg)['result']['structuredContent']['value'], 2)

    def test_observation_failure_is_redacted(self):
        with patch.dict(mcp.TOOLS, cloudstick_health=(Mock(side_effect=OSError('secret')), 'test')):
            result = ready().handle(packet('tools/call', name='cloudstick_health'))['result']
            self.assertTrue(result['isError'])
            self.assertNotIn('secret', str(result))

    def test_health_minimizes_data(self):
        readings = SimpleNamespace(service_status=lambda _: {'cloudstick-filen-usb.service': 'active',
                                                           'other': 'secret'},
                                   readonly_mount=lambda: True)
        outputs = [subprocess.CompletedProcess([], 0, s) for s in ['wifi:connected\nother:secret', 'portal']]
        with patch.dict(sys.modules, readings=readings), patch.object(mcp, 'capture', side_effect=outputs):
            data = mcp.health()
        self.assertEqual(data['filen'], 'active')
        self.assertEqual(data['backup_verification'], 'not_checked')
        self.assertEqual(data['connectivity'], 'portal')
        self.assertNotIn('secret', str(data))

    def test_unknowns_are_preserved(self):
        readings = SimpleNamespace(service_status=lambda _: {}, readonly_mount=lambda: None)
        with patch.dict(sys.modules, readings=readings), patch.object(mcp, 'capture', side_effect=OSError):
            data = mcp.health()
        self.assertIsNone(data['usb_readonly'])
        for key in ('guardian', 'filen', 'wifi', 'connectivity'):
            self.assertEqual(data[key], 'unknown')

    def test_resource_units(self):
        with patch('builtins.open', return_value=io.StringIO('MemTotal: 300 kB\nMemAvailable: 10 kB\n')), \
                patch.object(mcp.os, 'statvfs', return_value=SimpleNamespace(f_frsize=512, f_bavail=10)):
            self.assertEqual(mcp.resources(), {'total_ram_bytes': 307200, 'available_ram_bytes': 10240,
                                              'system_free_bytes': 5120})

"""Safe native presentation and request-boundary regressions; no SSH or sockets."""
import errno
import unittest
from unittest.mock import Mock, patch

import test_sftp_session
from paramiko import SSHException
from sftp_policy import Refused
from sftp_session import safe_error
from sftp_transfer import Interrupted
from ssh_connection import ConnectionBlocked

SENTINEL = 'RAW-server-credential-password-/private/filename'
PERMISSION = 'Permission denied by current SSH account or local filesystem; privileges unchanged'


class SafeErrors(unittest.TestCase):
    def test_fixed_errno_messages_do_not_include_exception_or_filename(self):
        for number, code, message in (
            (errno.EACCES, 'PERMISSION_DENIED', PERMISSION),
            (errno.EPERM, 'PERMISSION_DENIED', PERMISSION),
            (errno.ENOENT, 'ENTRY_UNAVAILABLE', 'File or folder unavailable; refresh'),
            (errno.ENOSPC, 'STORAGE_FULL', 'Storage full on remote or local filesystem; free space before a fresh explicit retry'),
        ):
            with self.subTest(errno=number):
                result = safe_error(OSError(number, SENTINEL, SENTINEL))
                self.assertEqual(result, dict(code=code, message=message))
                self.assertNotIn(SENTINEL, str(result))
                self.assertNotIn('no effects', result['message'])
        self.assertEqual(safe_error(PermissionError(SENTINEL))['message'], PERMISSION)

    def test_invalid_utf8_is_fixed_and_local_refused_remains_literal(self):
        error = UnicodeDecodeError('utf8', b'\xff', 0, 1, SENTINEL)
        self.assertEqual(safe_error(error), dict(code='INVALID_UTF8', message='Invalid UTF-8 name refused'))
        literal = 'Plan is stale; review a fresh plan'
        self.assertEqual(safe_error(Refused(literal)), dict(code='OPERATION_REFUSED', message=literal))

    def test_changed_context_is_fixed_without_guessing_specific_cause(self):
        result = safe_error(ConnectionBlocked(SENTINEL))
        self.assertEqual(result['code'], 'CONTEXT_CHANGED')
        self.assertIn('Enrolled session context changed or unavailable', result['message'])
        self.assertNotIn(SENTINEL, str(result))

    def test_interruption_preserves_partial_outcome_warning(self):
        for error in (Interrupted(SENTINEL), EOFError(SENTINEL), ConnectionError(SENTINEL), SSHException(SENTINEL)):
            with self.subTest(error=type(error).__name__):
                result = safe_error(error)
                self.assertEqual(result['code'], 'CONNECTION_INTERRUPTED')
                self.assertIn('completed entries remain', result['message'])
                self.assertIn('Inspect unverified outcomes', result['message'])
                self.assertNotIn(SENTINEL, str(result))

    def test_unknown_errors_use_generic_fallback(self):
        for error in (OSError(errno.EIO, SENTINEL, SENTINEL), ValueError(SENTINEL)):
            self.assertEqual(safe_error(error), dict(code='OPERATION_REFUSED', message='File operation failed safely'))


class RequestErrors(unittest.TestCase):
    setUp = test_sftp_session.Sessions.setUp

    def test_actual_request_boundary_emits_safe_errno_and_no_completion(self):
        self.owner._requests.put(('safe-request', 'list', {'path': '/home/pi'}))
        process = Mock()
        def denied(*_):
            self.owner._stop.set()
            raise PermissionError(errno.EACCES, SENTINEL, SENTINEL)
        with (patch('sftp_session.subprocess.Popen', return_value=process),
              patch('sftp_session.PipeStream') as stream,
              patch('sftp_session.CheckedClient', return_value=self.wire.client),
              patch.object(self.owner, '_context_check'),
              patch.object(self.owner, '_exited', return_value=False),
              patch.object(self.owner, '_cleanup'),
              patch.object(self.owner, '_list', side_effect=denied)):
            stream.return_value.poisoned = False
            self.owner._inside_trust(self.owner.context.endpoint, '/tmp/cloudstick-trust-fixture/known_hosts')
        events = self.owner.events()
        errors = [e for e in events if e['event'] == 'error']
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]['request_id'], 'safe-request')
        self.assertEqual(errors[0]['code'], 'PERMISSION_DENIED')
        self.assertEqual(errors[0]['message'], PERMISSION)
        self.assertNotIn(SENTINEL, str(events))
        self.assertFalse(any(e.get('state') == 'complete' for e in events))


if __name__ == '__main__':
    unittest.main()

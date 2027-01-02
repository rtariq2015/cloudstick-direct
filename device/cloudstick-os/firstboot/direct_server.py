"""Private, opt-in, sequential Streamable HTTP endpoint for one paired client."""
import hashlib
import json
import os
import re
import resource
import secrets
import signal
import socket
import socketserver
import ssl
import stat
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

APP = Path('/usr/share/cloudstick-first-setup/direct_server.py')
RECEIPT = Path('/var/lib/cloudstick-public-status/installation.json')


def generation(path):
    """Identity of a root-owned, atomically replaced file, independent of wall time."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_mode & 0o022:
        raise ValueError('Unsafe installation record')
    return info.st_dev, info.st_ino, info.st_ctime_ns


loaded = None
if __name__ == '__main__':
    # The updater replaces this receipt *after* installing the complete package
    # set, including on rollback. Take the baseline before importing that set.
    try:
        loaded = generation(RECEIPT)
    except (OSError, ValueError):
        # An unavailable receipt must not prevent the user from diagnosing it.
        pass
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloudstick_mcp as mcp
import event_history
import link_state as state
import maintenance
from cloudstick_link import PORT, address

MAX_SESSIONS = 4
SESSION_SECONDS = 900


def digest(token):
    return hashlib.sha256(token.encode('ascii')).hexdigest()


class Deadline(BaseException):
    """An absolute deadline includes TLS handshake, HTTP parsing and observation."""


def timeout(*_):
    raise Deadline


class Gate:
    def __init__(self, grant, code, until=0):
        self.grant = grant
        self.code = code
        self.attempts = 2
        self.until = until
        self.sessions = {}
        self.cache = {}
        self.refresh_attempts = 0

    def valid(self):
        return (self.grant == state.grant() and self.grant['enabled'] and
                (self.grant['digest'] or (self.attempts and not state.expired(self.until))))

    def pair(self, data):
        if not self.code or not self.valid():
            return None
        self.attempts -= 1
        if (not isinstance(data, dict) or set(data) != {'code'} or not isinstance(data['code'], str)
                or not data['code'].isascii() or not secrets.compare_digest(self.code, data['code'])):
            return None
        self.code = None
        token = secrets.token_hex(32)
        self.grant = state.change(self.grant, digest=digest(token))
        return {'token': token}

    def authorized(self, auth):
        if not self.grant['digest'] or not re.fullmatch('Bearer [0-9a-f]{64}', auth):
            return False
        return secrets.compare_digest(self.grant['digest'], digest(auth[7:])) and self.valid()

    def prune(self):
        self.sessions = {k: v for k, v in self.sessions.items() if not state.expired(v[0])}

    def dispatch(self, msg, sid, version):
        self.prune()
        if version is not None and version not in mcp.VERSIONS:
            return 400, None, None
        if sid and sid not in self.sessions:
            return 404, None, None
        if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0' or not isinstance(msg.get('method'), str):
            return 400, None, None
        if msg.get('method') == 'initialize':
            if sid or 'id' not in msg:
                return 400, None, None
            if len(self.sessions) >= MAX_SESSIONS:
                return 429, None, None
            session = mcp.Session(self.grant)
            session.cache = self.cache
            answer = session.handle(msg)
            if 'result' in answer:
                # Paired Link opts in on overview refresh only. Keep URLs out of
                # diagnostic tools, event history, logs and ordinary MCP replies.
                if msg['params'].get('_meta') == {'cloudstick/website': True}:
                    import setup_progress
                    answer['result']['_meta'] = {'cloudstick/website': setup_progress.website_address()}
                sid = secrets.token_hex(24)
                self.sessions[sid] = (time.monotonic() + SESSION_SECONDS, session,
                                      answer['result']['protocolVersion'])
            return 200, answer, sid
        if not sid:
            return 400, None, None
        _, session, negotiated = self.sessions[sid]
        if version and version != negotiated:
            return 400, None, None
        answer = session.handle(msg)
        return (202 if answer is None else 200), answer, None


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_):
        pass

    def reply(self, status, result=None, sid=None):
        raw = b'' if result is None else json.dumps(result, separators=(',', ':')).encode()
        self.close_connection = True
        self.send_response_only(status)
        self.send_header('Connection', 'close')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(raw)))
        if raw:
            self.send_header('Content-Type', 'application/json')
        if status == 405:
            self.send_header('Allow', 'POST, DELETE')
        if status == 401:
            self.send_header('WWW-Authenticate', 'Bearer')
        if sid:
            self.send_header('Mcp-Session-Id', sid)
        self.end_headers()
        if raw:
            self.wfile.write(raw)

    def send_error(self, code, *_args, **_kwargs):
        self.reply(code)

    def handle_expect_100(self):
        self.reply(417)
        return False

    def route(self):
        gate = self.server.gate
        headers = self.headers
        if 'Origin' in headers:
            return self.reply(403)
        if (self.request_version != 'HTTP/1.1' or self.path not in ('/pair', '/mcp')
                or headers.get('Host') != f"{gate.grant['ip']}:{PORT}"
                or 'Transfer-Encoding' in headers or 'Content-Encoding' in headers
                or any(len(headers.get_all(k)) != 1 for k in headers)):
            return self.reply(400)
        sid = headers.get('Mcp-Session-Id')
        if self.path == '/mcp':
            if not gate.authorized(headers.get('Authorization', '')):
                return self.reply(401)
            if self.command == 'DELETE':
                return self.reply(204 if gate.sessions.pop(sid, None) else 404)
        elif not gate.code or 'Authorization' in headers:
            return self.reply(403)
        if self.command != 'POST':
            return self.reply(405)
        if headers.get_content_type() != 'application/json':
            return self.reply(415)
        if self.path == '/mcp':
            accepts = {s.strip().split(';')[0] for s in headers.get('Accept', '').lower().split(',')}
            if not {'application/json', 'text/event-stream'} <= accepts:
                return self.reply(406)
        length = headers.get('Content-Length', '')
        if not re.fullmatch('[0-9]{1,5}', length) or not 1 <= int(length) <= mcp.LIMIT:
            return self.reply(413)
        body = self.rfile.read(int(length))
        if len(body) != int(length):
            return self.reply(400)
        try:
            msg = json.loads(body.decode('utf-8'), object_pairs_hook=mcp.unique, parse_constant=mcp.reject_constant)
        except (ValueError, RecursionError):
            return self.reply(400)
        if self.path == '/pair':
            answer = gate.pair(msg)
            return self.reply(200, answer) if answer else self.reply(403)
        if not gate.valid():
            return self.reply(403)
        result = gate.dispatch(msg, sid, headers.get('Mcp-Protocol-Version'))
        return self.reply(*result) if gate.valid() else self.reply(403)

    do_GET = do_DELETE = do_POST = route


class Listener(socketserver.TCPServer):
    allow_reuse_address = True
    request_queue_size = 4

    def __init__(self, gate):
        self.gate = gate
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.context.load_cert_chain(state.CERT, state.KEY)
        self.context.num_tickets = 0
        super().__init__((address(gate.grant['ip']), PORT), Handler)
        self.timeout = 1
        self.window = time.monotonic()
        self.count = 0

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, self.gate.grant['dev'].encode() + b'\0')
        super().server_bind()

    def handle_error(self, *_):
        # Never print raw headers, peer addresses, request bodies or tracebacks.
        pass

    def process_request(self, request, client_address):
        now = time.monotonic()
        if now - self.window >= 60:
            self.window, self.count = now, 0
        self.count += 1
        try:
            if self.count > 120:
                time.sleep(.1)
                return
            signal.alarm(15)
            request.settimeout(4)
            with self.context.wrap_socket(request, server_side=True) as tls:
                self.finish_request(tls, client_address)
        except (Deadline, OSError):
            pass
        finally:
            signal.alarm(0)
            request.close()


def invitation(stream):
    line = stream.readline(64)
    match = re.fullmatch(r'([0-9]{8}) ([0-9]+(?:[.][0-9]+)?)\n', line)
    if not match:
        raise ValueError('Invalid invitation')
    until = float(match[2])
    now = time.monotonic()
    if not now < until <= now + 300:
        raise ValueError('Expired or invalid deadline')
    return match[1], until


def settled():
    # A subsequent check can append "current" or "offline". Never use an
    # earlier success while a later transaction is replacing or repairing files.
    for _, event in reversed(event_history.update_events()):
        if event in ('confirmed', 'recovered'):
            return True
        if event in ('trial', 'recovery-required', 'blocked'):
            return False
    return False


def refresh_if_idle(gate, baseline):
    """Switch only this paired process, between requests. Never change consent."""
    if gate.code or not gate.grant.get('digest') or gate.refresh_attempts >= 2:
        return
    try:
        receipt = generation(RECEIPT)
        if receipt is None or receipt == baseline:
            return
        gate.prune()
        if gate.sessions or not settled():
            return
        with state.lock('maintenance.lock'), state.lock('state.lock'):
            if not gate.valid():
                return
            job = maintenance.current(gate.grant)
            if job is not None and (job['status'] in ('pending', 'running', 'unconfirmed', 'check_unconfirmed')
                                    or job['status'] not in event_history.ALLOWED['maintenance']):
                return
            if (Path(__file__) != APP or not generation(APP)
                    or receipt != generation(RECEIPT) or not settled()):
                return
            # Close-on-exec drops the listener and locks. The normal resume
            # path rechecks the grant, interface and singleton before binding.
            gate.refresh_attempts += 1
            os.execv('/usr/bin/python3', ['/usr/bin/python3', '-ISB', str(APP), '--resume'])
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        # Busy desktop, unreadable evidence or exec failure. Keep serving.
        return


def serve(grant, code, until):
    signal.signal(signal.SIGALRM, timeout)
    gate = Gate(grant, code, until)
    if not gate.valid():
        return
    with Listener(gate) as server:
        while gate.valid():
            refresh_if_idle(gate, loaded)
            server.handle_request()


def main():
    if os.geteuid() == 0 or not sys.flags.isolated or not sys.flags.no_site:
        raise SystemExit(2)
    if not state.STATE.exists():
        return
    os.umask(0o077)
    os.environ.clear()
    os.environ.update(LC_ALL='C', PATH='/usr/bin:/bin')
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 2**20, 128 * 2**20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    grant = state.grant()
    if not grant or not grant['enabled']:
        return
    code, until = None, 0
    if sys.argv[1:] == ['--pair'] and grant['digest'] is None:
        code, until = invitation(sys.stdin)
    elif sys.argv[1:] != ['--resume'] or not grant['digest']:
        return
    with state.lock('listener.lock'):
        for _ in range(60):
            if grant != state.grant() or (code and state.expired(until)):
                return
            if state.interfaces().get(grant['ip']) == grant['dev']:
                serve(grant, code, until)
                return
            time.sleep(2)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit(1) from None

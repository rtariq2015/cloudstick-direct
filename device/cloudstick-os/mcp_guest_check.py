"""Lab only. Exercise the installed stdio server with synthetic local data."""
import hashlib
import json
import os
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

COMMAND = '/usr/bin/cloudstick-mcp'
HEALTH = 'cloudstick_health'
RAM = 'cloudstick_resources'


def memory(pid, field='VmRSS'):
    try:
        for line in Path(f'/proc/{pid}/status').read_text().splitlines():
            if line.startswith(field + ':'):
                return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return 0


def monitor(pid, stop, samples):
    while not stop.wait(0.05):
        try:
            children = Path(f'/proc/{pid}/task/{pid}/children').read_text().split()
            samples.append(memory(pid) + sum(memory(child) for child in children))
        except OSError:
            return


def ticks(pid):
    fields = Path(f'/proc/{pid}/stat').read_text().split()
    return int(fields[13]) + int(fields[14])


def exercise(proc):
    count = 0

    def request(method, params, notify=False):
        nonlocal count
        msg = {'jsonrpc': '2.0', 'method': method, 'params': params}
        if not notify:
            count += 1
            msg['id'] = count
        proc.stdin.write(json.dumps(msg) + '\n')
        proc.stdin.flush()
        if notify:
            return None
        signal.alarm(25)
        try:
            reply = json.loads(proc.stdout.readline(16384))
        finally:
            signal.alarm(0)
        assert reply['id'] == count and reply['jsonrpc'] == '2.0'
        return reply

    def call(name):
        result = request('tools/call', {'name': name, 'arguments': {}})['result']
        data = result['structuredContent']
        assert not result['isError'] and json.loads(result['content'][0]['text']) == data
        return data

    assert request('tools/list', {})['error']['code'] == -32002
    init = request('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {},
                                  'clientInfo': {'name': 'lab', 'version': '1'}})['result']
    assert init['protocolVersion'] == '2025-11-25'
    request('notifications/initialized', {}, notify=True)
    assert {t['name'] for t in request('tools/list', {})['result']['tools']} == {HEALTH, RAM}
    for params in ({'name': 'restart'}, {'name': HEALTH, 'arguments': {'path': 'sample'}}):
        assert request('tools/call', params)['error']['code'] == -32602
    assert request('resources/read', {})['error']['code'] == -32601
    print('PROTOCOL_OK')
    capacity = call(RAM)
    assert 0 < capacity['available_ram_bytes'] <= capacity['total_ram_bytes'] <= 512 * 2**20
    assert capacity['system_free_bytes'] > 0
    state = call(HEALTH)
    assert state['backup_verification'] == 'not_checked'
    assert set(state) == {'wifi', 'connectivity', 'usb_readonly', 'website', 'guardian',
                          'filen', 'usb_monitor', 'tailscale', 'backup_verification', 'age_seconds'}
    print('HEALTH_OK', state)
    print('RAM_GUEST_KIB', capacity['total_ram_bytes'] // 1024)
    start, before = time.monotonic(), ticks(proc.pid)
    time.sleep(12)
    cpu = 100 * (ticks(proc.pid) - before) / os.sysconf('SC_CLK_TCK') / (time.monotonic() - start)
    print('IDLE_KIB', memory(proc.pid), 'IDLE_PERCENT', round(cpu, 3))
    assert call(RAM)['age_seconds'] < 2
    with tempfile.TemporaryDirectory(dir='/dev/shm') as folder:
        src, dst = (Path(folder) / name for name in ('sample', 'copy'))
        src.write_bytes(bytes(range(256)) * 32768)
        expected = hashlib.sha256(src.read_bytes()).digest()
        for busy in (False, True, False, True):
            start = time.monotonic()
            with src.open('rb') as stream, dst.open('wb') as output:
                while chunk := stream.read(512 * 1024):
                    output.write(chunk)
                    if busy:
                        call(HEALTH)
                        call(RAM)
                output.flush()
                os.fsync(output.fileno())
            assert hashlib.sha256(dst.read_bytes()).digest() == expected
            print('COPY_OK', 'with_calls' if busy else 'idle_server', round(time.monotonic() - start, 3))
    print('PEAK_KIB', memory(proc.pid, 'VmHWM'), 'REQUESTS', count)


def deadline(*_):
    raise TimeoutError('Guest MCP response deadline exceeded')


def main():
    signal.signal(signal.SIGALRM, deadline)
    assert os.geteuid() != 0
    with subprocess.Popen([COMMAND], text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        samples = []
        stop = threading.Event()
        watcher = threading.Thread(target=monitor, args=(proc.pid, stop, samples))
        watcher.start()
        try:
            exercise(proc)
        finally:
            stop.set()
            watcher.join(timeout=2)
            proc.stdin.close()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
                raise
        assert proc.returncode == 0
        assert not proc.stdout.read()
        print('TREE_SAMPLED_KIB', max(samples), 'EOF_OK')


if __name__ == '__main__':
    main()

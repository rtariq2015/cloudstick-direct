"""Make local test templates. Never change an admitted installer, unit or release."""
import hashlib
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GUARDIAN = ROOT / 'installer/guardian-r3/payload/opt/cloudstick-guardian/guardian.py'
WEB_PIN = 'd0946589b4daca3ad2e7ec820bbab3773e356a06b2979ec11eec183c1636bec5'
GUARDIAN_PIN = '0028e487c4f10a6f25f1415ca99188b715d1ebfbe8f130beb6f29d683ccc727a'


def guardian():
    if hashlib.sha256(GUARDIAN.read_bytes()).hexdigest() != GUARDIAN_PIN:
        raise ValueError('Check the base Guardian version')
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp) / 'guardian.py'
        subprocess.run(['/usr/bin/patch', '--silent', '--batch', '--forward', '--fuzz=0',
                        '--output', out, GUARDIAN], check=True, timeout=10, cwd=temp,
                       input=(HERE / 'guardian.patch').read_bytes())
        source = out.read_text()
    compile(source, 'guardian.py', 'exec')
    return source


def website():
    source = runpy.run_path(str(ROOT / 'device/website/build.py'))['build']()
    if hashlib.sha256(source.encode()).hexdigest() != WEB_PIN:
        raise ValueError('Check the base website version')
    # The installed site is a single file. Include the same reader used on
    # the desktop without creating an import from another writable directory.
    reader = (HERE.parent / 'readings.py').read_text()
    shared = reader[reader.index('GUARDIAN = '):reader.index('def for_link(')]
    marker = 'class DeadlineExpired('
    source = source.replace(marker, shared + marker, 1)
    source = source.replace("'Guardian':['Guardian timer','Automatic recovery']",
                            "'Guardian':['Guardian timer','Guardian result','Automatic recovery']", 1)
    first = source.index('                    units = {', source.index('action == "diagnostics"'))
    end = source.index('                    code, output = run(', first)
    source = source[:first] + '''                    units = {
                        "USB gadget": "cloudstick-gadget.service",
                        "Website": "cloudstick-direct-ui.service",
                        "USB refresh timer": "cloudstick-direct-refresh.timer",
                        "Tailscale agent": "tailscaled.service",
                        "Wi-Fi manager": "NetworkManager.service",
                        "SSH": "ssh.service",
                        "Guardian timer": "cloudstick-guardian.timer",
                        "Clock timer": "cloudstick-clock.timer",
                    }
                    fields = unit_fields((*units.values(), *RUNS),
                                         lambda args: self._command(args, 3, 32768))
                    for name, unit in units.items():
                        status = unit_state(fields.get(unit, {}))
                        results.append({"name": name, "status": status, "ok": status == "active"})

                    verdict = guardian_result(fields)
                    self._check()
                    results.append({"name": "Guardian result", "status": verdict,
                                    "ok": verdict == "Passed"})

''' + source[end:]
    first = source.index('                    code, status = run(', source.index('# Tailscale Funnel diagnostics'))
    end = source.index('                    rc, config = run(', first)
    source = source[:first] + source[end:]
    first = source.index('                    for label, unit in (', source.index('# CLOUDSTICK_V50_DIAGNOSTICS'))
    end = source.index('                    rc, value = run(', source.index('check(label, value', first))
    source = source[:first] + source[end:]
    compile(source, 'server.py', 'exec')
    return source


if __name__ == '__main__':
    dest = Path(sys.argv[1])
    templates = {'guardian.py': guardian(), 'server.py': website()}
    dest.mkdir(mode=0o700)
    for name, data in templates.items():
        with (dest / name).open('x') as out:
            out.write(data)

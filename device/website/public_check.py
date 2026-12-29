"""Apply after the Preview 41.5 website and Guardian builds, before origin substitution."""
import hashlib
import textwrap
from pathlib import Path

PINS = {
    'opt/cloudstick-guardian/guardian.py': 'c4e8aea1feb3748a8153825b857234f91293385b10d36eb3d963df2009488e4f',
    'home/pi/cloudstick-direct-v2/server.py': '56b92937771fe187f7e781ffb1f5a7b518a41b2af0193c2b4b3ade887204f5ac',
}


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError("Unexpected diagnostic source")
    return s.replace(old, new)


def guardian(s):
    # The installer replaces every occurrence of the complete placeholder URL.
    start = s.index('    started = time.monotonic()', s.index('def publish_public_probe'))
    end = s.index('        "checked_monotonic":', start)
    s = s[:start] + '''    skipped = PUBLIC == ("https://" + "cloudstick.invalid")
    code = elapsed = None
    ok = False
    if not skipped:
        started = time.monotonic()
        rc, code = run(
            "curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
            "--max-time", "5", PUBLIC + "/", timeout=7
        )
        elapsed = round((time.monotonic() - started) * 1000)
        ok = rc == 0 and code == "401"
    result = {
        "skipped": skipped,
        "http_code": code,
        "ok": ok,
        "response_ms": elapsed,
''' + s[end:]
    return once(s, '    report("Public probe: " + json.dumps(result))',
                '''    if skipped:
        report("Public check skipped: no public address set")
    else:
        report("Public probe: " + json.dumps(result))''')


def website(s):
    start = s.index('                    configured = (', s.index('# Tailscale Funnel diagnostics'))
    end = s.index('                    # CLOUDSTICK_V50_DIAGNOSTICS', start)
    s = s[:start] + '''                    address = "https://cloudstick.invalid"
                    private_mode = address == ("https://" + "cloudstick.invalid")
                    configured = not private_mode and rc == 0 and address in config and "Funnel on" in config
                    sharing_off = private_mode and rc == 0 and config.strip() in ("", "No serve config")
                    results.append({
                        "name": "Funnel endpoint",
                        "status": ("Public sharing is off" if sharing_off else
                                   "Configured" if configured else
                                   "Check public sharing settings"),
                        "ok": None if sharing_off else configured,
                        "skipped": sharing_off
                    })

''' + s[end:]
    start = s.index('                    try:', s.index('# CLOUDSTICK_PUBLIC_PROBE_V2'))
    end = s.index('                    data = json.dumps(results)', start)
    s = s[:start] + '''                    if private_mode:
                        results.append({"name": "Public website", "ok": None, "skipped": True,
                                        "status": "No public address set"})
                    else:
''' + textwrap.indent(s[start:end], '    ') + s[end:]
    s = once(s, "item.ok?'✓ ':'⚠ '", "item.skipped?'— ':item.ok?'✓ ':'⚠ '")
    s = once(s, "item.ok?'cs-good':'cs-warn'", "item.skipped?'cs-help':item.ok?'cs-good':'cs-warn'")
    return once(s, "subset.length+' checks passed'",
                "subset.filter(x=>!x.skipped).length+' checks passed'+"
                "(subset.some(x=>x.skipped)?' · '+subset.filter(x=>x.skipped).length+' skipped':'')")


def render(payload):
    outputs = {}
    for name, pin in PINS.items():
        raw = (Path(payload) / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("Unexpected input " + name)
        transform = guardian if name.endswith('/guardian.py') else website
        code = transform(raw.decode())
        compile(code, name, 'exec')
        outputs[name] = code.encode()
    return outputs

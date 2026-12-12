"""Pinned-SSH, explicitly approved website restart only.

The website is a separate unprivileged service. All storage, backup,
network, SSH and maintenance units are monitor-only. No sudo or attempt
to defeat the host's existing systemd authorization. A lost connection
after dispatch is ambiguous and is never automatically retried.
"""
import shlex
import subprocess
from device_integration import identity_context
from device_registry import fingerprint
from ssh_connection import ssh_arguments, ConnectionBlocked, classify_error

WEBSITE = "cloudstick-direct-ui.service"
ACTIONS = {"restart"}
REMOTE = r'''
import json
import subprocess
import sys
import urllib.request
import urllib.error
import time

def command(*args):
    return subprocess.run(
        ["/usr/bin/systemctl", *args], stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=20, check=False,
    )

unit = "cloudstick-direct-ui.service"
load = command("show", "--property=LoadState", "--value", unit)
if load.returncode or load.stdout.strip() != "loaded":
    print(json.dumps({"status":"WEBSITE_NOT_AVAILABLE","restart_requested":False}))
    sys.exit(0)
before = command("is-active", unit)
if before.returncode or before.stdout.strip() != "active":
    print(json.dumps({"status":"WEBSITE_REVIEW_REQUIRED","restart_requested":False}))
    sys.exit(0)
# Never invoke sudo or an interactive policy agent.
try:
    result = command("--no-ask-password", "restart", unit)
except (OSError, subprocess.TimeoutExpired):
    print(json.dumps({"status":"RESTART_OUTCOME_UNKNOWN","restart_requested":True}))
    sys.exit(0)
if result.returncode:
    print(json.dumps({"status":"RESTART_NOT_CONFIRMED","restart_requested":True}))
    sys.exit(0)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), NoRedirect()
)
healthy = False
for _ in range(6):
    try:
        active = command("is-active", unit)
        if active.returncode == 0 and active.stdout.strip() == "active":
            try:
                with opener.open("http://127.0.0.1:8091/", timeout=3) as response:
                    pass
            except urllib.error.HTTPError as exc:
                with exc:
                    healthy = exc.code == 401
            except OSError:
                pass
        if healthy:
            break
    except (OSError, subprocess.TimeoutExpired):
        break
    time.sleep(1)
print(json.dumps({
    "status":"WEBSITE_RESTART_VERIFIED" if healthy else "RESTART_OUTCOME_UNKNOWN",
    "restart_requested":True,
}))
'''


def validate_action(unit, action):
    if unit != WEBSITE or action not in ACTIONS:
        raise ConnectionBlocked("Service is monitor-only or action unsupported")


def restart_website(routes, name, *, mode, approved, context=None, agent=None):
    if approved is not True:
        raise ConnectionBlocked("Explicit website interruption approval required")
    if mode not in ("local", "tailscale"):
        raise ConnectionBlocked("Explicit connection route required")
    if context is not None and identity_context(routes.registry, routes, name, mode) != context:
        raise ConnectionBlocked("Website restart target changed")
    if context is not None and (agent is None or not agent.startswith("/")
                                or any(ord(char) < 32 for char in agent)):
        raise ConnectionBlocked("Existing SSH agent required")
    candidates = routes.candidates(name, mode)
    if len(candidates) != 1 or candidates[0][0] != mode:
        raise ConnectionBlocked("Ambiguous service route")

    def connect(device, known_hosts):
        import json
        if known_hosts is None:
            raise ConnectionBlocked("Enrolled host identity required")
        args = ssh_arguments(device, known_hosts=known_hosts)
        if context is not None:
            line = known_hosts.read_text(encoding="ascii").strip()
            prefix = "cloudstick-enrolled "
            route = routes.candidates(name, mode)
            if (not line.startswith(prefix) or fingerprint(line.removeprefix(prefix)) != context[2]
                    or len(route) != 1 or route[0] != (mode, device)
                    or identity_context(routes.registry, routes, name, mode) != context):
                raise ConnectionBlocked("Website restart target changed")
            index = args.index("--")
            args[index:index] = ["-o", "IdentityFile=none", "-o", "IdentityAgent=" + agent,
                                 "-o", "PubkeyAuthentication=yes", "-o", "PreferredAuthentications=publickey"]
        command = "/usr/bin/python3 -I -B -c " + shlex.quote(REMOTE)
        try:
            result = subprocess.run(
                args + [command], stdin=subprocess.DEVNULL,
                capture_output=True, text=True, timeout=210,
                shell=False, check=False,
            )
            if result.returncode != 0:
                return {"status":"RESTART_OUTCOME_UNKNOWN",
                        "transport_status":classify_error(result.stderr)}
            if len(result.stdout) > 2048:
                raise ValueError()
            data = json.loads(result.stdout)
            expected = {
                "WEBSITE_NOT_AVAILABLE": False,
                "WEBSITE_REVIEW_REQUIRED": False,
                "RESTART_NOT_CONFIRMED": True,
                "RESTART_OUTCOME_UNKNOWN": True,
                "WEBSITE_RESTART_VERIFIED": True,
            }
            if (not isinstance(data, dict)
                    or set(data) != {"status","restart_requested"}
                    or data["status"] not in expected
                    or data["restart_requested"] is not expected[data["status"]]):
                raise ValueError()
            return data
        except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
            return {"status":"RESTART_OUTCOME_UNKNOWN"}

    return routes.registry.inspect_with_endpoint(
        name, connect, endpoint=candidates[0][1],
    )

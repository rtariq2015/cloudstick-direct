"""Pi desktop setup rendered locally in NetSurf. No JavaScript or account secrets."""
import contextlib
import fcntl
import html
import os
import secrets
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desktop_wifi
import wizard


def package_probe():
    from sd_network import online
    return online()


STYLE = """
body{margin:0;background:#edf5f4;color:#103441;font:16px sans-serif}
.top{padding:14px 6%;color:white;background:#103441;font-size:18px}
.card{margin:14px auto;background:white;padding:16px 5%;max-width:545px;border:1px solid #c9dfdb}
small{color:#0a6c66;font-weight:bold}h1{font-size:26px;margin:12px 0}
p{line-height:1.4;margin:10px 0}form{margin:7px 0}.track{height:6px;background:#daeeeb;margin:8px 0 12px}.track div{background:#087b70;height:6px}
input,select{font:16px sans-serif;padding:8px;max-width:95%}
.go{background:#087b70;color:white;border:0;width:240px;height:43px}
.alt{background:#d9eceb;color:#103441;border:0;height:36px}
.warn{color:#9c3a11;font-weight:bold}
"""
NETWORK = {"studio":"Studio Wi-Fi (sample)", "guest":"GuestNet (sample)",
           "offline":"Offline", "desktop":"Desktop Wi-Fi"}
PLANS = {"both":"Filen and Tailscale", "backup":"Filen only",
         "private":"Tailscale only", "later":"Neither for now"}


def needs_card_setup():
    return (Path(__file__).with_name("image-edition").is_file()
            and not Path("/etc/systemd/system/cloudstick-sd-finalize.service").exists()
            and not Path("/var/lib/cloudstick-public-status/installation.json").exists())


def render(state, route, lab, warning=""):
    unprepared = not lab and needs_card_setup()
    local = not lab and Path("/usr/share/cloudstick-card/panel.py").is_file()
    step = state["step"]
    index = ("welcome", "name", "wifi", "services", "review", "ready").index(
        "wifi" if step == "portal" else step)
    fields = ""
    more = ""

    def form(action, caption, body="", kind="go"):
        return (f'<form method="post" action="{route}">'
                f'<input type="hidden" name="revision" value="{state["revision"]}">'
                f'<input type="hidden" name="action" value="{action}">{body}'
                f'<input type="submit" class="{kind}" value="{caption}"></form>')

    if step == "welcome":
        title, copy = "Welcome to CloudStick", "Name your Pi, choose Wi-Fi and plan your backup."
        if local:
            copy = "Choose Wi-Fi and services here. Next, set up storage on this Pi. Keep USB data unplugged."
        elif unprepared:
            copy = "Save your preferences here. You will need CloudStick Manager on your laptop to prepare this card for USB storage and backups."
        fields = form("begin", "Get started")
    elif step == "name":
        title, copy = "Name your Pi", "Use up to 30 letters, numbers, spaces, hyphens or underscores."
        fields = form("name", "Continue", '<p><label>Device name<br>'
                      f'<input name="value" maxlength="30" value="{html.escape(state["name"])}"></label></p>')
    elif step == "wifi":
        title = "Choose Wi-Fi"
        if lab:
            copy = "These are sample networks. No real Wi-Fi settings will change."
            fields = form("network", "Continue", '<p><label>Network<br><select name="value">'
                          '<option value="guest">GuestNet - sign in</option>'
                          '<option value="studio">Studio Wi-Fi - saved</option>'
                          '<option value="offline">Set up offline</option></select></label></p>')
        else:
            copy = "Choose Wi-Fi in the desktop menu. Sign in below if needed. Installation starts automatically when online. If still offline after 30 minutes, connect and restart the Pi."
            if local:
                copy = "Select Wi-Fi at the top right. For guest networks, open sign-in, accept the terms and check again."
            elif unprepared:
                copy = "Choose Wi-Fi from the desktop menu. Check your connection or continue offline. Card preparation comes next on the laptop."
            fields = form("check", "Check connection")
            more = form("open", "Open sign-in in NetSurf", kind="alt") + form("offline", "Set up offline", kind="alt")
    elif step == "portal":
        title, copy = "GuestNet sign-in", "Sample agreement only. Click Agree to try the next step."
        fields = form("accept", "Agree")
    elif step == "services":
        title = "Online services"
        if state["network"] == "offline":
            copy = "You can set up Filen and Tailscale later in Manager."
            fields = form("defer", "Continue offline")
        else:
            copy = "Filen backs up USB files. Tailscale gives private access. Sign in later in Manager."
            options = "".join(f'<option value="{k}"{" selected" if k == state["plan"] else ""}>{v}</option>'
                              for k, v in PLANS.items())
            fields = form("plan", "Review choices", f'<p><label>My services<br><select name="value">{options}</select></label></p>')
    else:
        ready = step == "ready"
        title = "Setup saved" if ready else "Review your setup"
        copy = (f'<b>{html.escape(state["name"])}</b> &middot; {NETWORK[state["network"]]}<br>'
                f'Services: {PLANS[state["plan"]]}<br>Backup has not been verified.')
        if ready:
            if local:
                copy += " Keep the card in the Pi. Next, choose storage and create two passwords."
            elif unprepared:
                copy += " Shut down the Pi safely. Insert this card in your laptop and use CloudStick Manager to prepare it with the fresh setup kit."
            else:
                copy += " Open Account setup in CloudStick Manager on your laptop to connect services."
            fields = form("close", "Continue to storage" if local and unprepared else "Close setup")
        else:
            fields = form("finish", "Save choices" if local else "Finish setup")
    if local and step == "services":
        copy = "Filen backs up USB files. Tailscale gives private access. Sign in after installation."
    if step not in ("welcome", "ready"):
        more += form("back", "Back", kind="alt")
    if local and step in ("review", "ready"):
        title = "Choices saved" if step == "ready" else "Review your choices"
    label = "VIRTUAL PI &middot; DEMO" if lab else "SETUP  /  PREFERENCES"
    return (f'<!doctype html><html><head><title>{title} - CloudStick</title>'
            f'<style>{STYLE}</style></head><body><div class="top">CloudStick OS</div>'
            f'<div class="card"><small>{label} &nbsp; {index + 1} / 6</small>'
            f'<div class="track"><div style="width:{(index+1)*100//6}%"></div></div><h1>{title}</h1>'
            f'<p>{copy}</p><div class="warn">{html.escape(warning)}</div>{fields}{more}</div></body></html>')


def transition(data, lab, path, launch):
    state = wizard.read(path)
    action = data["action"]
    if data["revision"] != state["revision"]:
        raise ValueError
    if action == "close" and state["finished"]:
        return "close"
    if state["step"] == "wifi" and not lab:
        if action == "open":
            launch()
            return "Return here after sign-in and check the connection."
        if action == "check":
            status = desktop_wifi.connectivity(probe=package_probe)
            if status == "portal":
                launch()
                return "Review the network terms in NetSurf, then check again."
            if status != "full":
                return "Internet access is unconfirmed. Check Wi-Fi or open the sign-in page."
            data = dict(data, action="network", value="desktop")
        elif action == "offline":
            data = dict(data, action="network", value="offline")
        elif action != "back":
            raise ValueError
    elif action == "network" and data["value"] not in ("guest", "studio", "offline"):
        raise ValueError
    if action == "accept":
        if not lab:
            raise ValueError
        data = dict(data, value="demo-terms")
    wizard.change(data, path)
    return ""


class Session(HTTPServer):
    def __init__(self, lab, path):
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.route = "/" + secrets.token_urlsafe(24)
        self.lab, self.path = lab, path
        self.done = False
        self.portal = None
        self.timeout = 0.4

    def launch(self):
        if self.lab:
            raise ValueError
        if self.portal is None or self.portal.poll() is not None:
            self.portal = desktop_wifi.browser()

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(4)
        return sock, address


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def allowed(self):
        return self.path == self.server.route and self.headers.get("Host") == self.server.host

    def page(self, warning=""):
        body = render(wizard.read(self.server.path), self.server.route,
                      self.server.lab, warning).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(404)
        self.page()

    def do_POST(self):
        if not self.allowed():
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 384 or self.headers.get_content_type() != "application/x-www-form-urlencoded":
                raise ValueError
            fields = parse_qs(self.rfile.read(length).decode(), strict_parsing=True, max_num_fields=3)
            if set(fields) not in ({"action", "revision"}, {"action", "revision", "value"}) or any(
                    len(items) != 1 for items in fields.values()):
                raise ValueError
            data = {"action": fields["action"][0], "revision": int(fields["revision"][0]),
                    "value": fields.get("value", [""])[0]}
            result = transition(data, self.server.lab, self.server.path, self.server.launch)
        except ValueError:
            return self.page("Check your choice or device name and try again.")
        except OSError:
            return self.page("Could not save or open sign-in. Please try again.")
        if result == "close":
            self.server.done = True
            return self.page()
        self.page(result)


def main():
    if os.geteuid() == 0 or not os.environ.get("DISPLAY"):
        raise SystemExit("Open setup from a regular graphical session.")
    lab = sys.argv[1:] == ["--lab"]
    if sys.argv[1:] and not lab:
        raise SystemExit("Unknown option")
    os.umask(0o077)
    path = wizard.CONFIG.with_name(".cloudstick-graphical-lab.json") if lab else wizard.CONFIG
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = wizard.read(path)
        if state["finished"]:
            print("Setup already completed", flush=True)
            return
        with contextlib.ExitStack() as stack:
            env = os.environ.copy()
            if lab:
                profile = stack.enter_context(tempfile.TemporaryDirectory())
                env.update(HOME=profile, XDG_CONFIG_HOME=profile, XDG_CACHE_HOME=profile)
            server = stack.enter_context(Session(lab, path))
            url = "http://" + server.host + server.route
            print("Opening setup", state["step"], flush=True)
            browser = subprocess.Popen([desktop_wifi.BROWSER, url], env=env)
            try:
                while not server.done and browser.poll() is None:
                    server.handle_request()
                if browser.poll() not in (None, 0):
                    raise RuntimeError("NetSurf exited unexpectedly")
            finally:
                if browser.poll() is None:
                    browser.terminate()
                    browser.wait(timeout=10)


if __name__ == "__main__":
    main()

"""Build a self-contained website candidate without modifying the admitted installer."""
import argparse
import ast
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
INSTALLER = HERE.parents[1] / "installer"
BASE = INSTALLER / "payload/home/pi/cloudstick-direct-v2/server.py"
PIN = "3f019348f60be3c313a4322866dba88c1cdca3d9b0603ccede7e43958dd2a823"


def between(value, start, end, replacement):
    begin = value.index(start)
    return value[:begin] + replacement + "\n" + value[value.index(end, begin):]


# The packaged installer also carries the later, already styled server.
# Only change the listing on that known input. Never replay the older
# server conversion or re-admit a modified payload.
STYLED = "e7090a052a834f24603ac84c81cd11d03ff419dc5760d321776e145504de179b"


def updated_listing(source):
    script, = [n.value for n in ast.parse(source).body if isinstance(n, ast.Assign)
               and getattr(n.targets[0], 'id', None) == 'SCRIPT']
    js = ast.literal_eval(script)
    start, end = "const empty = el('div', null, 'cs-empty');", "$('bulk-all').onchange"
    if js.count(start) != 1 or js.count(end) != 1:
        raise ValueError("Check listing integration")
    listing = between(js, start, end, (HERE / "files.js").read_text())
    updated = source.replace(ast.get_source_segment(source, script), repr(listing), 1)
    compile(updated, "server.py", "exec")
    return updated


def build():
    raw = BASE.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    if checksum == STYLED:
        return updated_listing(raw.decode())
    if checksum != PIN:
        raise ValueError("Review the new base website before building")
    sys.path.insert(0, str(INSTALLER / "setup"))
    try:
        from website_origin import website_labels
        source = website_labels(raw).decode()
    finally:
        sys.path.pop(0)
    assets = {n.targets[0].id: n.value for n in ast.parse(source).body
              if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
              and n.targets[0].id in ("SCRIPT", "STYLE")}
    js = ast.literal_eval(assets["SCRIPT"])
    js = between(js, "function render()", "$('bulk-all').onchange", (HERE / "files.js").read_text())
    js = between(js, "async function refreshFiles()", "$('refresh').onclick", (HERE / "refresh.js").read_text())
    js = between(js, "async function loadHealth()", "button(healthBar,", (HERE / "overview.js").read_text())
    js = js.replace("if(name==='Overview')loadHealth();", """if(name==='Overview')loadHealth();
        if(name==='USB & Storage')loadStorageManager();""").replace(
        "lastRefresh&&Date.now()-lastRefresh>120000", "lastRefresh!==null&&Date.now()-lastRefresh>120000")
    js = js.replace("async function loadStorageManager()", "async function readStorage()")
    js = js.replace("storageBusy = true;", """storageBusy = true;
        storageOptions.replaceChildren();
        copyState.textContent = 'Checking…';""").replace(
        "const b = d.backup_status;", "const b = d.backup_status; copyState.textContent = inventoryLabel(b);").replace(
        "storageMetrics.textContent =\n", "copyState.textContent = 'Inventory unavailable'; storageOptions.replaceChildren(); storageMetrics.textContent =\n")
    expected = ("async function readStorage()", "function inventoryLabel(b)", "if(name==='USB & Storage')loadStorageManager();",
                "copyState.textContent = 'Inventory unavailable'", "copyState.textContent = inventoryLabel(b)")
    if any(js.count(marker) != 1 for marker in expected):
        raise ValueError("Check overview and storage refresh integration")
    js = js.replace("navigate('Files');\n})();", (HERE / "navigation.js").read_text() + "\nnavigate('Files');\n})();")
    js = js.replace("CloudStick 8.2 · Read-only USB", "Read-only USB access").replace(
        "DEVICE MANAGER · 8.2", "DIRECT").replace("Search across all folders / Recent files", "Search all folders and recent files")
    css = ast.literal_eval(assets["STYLE"]) + "\n" + (HERE / "theme.css").read_text()
    for key, text in (("SCRIPT", js), ("STYLE", css)):
        source = source.replace(ast.get_source_segment(source, assets[key]), repr(text), 1)
    page = (HERE / "unavailable.html").read_bytes()
    source = source.replace("class Handler(BaseHTTPRequestHandler):",
                            f"USB_UNAVAILABLE = {page!r}\n\nclass Handler(BaseHTTPRequestHandler):")
    source = source.replace('                if root is None:\n                    self.send_error(',
                            '''                if root is None:
                    if not action and "download" not in query:
                        self._check()
                        self.send_response(503)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.send_header("Content-Length", str(len(USB_UNAVAILABLE)))
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.end_headers()
                        self.wfile.write(USB_UNAVAILABLE)
                        return
                    self.send_error(''')
    source = source.replace('<html><head>', '<html lang=en><head>').replace(
        'CloudStick V8.2 · Read-only USB access', 'CloudStick Direct · Read-only USB access')
    if source.count('self.wfile.write(USB_UNAVAILABLE)') != 1 or 'function syncMenu()' not in source:
        raise ValueError("Website integration failed")
    compile(source, "server.py", "exec")
    return source


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    candidate = build()
    with args.output.open("x", encoding="utf-8") as output:
        output.write(candidate)

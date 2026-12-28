"""Generate the Preview 30 website from the pinned Preview 29 server."""
import ast
import hashlib
import sys
from pathlib import Path

SOURCE = '4982874d8e4e829267f2f3f00e2917e81a44304de535ababc3853b8f8fde076f'
CSS = """
:root{--blue:#086c66;--bg:#edf5f3;--line:#d8e6e4;--muted:#48646d;--text:#103441}
html[data-theme=dark]{--blue:#65d9c5;--bg:#0b2129;--text:#e9f8f7;--line:#33505a;--muted:#b2cccc}
.cs-sidebar details summary{padding:1rem;cursor:pointer;font-weight:600}
.cs-sidebar details[open] summary{border-bottom:1px solid var(--line);margin-bottom:.45rem}
.cs-summary>div:first-child{background:linear-gradient(115deg,#103441,#126761);color:white;border:0}
.cs-summary>div:first-child :is(.cs-help,small){color:#c3efe6}
.cs-summary>div:first-child strong{font-size:1.3rem}
.cs-summary>div:first-child button{background:#a7f1dc;color:#103441}
.cs-card{border-radius:16px}
.cs-summary>div{min-width:0}
.cs-card details summary{cursor:pointer}
.cs-card button,.cs-sidebar button{min-height:42px}
"""
NAV = """
const tools = el('details');
tools.append(el('summary','More tools'));
const primary = ['Files','Overview','USB & Storage','Settings'];
sidebar.append(el('div','CLOUDSTICK','cs-nav-label'));
for (const name of [...primary, ...Object.keys(descriptions).filter(n => !primary.includes(n))]) {
    const parent = primary.includes(name) ? sidebar : tools;
    const b = button(parent,name,()=>navigate(name));
    b.replaceChildren(svg(name),el('span',name,'cs-nav-text'));
    b.setAttribute('aria-label',name);
    b.title=name;
    nav[name]=b;
    const page=el('section',null,'cs-page');
    page.hidden=true;
    page.append(el('h2',name),el('p',descriptions[name],'cs-description'));
    pages[name]=page;
    content.append(page);
}
sidebar.append(tools);
"""
SPACE = """
        driveState.textContent = 'Available · read-only';
        if (Number.isSafeInteger(d.usb_free) && Number.isSafeInteger(d.usb_total) &&
                d.usb_free >= 0 && d.usb_total > 0 && d.usb_free <= d.usb_total) {
            const gib = n => (n / 1073741824).toFixed(1);
            driveState.textContent = gib(d.usb_free)+' GiB free of '+gib(d.usb_total)+' GiB';
        }
"""


def generate(source):
    if hashlib.sha256(source).hexdigest() != SOURCE:
        raise ValueError('Unexpected website source')
    text = source.decode()
    nodes = {node.targets[0].id: node.value for node in ast.parse(text).body
             if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    js = ast.literal_eval(nodes['SCRIPT'])
    js = js[:js.index('for(const name of Object.keys(descriptions))')]+NAV+js[js.index("sidebar.append(el('div','Read-only USB access'"):]
    js = js.replace("active=name;for(const k", "active=name;tools.open=!primary.includes(name);for(const k")
    js = js.replace("driveState.textContent = 'Available · read-only';", SPACE)
    js = js.replace('Device health and resource usage at a glance.', 'Check drive space and see which backups still need verification.')
    js = js.replace('Open Backup in Manager to compare a saved file with Filen.', 'Use Manager to compare a saved file. A running service cannot confirm delivery.')
    js = js.replace("copyState.textContent = 'Inspect storage to check';", "copyState.textContent = 'Not checked';")
    js = js[:js.index('        for(const option of d.capacity_options)')]+js[js.index('    }catch', js.index('        for(const option of d.capacity_options)')):]
    js = js[:js.index('const resizeButton')]+"""storageManager.append(el('p',
    'USB size is chosen during setup. This page cannot resize or erase a drive.', 'cs-help'));

"""+js[js.index('// Default to Files.'):]
    lines = text.splitlines(keepends=True)
    for key, value in [('STYLE', ast.literal_eval(nodes['STYLE']) + CSS), ('SCRIPT', js)]:
        lines[nodes[key].lineno-1] = key + ' = ' + repr(value) + '\n'
    text = ''.join(lines).replace('                        result = {\n                            "ram":',
                                 '''                        fs = os.fstatvfs(fd)
                        result = {
                            "usb_free": fs.f_bavail * fs.f_frsize,
                            "usb_total": fs.f_blocks * fs.f_frsize,
                            "ram":''')
    compile(text, 'server.py', 'exec')
    return text


if __name__ == '__main__':
    Path(sys.argv[2]).write_text(generate(Path(sys.argv[1]).read_bytes()))

"""Build the guarded storage overlay without altering the pinned installer inputs."""

import hashlib
from pathlib import Path

PAYLOAD = Path(__file__).resolve().parents[3] / "installer/payload"
STORE = "opt/cloudstick-storage/"
REFRESH = "usr/local/sbin/cloudstick-direct-refresh"
SOURCES = {
    STORE
    + "CloudStick_Storage_Stage04.py": "7a6e5a10c29565a622049e9837e2bc4db730c0606cc34d08cb887ed0d7790294",
    STORE
    + "CloudStick_Storage_Stage07.py": "554dcc174bb8cce4942fe2da6c02573058b2f94c030b2edc6de009c2868c1840",
    STORE
    + "CloudStick_Storage_Stage09.py": "2d68a772ab34b2c8349b9e03b12b6d2f5274dfbb543078262d821f600da13b84",
    STORE
    + "coordinator.py": "981e1e5e5d89fd6c8bea725c7bd0c61fb0f37993ba0187802179272774401321",
    STORE
    + "backup-release-v1/backup_executor_pins.json": "375377b9560c2de06fd50fbe49850237d0b907ef53dbd6502afe1af60e9a92ad",
    STORE
    + "restore-release-v1/pins.json": "3723c281a8abf2ab6f224357bcb5abf18b87a836fb56d98e46fbf7f6a3793806",
    REFRESH: "5ce666def317fca2ef4dd0cef15b57414c6366262485cfbbff971afab7f70983",
}
CHECK = """        # Check under the operation lock, including after Guardian exits.
        try:
            os.lstat('/run/cloudstick-radio-shutdown')
        except FileNotFoundError:
            pass
        else:
            raise RuntimeError('Storage unavailable during shutdown')
"""
ANCHORS = {
    STORE + "coordinator.py": "        yield\n\n    finally:\n        os.close(fd)",
    STORE
    + "CloudStick_Storage_Stage04.py": "        yield lambda: [check_lock(fd,p) for fd,p in pairs]",
}


def guarded_storage():
    # Regenerate the dependent pins in topological order, with fixed inputs.
    replacements = {}
    result = {}
    for path, expected in SOURCES.items():
        raw = (PAYLOAD / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Unexpected storage input: " + path)
        text = raw.decode()
        for old, new in replacements.items():
            text = text.replace(old, new)
        if path in ANCHORS:
            anchor = ANCHORS[path]
            if text.count(anchor) != 1:
                raise ValueError("Storage admission changed")
            text = text.replace(anchor, CHECK + anchor)
        if path == REFRESH:
            anchor = "flock -n 9 || exit 0\n"
            if text.count(anchor) != 1:
                raise ValueError("Refresh lock changed")
            text = text.replace(
                anchor,
                anchor
                + "[[ ! -e /run/cloudstick-radio-shutdown && ! -L /run/cloudstick-radio-shutdown ]] || exit 0\n",
            )
        if path.endswith(".py"):
            compile(text, path, "exec")
        result[path] = text.encode()
        replacements[expected] = hashlib.sha256(result[path]).hexdigest()
    return result


def emit_storage(target, pins):
    for name, data in guarded_storage().items():
        if pins["/" + name] != hashlib.sha256(data).hexdigest():
            raise ValueError("Unexpected output for " + name)
        out = target / "overlay" / name
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as stream:
            stream.write(data)
        out.chmod(0o755 if name == REFRESH else 0o644)

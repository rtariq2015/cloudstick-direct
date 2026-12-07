"""Actual maintenance helpers/request; owned files and synthetic auth, no startup."""
import ast
import hashlib
import io
import json
import os
import stat
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[1]
MAINTENANCE = ROOT / "installer/payload/opt/cloudstick-maintenance/server.py"
WEBSITE = ROOT / "installer/payload/home/pi/cloudstick-direct-v2/server.py"
TOKEN = "a" * 64
PREFERENCES = {"destination_alias": "reports", "destination_folder": "Reports/Archive",
               "timezone": "America/New_York", "daily_time": "21:35", "schedule_requested": False}


@pytest.fixture
def server(tmp_path, monkeypatch):
    tree = ast.parse(MAINTENANCE.read_text())
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "listener" for t in node.targets):
            break
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "AUTH" for t in node.targets):
            node.value = ast.parse(repr({"salt": "00", "hash": hashlib.pbkdf2_hmac(
                "sha256", b"synthetic", b"\x00", 250000).hex()}), mode="eval").body
        nodes.append(node)
    namespace = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), str(MAINTENANCE), "exec"), namespace)
    namespace["STATE"] = tmp_path / "run"
    namespace["STATE"].mkdir(mode=0o700)
    parent = tmp_path / "persistent"
    parent.mkdir(mode=0o700)
    namespace["CLOUD_BACKUP"] = parent / "cloud-backup.json"
    namespace["save_state"]("session.json", {"hash": hashlib.sha256(TOKEN.encode()).hexdigest(),
                                             "expires": namespace["time"].monotonic() + 300})
    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected listener/native/system/provider action")
    monkeypatch.setattr(namespace["subprocess"], "run", forbidden)
    monkeypatch.setattr(namespace["socket"], "socket", forbidden)
    return namespace


def request(server, action="cloud-backup-status", **fields):
    return server["request"]({"action": action, "session": TOKEN, **fields})


def save(server, revision=0, preferences=None, **fields):
    return request(server, "cloud-backup-save", expected_revision=revision,
                   preferences=PREFERENCES if preferences is None else preferences, **fields)


def test_authenticated_save_reopen_and_static_status(server):
    code, result, job = request(server)
    assert code == 200 and not result["configured"] and result["revision"] == 0 and job is None
    assert result["preferences"] is None
    assert save(server)[0] == 200
    code, result, job = request(server, "cloud-backup-settings")
    assert code == 200 and result["revision"] == 1 and result["preferences"] == PREFERENCES and job is None
    assert result["readiness"] == {"destination_connected": False, "source_admission": "unqualified",
                                    "scheduler_installed": False, "scheduler_active": False,
                                    "uploads_enabled": False, "last_verified_upload": None,
                                    "verified_file_count": None}
    path = server["CLOUD_BACKUP"]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and path.stat().st_size <= 2048
    stored = json.loads(path.read_text())
    assert set(stored) == {"schema_version", "revision", "preferences"}
    assert stored["schema_version"] == 1
    saved = save(server, 1, preferences=dict(PREFERENCES, schedule_requested=True))
    assert saved[1]["message"] == "Preferences saved; automatic uploads not activated"
    assert saved[1]["readiness"]["uploads_enabled"] is False
    assert saved[1]["readiness"]["scheduler_active"] is False
    assert list(path.parent.iterdir()) == [path]


@pytest.mark.parametrize("field,value", [
    ("password", "secret"), ("remote_config", "remote:"), ("enabled", True),
    ("destination_alias", "https://invalid"), ("destination_alias", "x;id"),
    ("destination_alias", "a" * 33), ("destination_folder", "../escape"),
    ("destination_folder", "/absolute"), ("destination_folder", "x/../../a"),
    ("destination_folder", "x/$(id)"), ("destination_folder", "a" * 129),
    ("timezone", ""), ("timezone", "../UTC"), ("timezone", "Invalid/Nowhere"),
    ("timezone", "local"), ("daily_time", "24:00"), ("daily_time", "1:00"),
    ("daily_time", ""), ("schedule_requested", 1)])
def test_invalid_preferences_before_write(server, field, value):
    preferences = dict(PREFERENCES, **{field: value})
    assert save(server, preferences=preferences)[0] == 400
    assert not server["CLOUD_BACKUP"].exists()


@pytest.mark.parametrize("revision", [True, -1, 2147483647, "0", None])
def test_invalid_revision(server, revision):
    assert save(server, revision)[0] == 400
    assert not server["CLOUD_BACKUP"].exists()


def test_strict_request_and_no_dispatch(server):
    for key in ("enabled", "safe", "connected", "source", "command", "remote", "token"):
        assert save(server, **{key: True})[0] == 400
        assert request(server, **{key: True})[0] == 400
    for action in ("cloud-backup-now", "cloud-backup-start", "upload", "sync"):
        assert request(server, action)[0] == 400
    assert not server["CLOUD_BACKUP"].exists()
    assert request(server, "support")[1] == {"authorized": True}
    assert server["ALLOWED"] == {"refresh": "cloudstick-direct-refresh.timer", "website": "cloudstick-direct-ui.service"}
    assert server["START_ALLOWED"] == {"clock": "cloudstick-clock.service", "guardian": "cloudstick-guardian.service"}


def test_unknown_fields_property_before_state_access(server, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unknown-field request accessed persistent state")
    monkeypatch.setitem(server, "cloud_backup_read", forbidden)
    @settings(max_examples=25, deadline=None, derandomize=True, database=None)
    @given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz_", min_size=1, max_size=24).filter(
        lambda key: key not in {"action", "session", "preferences", "expected_revision"}))
    def check(key):
        assert save(server, **{key: True})[0] == 400
        assert request(server, **{key: True})[0] == 400
    check()
    assert not server["CLOUD_BACKUP"].exists()


@pytest.mark.parametrize("expired", [False, True])
def test_auth_before_settings_read_or_write(server, monkeypatch, expired):
    if expired:
        server["save_state"]("session.json", {"expires": 0})
    else:
        monkeypatch.setitem(server, "valid_session", lambda *args, **kwargs: False)
    def forbidden(*args, **kwargs):
        pytest.fail("Settings touched before authentication")
    monkeypatch.setitem(server, "cloud_backup_request", forbidden)
    for action in ("cloud-backup-status", "cloud-backup-settings", "cloud-backup-save"):
        assert request(server, action)[0] == 401


def test_stale_concurrent_saves(server):
    results = []
    workers = [threading.Thread(target=lambda: results.append(save(server)[0])) for _ in range(2)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(3)
        assert not worker.is_alive()
    assert sorted(results) == [200, 409]
    assert request(server)[1]["revision"] == 1


def test_temp_collision_never_deletes_existing_file(server, monkeypatch):
    path = server["CLOUD_BACKUP"].parent / (".cloud-backup-" + "a" * 32)
    path.write_bytes(b"existing")
    path.chmod(0o600)
    monkeypatch.setattr(server["secrets"], "token_hex", lambda size: "a" * 32)
    assert save(server)[0] == 503
    assert path.read_bytes() == b"existing"
    assert not server["CLOUD_BACKUP"].exists()


@pytest.mark.parametrize("change", ["disappearance", "during_read"])
def test_changed_read_fails_closed(server, monkeypatch, change):
    assert save(server)[0] == 200
    path = server["CLOUD_BACKUP"]
    if change == "disappearance":
        original = os.open
        def changed(name, *args, **kwargs):
            if name == path.name:
                raise FileNotFoundError("synthetic changed entry")
            return original(name, *args, **kwargs)
        monkeypatch.setattr(os, "open", changed)
    else:
        original = os.read
        def changed(fd, count):
            path.write_bytes(b"changed")
            return original(fd, count)
        monkeypatch.setattr(os, "read", changed)
    assert request(server)[0] == 503


@pytest.mark.parametrize("raw", [b"", b"not-json", b"[]", b"{}", b"x" * 2049,
                                 b'{"revision":1,"revision":2}', b"[" * 1024 + b"]" * 1024])
def test_malformed_never_reset(server, raw):
    path = server["CLOUD_BACKUP"]
    path.write_bytes(raw)
    path.chmod(0o600)
    assert request(server)[0] == 503
    assert save(server)[0] == 503
    assert path.read_bytes() == raw


@pytest.mark.parametrize("field,value", [("schema_version", True), ("schema_version", 2),
                                        ("revision", True), ("revision", 0), ("revision", 2147483648),
                                        ("preferences", {}), ("extra", "secret")])
def test_invalid_stored_schema(server, field, value):
    assert save(server)[0] == 200
    path = server["CLOUD_BACKUP"]
    record = json.loads(path.read_text())
    record[field] = value
    raw = json.dumps(record).encode()
    path.write_bytes(raw)
    assert request(server)[0] == 503 and save(server, 1)[0] == 503
    assert path.read_bytes() == raw


@pytest.mark.parametrize("identity", ["st_uid", "st_gid"])
def test_unsafe_file_identity_refused_before_open(server, monkeypatch, identity):
    assert save(server)[0] == 200
    real_stat = os.stat
    def metadata(path, *args, **kwargs):
        info = real_stat(path, *args, **kwargs)
        if path == "cloud-backup.json":
            values = {field: getattr(info, field) for field in (
                "st_mode", "st_uid", "st_gid", "st_nlink", "st_size")}
            values[identity] += 1
            return SimpleNamespace(**values)
        return info
    monkeypatch.setattr(os, "stat", metadata)
    real_open = os.open
    def open_file(path, *args, **kwargs):
        if path == "cloud-backup.json":
            pytest.fail("Wrong-owner file opened")
        return real_open(path, *args, **kwargs)
    monkeypatch.setattr(os, "open", open_file)
    assert request(server)[0] == 503 and save(server, 1)[0] == 503


@pytest.mark.parametrize("unsafe", ["symlink", "hardlink", "fifo", "file_mode", "parent_mode", "parent_symlink", "owner", "group", "unreadable"])
def test_unsafe_metadata_refused(server, monkeypatch, unsafe):
    path = server["CLOUD_BACKUP"]
    if unsafe == "symlink":
        path.symlink_to("/never-read-settings-target")
    elif unsafe == "hardlink":
        target = path.parent / "other"
        target.write_bytes(b"private")
        target.chmod(0o600)
        path.hardlink_to(target)
    elif unsafe == "fifo":
        os.mkfifo(path, mode=0o600)
    elif unsafe == "parent_symlink":
        moved = path.parent.with_name("moved")
        path.parent.rename(moved)
        path.parent.symlink_to(moved, target_is_directory=True)
    elif unsafe == "parent_mode":
        path.parent.chmod(0o750)
    elif unsafe == "file_mode":
        path.write_bytes(b"private")
        path.chmod(0o640)
    elif unsafe in ("owner", "group"):
        # Model expected identity mismatch without chown, root or account lookup.
        name = "geteuid" if unsafe == "owner" else "getegid"
        original = getattr(os, name)()
        monkeypatch.setattr(os, name, lambda: original + 1)
    else:
        original = os.open
        def denied(name, *args, **kwargs):
            if name == path.parent:
                raise PermissionError("synthetic")
            return original(name, *args, **kwargs)
        monkeypatch.setattr(os, "open", denied)
    def forbidden(*args, **kwargs):
        pytest.fail("Unsafe data read")
    monkeypatch.setattr(os, "read", forbidden)
    assert request(server)[0] == 503
    assert save(server)[0] == 503


@pytest.mark.parametrize("failure", ["write", "file_sync", "replace", "directory_sync"])
def test_atomic_errors_and_reconciliation(server, monkeypatch, failure):
    assert save(server)[0] == 200
    path = server["CLOUD_BACKUP"]
    original = path.read_bytes()
    with monkeypatch.context() as patch:
        if failure == "write":
            patch.setattr(os, "fdopen", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("synthetic")))
        elif failure == "replace":
            patch.setattr(os, "replace", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("synthetic")))
        else:
            real = os.fsync
            def sync(fd):
                directory = stat.S_ISDIR(os.fstat(fd).st_mode)
                if directory == (failure == "directory_sync"):
                    raise OSError("synthetic")
                return real(fd)
            patch.setattr(os, "fsync", sync)
        code, result, job = save(server, 1, preferences=dict(PREFERENCES, daily_time="22:30"))
    assert code == 503 and "reload" in result["message"] and job is None
    assert list(path.parent.iterdir()) == [path]
    if failure == "directory_sync":
        assert request(server)[1]["revision"] == 2  # replaced, durability uncertain
        assert save(server, 1)[0] == 409
    else:
        assert path.read_bytes() == original


def test_exact_unit_contract_and_no_tmpfiles_conflict():
    unit = (ROOT / "installer/payload/etc/systemd/system/cloudstick-maintenance.service").read_text()
    for line in ("StateDirectory=cloudstick-maintenance", "StateDirectoryMode=0700", "User=cloudstick-maint",
                 "Group=cloudstick-maint", "ProtectSystem=strict", "ProtectHome=true", "NoNewPrivileges=true",
                 "PrivateTmp=true", "RuntimeDirectory=cloudstick-maintenance-state", "RuntimeDirectoryMode=0700",
                 "RuntimeDirectoryPreserve=yes", "UMask=0077", "MemoryMax=64M",
                 "ExecStart=/usr/bin/python3 -B /opt/cloudstick-maintenance/server.py"):
        assert unit.splitlines().count(line) == 1
    assert "ReadWritePaths" not in unit
    assert "cloudstick-maintenance" not in (ROOT / "installer/payload/etc/tmpfiles.d/cloudstick-direct.conf").read_text()


@pytest.mark.parametrize("local,fault", [(local, fault) for local in (False, True)
                                      for fault in ("origin", "header", "type", "size", "host")
                                      if local or fault != "host"])
def test_actual_http_control_guards_unchanged(local, fault, monkeypatch):
    tree = ast.parse(WEBSITE.read_text())
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    cls = next(c for c in classes if c.name == ("LocalControlHandler" if local else "Handler"))
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "do_POST")
    module = ast.Module(body=[method], type_ignores=[])
    namespace = {}
    exec(compile(ast.fix_missing_locations(module), str(WEBSITE), "exec"), namespace)
    headers = {"Origin": "http://127.0.0.1:8092" if local else "https://cloudstick.invalid",
               "Host": "127.0.0.1:8092", "Content-Type": "application/json", "X-CloudStick-Repair": "1",
               "Content-Length": "2049" if fault == "size" else "1"}
    key = {"origin": "Origin", "header": "X-CloudStick-Repair", "type": "Content-Type", "host": "Host"}.get(fault)
    if key:
        headers[key] = "invalid"
    errors = []
    handler = SimpleNamespace(path="/api/maintenance", headers=headers, rfile=io.BytesIO(b"{}"),
                              wfile=io.BytesIO(), send_response=lambda code: errors.append(code),
                              send_header=lambda *args: None, end_headers=lambda: None,
                              send_error=lambda code: errors.append(code))
    monkeypatch.setattr(__import__("socket"), "socket", lambda *args: pytest.fail("guard bypass"))
    namespace["do_POST"](handler)
    assert errors == ([503] if fault == "size" else [403])


def test_real_unlock_then_lock_session(server):
    assert server["request"]({"action": "lock", "session": TOKEN})[0] == 200
    assert request(server)[0] == 401
    code, result, job = server["request"]({"action": "unlock", "password": "synthetic"})
    assert code == 200 and job is None
    token = result["session"]
    assert server["request"]({"action": "cloud-backup-settings", "session": token})[0] == 200


def test_public_authenticated_maintenance_still_disabled():
    tree = ast.parse(WEBSITE.read_text())
    cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "ProtectedPublicHandler")
    method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "do_POST")
    namespace = {"auth": lambda handler: True}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), str(WEBSITE), "exec"), namespace)
    responses = []
    handler = SimpleNamespace(path="/api/maintenance", _check=lambda: None,
                              send_error=lambda *args: responses.append(args))
    namespace["do_POST"](handler)
    assert responses == [(403, "Remote maintenance disabled")]

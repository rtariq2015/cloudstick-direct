import importlib.util
import os
import stat
import subprocess
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "qualification", Path(__file__).parents[1] / "tools/rclone_backup/qualification.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@pytest.fixture
def fixture():
    value = MODULE.Fixture()
    (value.source / "a").write_bytes(b"aaaa")
    yield value
    value.close()


def copied(fixture):
    assert fixture.run("copy")["returncode"] == 0


def test_first_copy(fixture):
    before = fixture.hashes(fixture.source)
    copied(fixture)
    assert before == fixture.hashes(fixture.destination) == fixture.hashes(fixture.source)
    assert {p.name for p in fixture.root.iterdir()} == {"source", "destination", "history"}


def test_unchanged_skip(fixture):
    copied(fixture)
    result = fixture.run("copy")
    assert result["returncode"] == 0
    assert "Copied" not in result["output"]
    assert fixture.hashes(fixture.history) == {}


def test_new_file(fixture):
    copied(fixture)
    (fixture.source / "b").write_bytes(b"new")
    copied(fixture)
    assert fixture.hashes(fixture.source) == fixture.hashes(fixture.destination)


def test_same_size_mtime_history(fixture):
    (fixture.source / "unchanged").write_bytes(b"stable")
    copied(fixture)
    path = fixture.source / "a"
    before = path.stat()
    path.write_bytes(b"bbbb")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    copied(fixture)
    assert (fixture.destination / "a").read_bytes() == b"bbbb"
    assert (fixture.history / "job-02/a").read_bytes() == b"aaaa"
    copied(fixture)
    assert list(fixture.hashes(fixture.history)) == ["job-02/a"]


def test_source_deletion_keeps_destination(fixture):
    copied(fixture)
    (fixture.source / "a").unlink()
    copied(fixture)
    assert (fixture.destination / "a").read_bytes() == b"aaaa"


def test_identical_new_path_is_another_copy(fixture):
    copied(fixture)
    (fixture.source / "a").rename(fixture.source / "renamed")
    copied(fixture)
    assert len(fixture.hashes(fixture.destination)) == 2


def test_corruption_detected(fixture):
    copied(fixture)
    assert fixture.run("check")["returncode"] == 0
    (fixture.destination / "a").write_bytes(b"xxxx")
    assert fixture.run("check")["returncode"] != 0
    assert fixture.hashes(fixture.source) != fixture.hashes(fixture.destination)


@pytest.mark.parametrize("unsafe", ["symlink", "fifo", "overlap", "traversal"])
def test_refusal_before_native(fixture, unsafe, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("native invocation before admission")
    monkeypatch.setattr(MODULE.subprocess, "run", forbidden)
    if unsafe == "symlink":
        (fixture.source / "link").symlink_to("/unread-target")
    elif unsafe == "fifo":
        os.mkfifo(fixture.source / "fifo")
    elif unsafe == "overlap":
        fixture.history = fixture.destination
    else:
        fixture.source = fixture.root / "source/../source"
    with pytest.raises(ValueError):
        fixture.run("copy")


def test_modeled_timeout_no_retry(fixture, monkeypatch):
    calls = []
    def timeout(argv, **kwargs):
        calls.append((argv, kwargs))
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
    monkeypatch.setattr(MODULE.subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        fixture.run("copy")
    assert len(calls) == 1
    assert calls[0][1]["timeout"] == 15
    assert calls[0][1]["env"] == {"PATH": "/usr/bin:/bin", "LANG": "C"}


def test_selected_literal_subset_and_check(fixture):
    names = [" leading and trailing ", "#report", ";literal", "nested/a space.txt"]
    (fixture.source / "nested").mkdir()
    for index, name in enumerate(names):
        (fixture.source / name).write_bytes(f"synthetic-{index}".encode())
    before = fixture.hashes(fixture.source)
    selection = fixture.select(names)
    result = fixture.run("copy", selection)
    assert result["returncode"] == 0 and result["selection_verified"]
    assert fixture.hashes(fixture.destination) == {name: before[name] for name in names}
    assert fixture.hashes(fixture.source) == before
    assert fixture.run("check", selection)["selection_verified"]
    assert not (fixture.destination / "a").exists()


def test_selected_history_retention_no_staging(fixture):
    (fixture.source / "unselected").write_bytes(b"not for transfer")
    (fixture.destination / "a").write_bytes(b"old!")
    (fixture.destination / "unselected").write_bytes(b"keep")
    (fixture.destination / "destination-only").write_bytes(b"retained")
    selection = fixture.select(["a"])
    assert fixture.run("copy", selection)["selection_verified"]
    assert (fixture.history / "job-01/a").read_bytes() == b"old!"
    assert list(fixture.hashes(fixture.history)) == ["job-01/a"]
    assert (fixture.destination / "unselected").read_bytes() == b"keep"
    assert (fixture.destination / "destination-only").read_bytes() == b"retained"
    assert fixture.run("copy", selection)["selection_verified"]
    assert list(fixture.hashes(fixture.history)) == ["job-01/a"]
    assert {p.name for p in fixture.root.iterdir()} == {"source", "destination", "history"}


def test_selected_unsafe_and_bounds_before_native(fixture, monkeypatch):
    monkeypatch.setattr(MODULE.subprocess, "run", lambda *args, **kwargs: pytest.fail("unsafe invocation"))
    invalid = [[], ["a", "a"], ["../outside"], ["/absolute"], ["./a"], ["a//b"],
               ["a/../b"], ["a\\b"], ["C:/a"], ["*.txt"], ["a?"], ["[ab]"],
               ["a\nfile"], ["a\x00file"], ["a\x7ffile"],
               ["x" * 257], ["/".join(["x"] * 9)], [f"file{i}" for i in range(33)],
               [f"{i}" + "x" * 255 for i in range(8)]]
    for names in invalid:
        with pytest.raises(ValueError):
            fixture.select(names)
    (fixture.source / "directory").mkdir()
    with pytest.raises(ValueError):
        fixture.select(["directory"])
    (fixture.source / "large").write_bytes(b"x" * 16385)
    with pytest.raises(ValueError):
        fixture.select(["large"])
    for unsafe in ("link", "fifo"):
        path = fixture.source / unsafe
        if unsafe == "link":
            path.symlink_to("/never-read-target")
        else:
            os.mkfifo(path)
        with pytest.raises(ValueError):
            fixture.select([unsafe])
        path.unlink()
    deep_name = "/".join(["deep"] * 7 + ["file"])
    deep = fixture.source / deep_name
    deep.parent.mkdir(parents=True)
    deep.write_bytes(b"small")
    with pytest.raises(ValueError, match="projected history depth budget"):
        fixture.run("copy", fixture.select([deep_name]))
    deep.unlink()
    parent = deep.parent
    for _ in range(7):
        parent.rmdir()
        parent = parent.parent
    selection = fixture.select(["a"])
    for index in range(90):
        (fixture.destination / f"existing-{index}").touch()
    with pytest.raises(ValueError, match="projected fixture entry budget"):
        fixture.run("copy", selection)


def test_selected_missing_or_stale_before_native(fixture, monkeypatch):
    selection = fixture.select(["a"])
    monkeypatch.setattr(MODULE.subprocess, "run", lambda *args, **kwargs: pytest.fail("stale invocation"))
    with pytest.raises(ValueError):
        fixture.select(["missing"])
    before = (fixture.source / "a").stat()
    (fixture.source / "a").write_bytes(b"bbbb")
    os.utime(fixture.source / "a", ns=(before.st_atime_ns, before.st_mtime_ns))
    with pytest.raises(ValueError):
        fixture.run("copy", selection)
    selection = fixture.select(["a"])
    (fixture.source / "a").unlink()
    with pytest.raises(ValueError):
        fixture.run("copy", selection)
    assert fixture.results == []


def test_selected_actual_native_missing_exit_zero_rejected(fixture, monkeypatch):
    selection = fixture.select(["a"])
    native = MODULE.subprocess.run
    def missing(argv, **kwargs):
        (fixture.source / "a").unlink()  # modeled gap; actual native invocation follows
        return native(argv, **kwargs)
    monkeypatch.setattr(MODULE.subprocess, "run", missing)
    with pytest.raises(ValueError):
        fixture.run("copy", selection)
    assert fixture.results[-1]["returncode"] == 0  # actual native missing-file behavior
    assert fixture.results[-1]["selection_verified"] is False
    assert not (fixture.destination / "a").exists()


def test_selected_source_change_after_native_not_success(fixture, monkeypatch):
    selection = fixture.select(["a"])
    native = MODULE.subprocess.run
    def changed(argv, **kwargs):
        result = native(argv, **kwargs)
        (fixture.source / "a").write_bytes(b"bbbb")
        return result
    monkeypatch.setattr(MODULE.subprocess, "run", changed)
    with pytest.raises(ValueError):
        fixture.run("copy", selection)
    assert fixture.results[-1]["returncode"] == 0
    assert fixture.results[-1]["selection_verified"] is False


def test_selected_check_does_not_claim_unselected_integrity(fixture):
    (fixture.source / "other").write_bytes(b"good")
    (fixture.destination / "other").write_bytes(b"bad!")
    selection = fixture.select(["a"])
    assert fixture.run("copy", selection)["selection_verified"]
    checked = fixture.run("check", selection)
    assert checked["returncode"] == 0 and checked["selection_verified"]
    assert checked["verification_scope"] == "selected owned local files only"
    assert checked["selected_names"] == ["a"]
    assert (fixture.destination / "other").read_bytes() == b"bad!"
    (fixture.destination / "a").write_bytes(b"xxxx")
    assert fixture.run("check", selection)["returncode"] != 0


def test_selected_metadata_environment_and_containment(fixture, monkeypatch):
    selection = fixture.select(["a"])
    native = MODULE.subprocess.run
    seen = []
    def inspect(argv, **kwargs):
        path = Path(argv[argv.index("--files-from-raw") + 1])
        assert path.parent == fixture.root and path.read_bytes() == b"a\n"
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert kwargs["env"] == {"PATH": "/usr/bin:/bin", "LANG": "C"}
        assert kwargs["shell"] is False and kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["timeout"] == 15
        seen.append(path)
        return native(argv, **kwargs)
    monkeypatch.setattr(MODULE.subprocess, "run", inspect)
    assert fixture.run("copy", selection)["selection_verified"]
    assert len(seen) == 1 and not seen[0].exists()
    assert fixture.run("check", selection)["selection_verified"]
    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
    monkeypatch.setattr(MODULE.subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        fixture.run("copy", selection)
    assert {path.name for path in fixture.root.iterdir()} == {"source", "destination", "history"}
    fixture.source = fixture.root / "source/../source"
    with pytest.raises(ValueError):
        fixture.run("copy", selection)

import importlib.util
import os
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

"""Actual Fixture budget boundaries with owned files and simulated subprocess only."""
import subprocess

import pytest
from test_rclone_backup import MODULE


@pytest.fixture
def fixture():
    value = MODULE.Fixture()
    (value.source / "a").write_bytes(b"same")
    (value.destination / "a").write_bytes(b"same")
    yield value
    value.close()


def assert_no_further_commands(fixture, selection, calls):
    before = len(calls)
    for operation in ("copy", "check"):
        for choice in (None, selection):
            with pytest.raises(ValueError, match="invocation budget"):
                fixture.run(operation, choice)
        with pytest.raises(ValueError, match="invocation budget"):
            fixture._run(operation)
    assert len(calls) == before and fixture.jobs == 20
    assert {p.name for p in fixture.root.iterdir()} == {"source", "destination", "history"}


@pytest.mark.parametrize("prior", [18, 19, 20])
def test_twentieth_selected_command_verifies_then_next_refused(fixture, monkeypatch, prior):
    choice = fixture.select(["a"])
    fixture.jobs = prior  # Model prior commands without executing native tools.
    calls = []
    def native(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, b"simulated successful native result")
    monkeypatch.setattr(MODULE.subprocess, "run", native)
    if prior < 20:
        result = fixture.run("copy", choice)
        assert result["selection_verified"] and fixture.jobs == prior + 1
        if prior == 18:
            assert fixture.run("check", choice)["selection_verified"]
    assert len(calls) == 20 - prior and fixture.jobs == 20
    assert fixture.select(["a"]) == choice  # Postflight retains all read guards at20.
    assert fixture.hashes(fixture.source) == fixture.hashes(fixture.destination)
    assert_no_further_commands(fixture, choice, calls)


@pytest.mark.parametrize("failure", ["timeout", "changed_source", "native_error"])
def test_twentieth_failure_cleanup_never_resets_or_replays(fixture, monkeypatch, failure):
    choice = fixture.select(["a"])
    fixture.jobs = 19
    calls = []
    def native(argv, **kwargs):
        calls.append(argv)
        if failure == "timeout":
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        if failure == "changed_source":
            (fixture.source / "a").write_bytes(b"edit")
        return subprocess.CompletedProcess(argv, 1 if failure == "native_error" else 0, b"simulated")
    monkeypatch.setattr(MODULE.subprocess, "run", native)
    if failure == "timeout":
        with pytest.raises(subprocess.TimeoutExpired):
            fixture.run("copy", choice)
    elif failure == "changed_source":
        with pytest.raises(ValueError, match="selected source changed"):
            fixture.run("copy", choice)
        assert fixture.results[-1]["selection_verified"] is False
    else:
        result = fixture.run("check", choice)
        assert result["returncode"] == 1 and result["selection_verified"] is False
    assert fixture.jobs == 20 and len(calls) == 1
    assert_no_further_commands(fixture, choice, calls)


def test_postflight_admission_keeps_owner_and_path_guards(fixture, monkeypatch):
    fixture.jobs = 20
    monkeypatch.setattr(MODULE.subprocess, "run", lambda *args, **kwargs: pytest.fail("budget bypass"))
    (fixture.source / "unsafe").symlink_to("/never-read-target")
    with pytest.raises(ValueError, match="symlink"):
        fixture.select(["a"])
    (fixture.source / "unsafe").unlink()
    fixture.owner = -1
    with pytest.raises(ValueError, match="fixture owner"):
        fixture.select(["a"])

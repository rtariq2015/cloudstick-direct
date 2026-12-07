"""Fresh minimal processes outside cwd; no Orca restart, browser or downloads."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def python_binding():
    path = ROOT / ".venv-devtools"
    return "symlink" if path.is_symlink() else "directory" if path.is_dir() else "absent"


def main():
    os.umask(0o077)
    spec = importlib.util.spec_from_file_location("old_persistence", ROOT / "tools/dev/verify_persistence.py")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    before = old.global_hashes()
    env = {"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "LANG": "C.UTF-8"}
    results = []
    wrapper = str(ROOT / "tools/dev/check.sh")
    commands = [["/bin/sh", wrapper, "native-versions"],
                ["/bin/sh", wrapper, "bats"],
                ["/bin/sh", wrapper, "shellcheck", str(ROOT / "tools/dev/check.sh"), str(ROOT / "tools/dev/setup.sh")],
                ["/bin/sh", wrapper, "environment"]]
    with tempfile.TemporaryDirectory(dir=ROOT / ".devtools/tmp") as outside:
        for command in commands:
            result = subprocess.run(command, cwd=outside, env=env, capture_output=True, timeout=70)
            results.append({"command": command, "exit": result.returncode})
        # Runner positive control: intentionally failing fixture must fail TAP.
        path = Path(outside) / "positive.bats"
        path.write_text('@test "synthetic expected failure" { false; }\n')
        native_spec = importlib.util.spec_from_file_location("native", ROOT / "tools/dev/native_check.py")
        native = importlib.util.module_from_spec(native_spec)
        native_spec.loader.exec_module(native)
        p = subprocess.run([native.tool("bats-core"), "--tap", str(path)],
                           cwd=outside, env=native.clean_env(), capture_output=True, timeout=15)
        runner_detected = p.returncode == 1 and b"not ok 1" in p.stdout
        # Missing installation stays closed even with a usable global PATH.
        fake = Path(outside) / "missing"
        (fake / "tools/dev").mkdir(parents=True)
        for name in ("check.sh", "native_check.py", "native-tools.lock.json"):
            (fake / "tools/dev" / name).write_bytes((ROOT / "tools/dev" / name).read_bytes())
        lock = json.loads((fake / "tools/dev/native-tools.lock.json").read_text())
        for row in lock.values():
            row["prefix"] = str(fake / "absent")
        (fake / "tools/dev/native-tools.lock.json").write_text(json.dumps(lock))
        p = subprocess.run(["/bin/sh", str(fake / "tools/dev/check.sh"), "native-versions"],
                           env=env, cwd=outside, capture_output=True, timeout=10)
        missing_closed = p.returncode == 2 and not (fake / ".devtools/native").exists()
    unchanged = before == old.global_hashes()
    passed = all(r["exit"] == 0 for r in results) and unchanged and runner_detected and missing_closed
    report = {"passed": passed, "commands": results, "global_allowlist_unchanged": unchanged,
              "bats_expected_bad_detected": runner_detected, "missing_binding_closed": missing_closed,
              "fresh_process_only": True, "orcarestart": False,
              "python_binding": python_binding()}
    output = ROOT / ".devtools/artifacts/native-persistence.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

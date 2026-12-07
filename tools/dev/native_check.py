"""Pinned ShellCheck/Bats only; no setup or global fallback."""
import hashlib,json,os,subprocess,sys
import stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
LOCK=ROOT/"tools/dev/native-tools.lock.json"

def clean_env():
    return {"PATH": "/usr/bin:/bin", "HOME": str(ROOT / ".devtools/tmp"),
            "TMPDIR": str(ROOT / ".devtools/tmp"), "LANG": "C.UTF-8"}

def tool(name):
    spec = json.loads(LOCK.read_text())[name]
    prefix = ROOT / spec["prefix"]
    if not stat.S_ISDIR(prefix.lstat().st_mode):
        raise ValueError("native prefix type")
    if not stat.S_ISREG((prefix / "manifest.json").lstat().st_mode):
        raise ValueError("native manifest type")
    manifest_bytes = (prefix / "manifest.json").read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != spec["manifest_sha256"]:
        raise ValueError("native manifest integrity")
    manifest = json.loads(manifest_bytes)
    links = spec.get("fixture_symlinks", {})
    fixture = Path("bats-core-" + spec.get("commit", "") + "/test/fixtures")
    if links and name != "bats-core":
        raise ValueError("unexpected native links")
    expected_entries = {"manifest.json"}
    for relative in set(manifest) | set(links):
        entry = Path(relative)
        if entry.is_absolute() or ".." in entry.parts or str(entry) != relative:
            raise ValueError("unsafe native manifest entry")
        expected_entries.add(relative)
        expected_entries.update(str(p) for p in entry.parents if str(p) != ".")
    actual_entries = set()
    for directory, dirs, files in os.walk(prefix, followlinks=False):
        for entry_name in dirs + files:
            entry = Path(directory) / entry_name
            relative = entry.relative_to(prefix).as_posix()
            mode = entry.lstat().st_mode
            if relative in links:
                if (not Path(relative).is_relative_to(fixture)
                        or not stat.S_ISLNK(mode)
                        or os.readlink(entry) != links[relative]
                        or not entry.resolve(strict=True).is_relative_to((prefix / fixture).resolve(strict=True))):
                    raise ValueError("native fixture link integrity")
            elif not (stat.S_ISREG(mode) if relative in manifest or relative == "manifest.json"
                    else stat.S_ISDIR(mode)):
                raise ValueError("unsafe native entry type")
            actual_entries.add(relative)
    if actual_entries != expected_entries:
        raise ValueError("native inventory integrity")
    for relative, expected in manifest.items():
        path = prefix / relative
        if not path.resolve().is_relative_to(prefix.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("native tool integrity")
    paths = {"shellcheck": "shellcheck-v0.12.0/shellcheck",
             "bats-core": "bats-core-" + spec.get("commit", "") + "/bin/bats"}
    binary = prefix / paths[name]
    version = subprocess.run([str(binary), "--version"], capture_output=True, timeout=10, check=True, env=clean_env())
    if spec["version"] not in version.stdout.decode():
        raise ValueError("native tool version")
    return str(binary)

def main():
    os.umask(0o077)
    (ROOT / ".devtools/tmp").mkdir(parents=True, exist_ok=True)
    command = sys.argv[1]
    if command == "shellcheck":
        paths = sys.argv[2:]
        if not paths:
            raise ValueError("explicit shell paths required")
        proc = subprocess.run([tool("shellcheck"), "--format=json", "--", *paths], capture_output=True, timeout=60, env=clean_env())
        if proc.returncode not in (0, 1):
            raise ValueError("ShellCheck execution error")
        diagnostics = json.loads(proc.stdout)
        counts = {}
        for d in diagnostics:
            key = "SC" + str(d["code"]) + ":" + d["level"]
            counts[key] = counts.get(key, 0) + 1
        print(json.dumps({"count": len(diagnostics), "codes_severities": counts}))
        return proc.returncode
    if command == "bats":
        return subprocess.run([tool("bats-core"), "--tap", str(ROOT / "tests/shell")], timeout=60, env=clean_env()).returncode
    if command == "native-versions":
        for name, spec in json.loads(LOCK.read_text()).items():
            tool(name)
            print(name, spec["version"])
        return 0
    raise ValueError("unknown native check")

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Exception, KeyboardInterrupt):
        print("Native check failed closed; inspect bindings", file=sys.stderr)
        sys.exit(2)

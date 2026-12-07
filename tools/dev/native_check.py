"""Pinned ShellCheck/Bats only; no setup or global fallback."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
LOCK=ROOT/"tools/dev/native-tools.lock.json"

def clean_env():
    return {"PATH": "/usr/bin:/bin", "HOME": str(ROOT / ".devtools/tmp"), "LANG": "C.UTF-8"}

def tool(name):
    spec = json.loads(LOCK.read_text())[name]
    prefix = ROOT / spec["prefix"]
    manifest_bytes = (prefix / "manifest.json").read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != spec["manifest_sha256"]:
        raise ValueError("native manifest integrity")
    manifest = json.loads(manifest_bytes)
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

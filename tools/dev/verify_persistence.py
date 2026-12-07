"""Controlled fresh-process verification, no Orca restart or global configuration edits."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def global_hashes():
    # Configuration allowlist only: never inspect credentials or session records.
    home = Path.home()
    paths = [home / '.codex/config.toml', home / '.config/pip/pip.conf', home / '.config/ruff/ruff.toml']
    return {str(path.relative_to(home)): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None for path in paths}


def main():
    before = global_hashes()
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(Path.home()), 'LANG': 'C.UTF-8',
           'DO_NOT_TRACK': '1', 'TRAIL_CLOUD': '0', 'TRAIL_NO_FETCH': '1'}
    wrapper = ROOT / 'tools/dev/check.sh'
    results = []
    with tempfile.TemporaryDirectory(prefix='fresh-session-') as outside:
        for command in ('environment', 'properties', 'browser'):
            result = subprocess.run(['/bin/sh', str(wrapper), command], cwd=outside,
                                    env=env, text=True, capture_output=True, timeout=120)
            results.append({'command': command, 'exit': result.returncode,
                            'stdout': result.stdout, 'stderr': result.stderr})
        tracked = subprocess.run(['/usr/bin/git', '-C', str(ROOT), 'ls-files', '--error-unmatch',
                                  'AGENTS.md', 'tools/dev/policy.json', 'tools/dev/check.sh',
                                  'docs/DEVELOPMENT-TOOLS.md'], env=env, capture_output=True)
        ignored = subprocess.run(['/usr/bin/git', '-C', str(ROOT), 'check-ignore',
                                  '.devtools/tmp', '.devtools/cache', '.devtools/artifacts', '.venv-devtools'],
                                 env=env, text=True, capture_output=True)
    after = global_hashes()
    report = {'kind': 'controlled fresh shell/Python processes, not Orca restart',
              'no_inherited_virtualenv': 'VIRTUAL_ENV' not in env,
              'global_config_hashes_unchanged': before == after,
              'global_config_presence': {key: value is not None for key, value in before.items()},
              'tracked_policy': tracked.returncode == 0,
              'ignored_paths': ignored.stdout.splitlines(), 'commands': results,
              'limits': 'Fixed allowlist hash equality does not prove all global state unchanged or enforce future agent policy.'}
    output = ROOT / '.devtools/artifacts/persistence.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n')
    passed = before == after and tracked.returncode == 0 and len(report['ignored_paths']) == 4 and all(row['exit'] == 0 for row in results)
    print(json.dumps({'passed': passed, 'report': str(output)}))
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

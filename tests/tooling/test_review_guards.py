"""Exercise real tooling entry points with synthetic hostile inputs, offline."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def test_browser_injected_overflow_fails():
    code = """
import runpy
d = runpy.run_path('tools/dev/browser_smoke.py')
main = d['main']
main.__globals__['HTML'] += '<div style="width:10000px">SYNTHETIC OVERFLOW</div>'
try:
    main()
except RuntimeError as error:
    if 'overflow' not in str(error):
        raise
else:
    raise SystemExit('overflow incorrectly accepted')
"""
    result = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_pytest_inherited_injection_is_ignored():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'tools/dev').mkdir(parents=True)
        (root / 'tests/tooling').mkdir(parents=True)
        shutil.copyfile(ROOT / 'tools/dev/check.sh', root / 'tools/dev/check.sh')
        (root / '.venv-devtools').symlink_to(ROOT / '.venv-devtools', target_is_directory=True)
        (root / 'injector.py').write_text("from pathlib import Path\nPath('INJECTION-RAN').touch()\n")
        (root / 'tests/tooling/test_fixture.py').write_text('def test_selected():\n    assert True\n')
        for variable, value in [('PYTEST_PLUGINS', 'injector'), ('PYTEST_ADDOPTS', '-p injector --collect-only')]:
            env = dict(os.environ, **{variable: value})
            result = subprocess.run(['/bin/sh', str(root / 'tools/dev/check.sh'), 'properties'], cwd='/', env=env, text=True, capture_output=True)
            assert result.returncode == 0, result.stdout + result.stderr
            assert not (root / 'INJECTION-RAN').exists(), variable
            assert '1 passed' in result.stdout, result.stdout


def test_browser_verdict_survives_optimized_python():
    code = """
import runpy
verdict = runpy.run_path('tools/dev/browser_smoke.py')['require_clean_result']
for viewport in [[1440, 1000], [390, 844]]:
    clean = dict(viewport=viewport, horizontal_overflow=False, unexpected_requests=[], page_errors=[])
    verdict(clean)
    for key, bad in [('horizontal_overflow', True), ('unexpected_requests', ['SYNTHETIC invalid request']), ('page_errors', ['SYNTHETIC error'])]:
        result = dict(clean, **{key: bad})
        try:
            verdict(result)
        except RuntimeError as error:
            if key not in str(error):
                raise
        else:
            raise SystemExit('unsafe browser verdict accepted: ' + key)
"""
    for flags in [[], ['-O']]:
        result = subprocess.run([sys.executable, '-B', *flags, '-c', code], cwd=ROOT, text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr


def test_wheel_hash_guard_normal_and_optimized():
    code = """
import hashlib, io, json, pathlib, runpy, tempfile, zipfile
from unittest.mock import patch
d = runpy.run_path('tools/dev/audit_wheels.py')
main = d['main']
with tempfile.TemporaryDirectory() as directory:
    root = pathlib.Path(directory)
    (root / '.devtools/wheels').mkdir(parents=True)
    (root / 'tools/dev').mkdir(parents=True)
    wheel = root / '.devtools/wheels/fixture-1-py3-none-any.whl'
    with zipfile.ZipFile(wheel, 'w') as z:
        z.writestr('fixture-1.dist-info/METADATA', 'Name: fixture\\nVersion: 1\\nLicense: MIT\\n')
    main.__globals__['ROOT'] = root
    pristine_digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    with wheel.open('ab') as output:
        output.write(b'SYNTHETIC CORRUPTION')
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    for matched in [False, True]:
        release = {'urls': [{'filename': wheel.name, 'digests': {'sha256': digest if matched else pristine_digest}}]}
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(release).encode())):
            try:
                main()
            except (RuntimeError, AssertionError):
                if matched:
                    raise
            else:
                if not matched:
                    raise SystemExit('corrupt wheel accepted')
        if not matched and any((root / 'tools/dev' / name).exists() for name in ['wheels.json', 'requirements.lock']):
            raise SystemExit('published before hash acceptance')
    if not (root / 'tools/dev/requirements.lock').exists():
        raise SystemExit('matching wheel not published')
"""
    for flags in [[], ['-O']]:
        result = subprocess.run([sys.executable, '-B', *flags, '-c', code], cwd=ROOT, text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr

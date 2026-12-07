"""Small contract checks for durable policy and fail-closed wrapper dispatch."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def test_six_durable_scenarios():
    policy = json.loads((ROOT / 'tools/dev/policy.json').read_text())
    scenarios = {row['task']: row for row in policy['scenarios']}
    assert set(scenarios) == {'docs-only', 'purePythonbug', 'UIlayout', 'auth/downloadsecurity', 'dependencyrefresh', 'routine-worker-status', 'shell-script'}
    assert 'shellcheck' in scenarios['shell-script']['checks']
    assert scenarios['docs-only']['checks'] == ['renderer', 'diff', 'privacy']
    assert 'browser' in scenarios['UIlayout']['checks']
    assert 'browser' in scenarios['auth/downloadsecurity']['checks']
    assert 'fresh-process-persistence' in scenarios['dependencyrefresh']['checks']
    assert 'browser' not in scenarios['routine-worker-status']['checks']


def test_unknown_stage_fails_before_environment_lookup():
    result = subprocess.run(['sh', str(ROOT / 'tools/dev/check.sh'), 'unknown-stage'], capture_output=True)
    assert result.returncode == 2


def test_missing_environment_has_fixed_action_without_fallback():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / 'tools/dev').mkdir(parents=True)
        shutil.copyfile(ROOT / 'tools/dev/check.sh', root / 'tools/dev/check.sh')
        result = subprocess.run(['sh', str(root / 'tools/dev/check.sh'), 'properties'], cwd='/', capture_output=True)
        assert result.returncode == 3
        assert b'sh tools/dev/setup.sh wheels' in result.stderr
        assert not (root / '.devtools').exists()


def test_setup_requires_explicit_stage():
    result = subprocess.run(['sh', str(ROOT / 'tools/dev/setup.sh')], cwd='/', capture_output=True)
    assert result.returncode == 2

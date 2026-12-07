"""Show policy identity and verify installed locked versions without shell activation."""
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[2]
policy = root / 'tools/dev/policy.json'
inventory = json.loads((root / 'tools/dev/wheels.json').read_text())
versions = {row['name']: version(row['name']) for row in inventory}
for row in inventory:
    if versions[row['name']] != row['version']:
        raise SystemExit('Locked environment mismatch; use approved setup.sh wheels')
print(json.dumps({'policy': json.loads(policy.read_text())['id'],
                  'policy_sha256': hashlib.sha256(policy.read_bytes()).hexdigest(),
                  'python': sys.executable, 'versions': versions,
                  'cache': os.environ['XDG_CACHE_HOME'],
                  'pytest_autoload_disabled': os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']}, indent=2))

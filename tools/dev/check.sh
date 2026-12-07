#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/../.."
case "${1:-}" in
 shellcheck|bats|native-versions)
  exec /usr/bin/python3 -I -B tools/dev/native_check.py "$@" ;;
esac
case "${1:-}" in
 properties|ruff|bandit|browser|environment) ;;
 *) echo 'Use properties, ruff, bandit, browser, or environment' >&2; exit 2 ;;
esac
if [ ! -x .venv-devtools/bin/python ]; then
 echo 'Missing project environment. With tooling setup approval, run: sh tools/dev/setup.sh wheels' >&2
 exit 3
fi
mkdir -p .devtools/tmp .devtools/artifacts
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV PYTEST_PLUGINS PYTEST_ADDOPTS
export TMPDIR="$PWD/.devtools/tmp"
export XDG_CACHE_HOME="$PWD/.devtools/cache"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export HYPOTHESIS_STORAGE_DIRECTORY="$PWD/.devtools/hypothesis"
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.devtools/browsers"
case "$1" in
 environment) .venv-devtools/bin/python tools/dev/environment.py ;;
 properties) .venv-devtools/bin/python -m pytest -p _hypothesis_pytestplugin -p no:cacheprovider tests/tooling -q ;;
 ruff) .venv-devtools/bin/ruff check --no-cache --output-format json installer/payload ;;
 bandit) .venv-devtools/bin/bandit -r installer/payload -f json ;;
 browser) .venv-devtools/bin/python tools/dev/browser_smoke.py ;;
esac

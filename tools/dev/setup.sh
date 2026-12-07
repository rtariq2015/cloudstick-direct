#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/../.."
case "${1:-}" in
 wheels|browser) ;;
 *) echo 'With explicit local tooling setup approval: setup.sh wheels or setup.sh browser' >&2; exit 2 ;;
esac
mkdir -p .devtools/wheels .devtools/tmp
export TMPDIR="$PWD/.devtools/tmp"
export XDG_CACHE_HOME="$PWD/.devtools/cache" PLAYWRIGHT_BROWSERS_PATH="$PWD/.devtools/browsers"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
if [ "$1" = browser ]; then
 test -x .venv-devtools/bin/python || { echo 'Run approved setup.sh wheels first' >&2; exit 3; }
 exec .venv-devtools/bin/python -m playwright install chromium
fi
test -x .venv-devtools/bin/python || python3.12 -m venv .venv-devtools
.venv-devtools/bin/python -m pip --isolated download --index-url https://pypi.org/simple --only-binary=:all: --no-cache-dir --require-hashes -r tools/dev/requirements.lock -d .devtools/wheels
.venv-devtools/bin/python -m pip --isolated install --no-index --no-cache-dir --find-links .devtools/wheels --require-hashes --no-compile -r tools/dev/requirements.lock
# Browser download is an explicit separate step; never install OS dependencies.

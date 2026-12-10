#!/usr/bin/env bats

setup() {
    export QT_CASE_DIR="$BATS_TEST_TMPDIR/case"
    mkdir -p "$QT_CASE_DIR/installer/manager" "$QT_CASE_DIR/bin"
    printf '%s\n' '# synthetic test placeholder' > "$QT_CASE_DIR/installer/manager/test_qt_manager_fixture.py"
    /usr/bin/python3 -c 'from pathlib import Path; import sys; source=Path(sys.argv[1]).read_text(); start=source.index("echo \"===== QT MANAGER FUNCTIONAL AND GRAPHICAL INTEGRATION =====\""); stop=source.index("echo \"===== GIT VALIDATION =====\"",start); Path(sys.argv[2]).write_text("set -euo pipefail\nOPTIONAL_SKIPS=0\n"+source[start:stop]+"printf \"SKIPS=%s\\n\" \"$OPTIONAL_SKIPS\"\n")' "$BATS_TEST_DIRNAME/../../installer/setup/test_all.sh" "$QT_CASE_DIR/runner.sh"
    printf '%s\n' '#!/bin/sh' 'if [ "$2" = "-c" ]; then exit "${QT_PROBE_RC:-0}"; fi' 'printf "%s\n" "$*" >> "$QT_CASE_DIR/calls"' 'exit "${QT_RUN_RC:-0}"' > "$QT_CASE_DIR/bin/qt-python"
    chmod 700 "$QT_CASE_DIR/bin/qt-python"
    cp "$QT_CASE_DIR/bin/qt-python" "$QT_CASE_DIR/bin/python3"
    cd "$QT_CASE_DIR"
}

@test "selected existing Qt environment executes actual test paths" {
    run env CLOUDSTICK_QT_PYTHON="$QT_CASE_DIR/bin/qt-python" bash runner.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"SKIPS=0"* ]]
    [ "$(wc -l < calls)" -eq 1 ]
    [[ "$(cat calls)" == *"installer/manager/test_qt_manager_fixture.py"* ]]
}

@test "explicit unavailable Qt environment fails instead of skipping" {
    run env CLOUDSTICK_QT_PYTHON="$QT_CASE_DIR/bin/qt-python" QT_PROBE_RC=1 bash runner.sh
    [ "$status" -ne 0 ]
    [[ "$output" == *"Selected Qt test environment is unavailable"* ]]
    [ ! -e calls ]
}

@test "default missing Qt is an explicit optional group skip" {
    run env -u CLOUDSTICK_QT_PYTHON PATH="$QT_CASE_DIR/bin:/usr/bin:/bin" QT_PROBE_RC=1 bash runner.sh
    [ "$status" -eq 0 ]
    [[ "$output" == *"SKIPS=1"* ]]
    [[ "$output" == *"Qt environment unavailable"* ]]
    [ ! -e calls ]
}

@test "Qt test failure propagates instead of reaching success summary" {
    run env CLOUDSTICK_QT_PYTHON="$QT_CASE_DIR/bin/qt-python" QT_RUN_RC=9 bash runner.sh
    [ "$status" -eq 9 ]
    [[ "$output" != *"SKIPS=0"* ]]
}

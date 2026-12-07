#!/usr/bin/env bats
# Minimal SYNTHETIC examples for a future installer specification. These are
# shell primitives and wrapper contracts, not an installer implementation.
setup() {
  export BATS_TEST_TIMEOUT=10
  mkdir -p "$BATS_TEST_TMPDIR/mock"
  for name in sudo apt apt-get curl wget ssh systemctl mount umount; do
    printf '#!/bin/sh\nexit 97\n' > "$BATS_TEST_TMPDIR/mock/$name"
    chmod 700 "$BATS_TEST_TMPDIR/mock/$name"
  done
  export PATH="$BATS_TEST_TMPDIR/mock:$PATH"
}

@test "SYNTHETIC prerequisites: missing dependency and mocked privileged command" {
  run bash -c 'command -v definitely_missing_cd_tool >/dev/null'
  [ "$status" -ne 0 ]
  run sudo true
  [ "$status" -eq 97 ]
  run bash -c 'command -v bash >/dev/null'
  [ "$status" -eq 0 ]
}

@test "SYNTHETIC invalid configuration rejects empty required value" {
  run bash -c 'test -n "$1"' _ ''
  [ "$status" -ne 0 ]
  run bash -c 'test -n "$1"' _ synthetic
  [ "$status" -eq 0 ]
}

@test "SYNTHETIC repeated installation: exclusive creation preserves existing bytes" {
  printf 'original\n' > "$BATS_TEST_TMPDIR/state"
  run bash -c 'set -o noclobber; printf changed > "$1"' _ "$BATS_TEST_TMPDIR/state"
  [ "$status" -ne 0 ]
  [ "$(cat "$BATS_TEST_TMPDIR/state")" = original ]
}

@test "SYNTHETIC failed installation: temporary output never becomes final" {
  run bash -c 'printf partial > "$1/tmp"; false && mv "$1/tmp" "$1/final"' _ "$BATS_TEST_TMPDIR"
  [ "$status" -ne 0 ]
  [ ! -e "$BATS_TEST_TMPDIR/final" ]
}

@test "SYNTHETIC upgrade: previous version retained separately" {
  printf old > "$BATS_TEST_TMPDIR/previous"
  printf new > "$BATS_TEST_TMPDIR/next"
  run cp "$BATS_TEST_TMPDIR/next" "$BATS_TEST_TMPDIR/current"
  [ "$status" -eq 0 ]
  [ "$(cat "$BATS_TEST_TMPDIR/previous")" = old ]
  [ "$(cat "$BATS_TEST_TMPDIR/current")" = new ]
}

@test "SYNTHETIC rollback recovery: saved bytes restore local fixture" {
  printf saved > "$BATS_TEST_TMPDIR/backup"
  printf broken > "$BATS_TEST_TMPDIR/current"
  run cp "$BATS_TEST_TMPDIR/backup" "$BATS_TEST_TMPDIR/current"
  [ "$status" -eq 0 ]
  cmp "$BATS_TEST_TMPDIR/backup" "$BATS_TEST_TMPDIR/current"
}

@test "SYNTHETIC permissions: private output stays mode600 without sudo" {
  run bash -c 'umask 077; printf private > "$1"' _ "$BATS_TEST_TMPDIR/private"
  [ "$status" -eq 0 ]
  [ "$(stat -c %a "$BATS_TEST_TMPDIR/private")" = 600 ]
}

@test "SYNTHETIC error reporting: status propagates and clean command passes" {
  run bash -c 'printf synthetic-failure >&2; exit 23'
  [ "$status" -eq 23 ]
  [ "$output" = synthetic-failure ]
  run true
  [ "$status" -eq 0 ]
}

@test "actual wrapper rejects unknown commands without loading Python environment" {
  run sh "$BATS_TEST_DIRNAME/../../tools/dev/check.sh" unknown-command
  [ "$status" -eq 2 ]
}

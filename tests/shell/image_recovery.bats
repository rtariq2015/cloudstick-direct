#!/usr/bin/env bats
# Execute the installer in a temporary tree with no real package operations.
setup() {
  export ROOT="$BATS_TEST_TMPDIR"
  export PATH="$ROOT/bin:$PATH"
  mkdir -p "$ROOT"/{bin,opt/cloudstick-image,usr/bin,usr/share/cloudstick-first-setup,etc/xdg/autostart}
  cd "$ROOT" || return 1
  # Expand sandbox variables only when the temporary script runs.
  # shellcheck disable=SC2016
  sed -e 's|/opt|"$ROOT"/opt|g;s|/usr/|"$ROOT"/usr/|g;s|/etc/|"$ROOT"/etc/|g' \
      -e 's/= 0:755/= "$(id -u):755"/' \
      "$BATS_TEST_DIRNAME/../../device/cloudstick-os/image/prepare" >prepare
  chmod 755 opt/cloudstick-image
  local package
  package=$(awk '$2 ~ /^cloudstick-first-setup_.*_arm64[.]deb$/ { print $2 }' "$BATS_TEST_DIRNAME/../../release/SHA256SUMS")
  [[ "$package" =~ ^cloudstick-first-setup_([0-9A-Za-z.+~-]+)_arm64[.]deb$ ]] || return 1
  export DESKTOP_VERSION="${BASH_REMATCH[1]}"
  touch opt/cloudstick-image/{fonts-dejavu_2.37-8_all,netsurf-common_3.11-2_all,netsurf-gtk_3.11-2+b1_arm64}.deb
  export UPDATER
  UPDATER=$(awk '$2 ~ /^cloudstick-updater_.*_arm64[.]deb$/ { print $2 }' "$BATS_TEST_DIRNAME/../../release/SHA256SUMS")
  [[ "$UPDATER" =~ ^cloudstick-updater_([0-9A-Za-z.+~-]+)_arm64[.]deb$ ]] || return 1
  export UPDATER_VERSION="${BASH_REMATCH[1]}"
  export PENDING="$ROOT/usr/share/cloudstick-first-update"
  mkdir -m 755 "$PENDING"
  touch "opt/cloudstick-image/$package" "$PENDING/$UPDATER"
  (cd "$PENDING" && sha256sum -- "$UPDATER") >usr/share/cloudstick-first-update.sha256
  (cd opt/cloudstick-image && sha256sum -- fonts-*.deb netsurf-*.deb "$package") >usr/share/cloudstick-image.sha256
  touch "$ROOT/reader"
  sha256sum "$ROOT/reader" >usr/share/cloudstick-updater.sha256
  touch etc/xdg/autostart/cloudstick-first-setup.desktop usr/share/cloudstick-first-setup/image-edition usr/bin/netsurf-gtk
  chmod +x usr/bin/netsurf-gtk
  cat >bin/dpkg <<'MOCK'
#!/bin/sh
set -eu
test "$1" = --no-force-downgrade && test "$2" = -i || exit 1
if test "$3" = "$UPDATER"; then
    test "$#" = 3 && test -e "$ROOT/completed" || exit 1
    phase=updated
else
    test "$#" = 6 || exit 1
    phase="done"
fi
echo "$phase" >>"$ROOT/calls"
test ! -f "$ROOT/fail" || exit 1
touch "$ROOT/$phase"
MOCK
  cat >bin/dpkg-query <<'MOCK'
#!/bin/sh
if test "$3" = cloudstick-updater; then
    test -f "$ROOT/updated" || exit 1
else
    test -f "$ROOT/done" || exit 1
fi
case "$3" in
  cloudstick-updater) echo installed "$UPDATER_VERSION";;
  cloudstick-first-setup) echo installed "$DESKTOP_VERSION";;
  fonts-dejavu) echo installed 2.37-8;;
  netsurf-common) echo installed 3.11-2;;
  netsurf-gtk) echo installed 3.11-2+b1;;
  *) exit 1;;
esac
MOCK
  cat >bin/systemctl <<'MOCK'
#!/bin/sh
case "$*" in
  "--root=/ enable pi-updater-setup.path") touch "$ROOT/watcher";;
  "--root=/ is-enabled --quiet pi-updater-setup.path") test -e "$ROOT/watcher";;
  *) exit 1;;
esac
MOCK
  cat >bin/python3 <<'MOCK'
#!/bin/sh
test "$1" = -ISB && test "$2" = "$ROOT/usr/share/cloudstick-image-updater.py" || exit 1
case "$3" in
  preflight) test ! -e "$PENDING/cloudstick-release.pub" && test ! -e "$PENDING/cloudstick-approval.pub";;
  completion) test -e "$ROOT/completed";;
  configure) test ! -e "$ROOT/wait-boot" || exit 75
    test ! -e "$ROOT/unavailable" && touch "$ROOT/configured";;
  check) test -e "$ROOT/configured";;
  *) exit 1;;
esac
MOCK
  printf '#!/bin/sh\nexit 0\n' >bin/sync
  chmod +x bin/*
}

@test "image install succeeds after one interrupted attempt" {
  touch fail
  run sh prepare
  [ "$status" -ne 0 ]
  [ -d opt/cloudstick-image/attempted ]
  rm fail
  sh prepare
  [ "$(wc -l <calls)" = 2 ]
  [ ! -e opt/cloudstick-image ]
}

@test "image setup stops after two failures and retains staging" {
  touch fail
  for _ in 1 2 3; do
    run sh prepare
    [ "$status" -ne 0 ]
  done
  [ "$(wc -l <calls)" = 2 ]
  [ -d opt/cloudstick-image/retry ]
}

@test "damaged package blocks installation" {
  echo changed >opt/cloudstick-image/netsurf-common_3.11-2_all.deb
  run sh prepare
  [ "$status" -ne 0 ]
  [ ! -e calls ]
  [ -d opt/cloudstick-image ]
}

@test "cleanup resumes even with both claims and a missing archive" {
  touch "done" watcher
  mkdir opt/cloudstick-image/{attempted,retry}
  rm opt/cloudstick-image/netsurf-common_3.11-2_all.deb
  sh prepare
  [ ! -e calls ]
  [ ! -e opt/cloudstick-image ]
}

@test "unknown files survive cleanup and keep card preparation blocked" {
  touch opt/cloudstick-image/unexpected
  run sh prepare
  [ "$status" -ne 0 ]
  [ -e opt/cloudstick-image/unexpected ]
}


@test "desktop registration keeps updater out of the card check until completion" {
  sh prepare
  [ -f watcher ]
  [ ! -e updated ]
  run sh prepare updater
  [ "$status" -ne 0 ]
  [ ! -e "$PENDING/attempted" ]
  [ -f "$PENDING/$UPDATER" ]
  touch completed
  sh prepare updater
  [ -f configured ]
  [ ! -e "$PENDING" ]
  [ "$(wc -l <calls)" = 2 ]
}

@test "updater installation stops after two failures" {
  touch fail completed
  for _ in 1 2 3; do
    run sh prepare updater
    [ "$status" -ne 0 ]
  done
  [ "$(wc -l <calls)" = 2 ]
  [ -d "$PENDING/retry" ]
}

@test "updater cleanup resumes after successful registration" {
  touch completed configured updated
  mkdir "$PENDING"/{attempted,retry}
  rm "$PENDING/$UPDATER"
  sh prepare updater
  [ ! -e calls ]
  [ ! -e "$PENDING" ]
}

@test "missing updater or checksum blocks updater installation" {
  touch completed
  sed -i '/cloudstick-updater/d' usr/share/cloudstick-first-update.sha256
  run sh prepare updater
  [ "$status" -ne 0 ]
  [ ! -e calls ]
  [ -f "$PENDING/$UPDATER" ]
}

@test "changed updater stops before package installation" {
  touch completed
  echo damaged >"$PENDING/$UPDATER"
  run sh prepare updater
  [ "$status" -ne 0 ]
  [ ! -e calls ]
}

@test "mixed public key staging stops before package installation" {
  touch "$PENDING/cloudstick-release.pub"
  run sh prepare
  [ "$status" -ne 0 ]
  [ ! -e calls ]
}

@test "mixed approval staging stops before installing the updater" {
  touch completed
  touch "$PENDING/cloudstick-approval.pub"
  run sh prepare updater
  [ "$status" -ne 0 ]
  [ ! -e calls ]
  [ -f "$PENDING/$UPDATER" ]
}

@test "resume partial updater setup without reinstalling the desktop" {
  touch completed unavailable
  run sh prepare updater
  [ "$status" -ne 0 ]
  [ -f updated ]
  [ -f "$PENDING/$UPDATER" ]
  rm unavailable
  sh prepare updater
  [ -f configured ]
  [ "$(wc -l <calls)" = 1 ]
  [ ! -e "$PENDING" ]
}

@test "a changed installed updater blocks recovery registration and cleanup" {
  touch completed
  echo wrong >reader
  run sh prepare updater
  [ "$status" -ne 0 ]
  [ -f updated ]
  [ ! -e configured ]
  [ -f "$PENDING/$UPDATER" ]
}


@test "automatic startup completes deferred verification without reinstalling" {
  touch completed wait-boot
  sh prepare updater
  [ -d "$PENDING/attempted" ]
  [ -f "$PENDING/$UPDATER" ]
  [ ! -e configured ]
  rm wait-boot
  sh prepare updater
  [ -f configured ]
  [ ! -e "$PENDING" ]
  [ "$(wc -l <calls)" = 1 ]
}

@test "a second pending result stops and retains both claims" {
  touch completed wait-boot
  sh prepare updater
  run sh prepare updater
  [ "$status" -eq 75 ]
  [ -d "$PENDING/retry" ]
  [ ! -e configured ]
  run sh prepare updater
  [ "$status" -eq 1 ]
  [ "$(wc -l <calls)" = 1 ]
}

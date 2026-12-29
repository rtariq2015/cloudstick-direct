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
  touch "opt/cloudstick-image/$package"
  (cd opt/cloudstick-image && sha256sum -- *.deb) >usr/share/cloudstick-image.sha256
  touch etc/xdg/autostart/cloudstick-first-setup.desktop usr/share/cloudstick-first-setup/image-edition usr/bin/netsurf-gtk
  chmod +x usr/bin/netsurf-gtk
  cat >bin/dpkg <<'MOCK'
#!/bin/sh
echo install >>"$ROOT/calls"
test ! -f "$ROOT/fail" || exit 1
touch "$ROOT/done"
MOCK
  cat >bin/dpkg-query <<'MOCK'
#!/bin/sh
test -f "$ROOT/done" || exit 1
case "$3" in
  cloudstick-first-setup) echo installed "$DESKTOP_VERSION";;
  fonts-dejavu) echo installed 2.37-8;;
  netsurf-common) echo installed 3.11-2;;
  netsurf-gtk) echo installed 3.11-2+b1;;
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
  touch "done"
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

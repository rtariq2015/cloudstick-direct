#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."

WORK="$(mktemp -d)"
trap 'rm -rf -- "$WORK"' EXIT

IMAGE="$WORK/boot-test.img"

truncate -s 64M "$IMAGE"
mkfs.fat -F 32 -n CSTEST "$IMAGE"

printf 'arm_64bit=1\n' > "$WORK/config.txt"

mcopy -i "$IMAGE" "$WORK/config.txt" ::config.txt

python3 -B - "$WORK" <<'PY'
import sys
from pathlib import Path

sys.path.insert(0, "installer/setup")

from boot_config import configure_text

root = Path(sys.argv[1])

original = (root / "config.txt").read_text()

(root / "updated.txt").write_text(
    configure_text(original)["proposed"]
)
PY

mcopy -i "$IMAGE" ::config.txt "$WORK/original.txt"

mcopy -i "$IMAGE" "$WORK/original.txt" ::config.bak

mcopy -o -i "$IMAGE" "$WORK/updated.txt" ::config.txt

mcopy -i "$IMAGE" ::config.txt "$WORK/readback.txt"

mcopy -i "$IMAGE" ::config.bak "$WORK/backup-readback.txt"

cmp "$WORK/updated.txt" "$WORK/readback.txt"

echo "PASS: Updated FAT32 configuration verified"

cmp "$WORK/original.txt" "$WORK/backup-readback.txt"

echo "PASS: Original FAT32 backup verified"

fsck.fat -n "$IMAGE"

echo "SUCCESS: FAT32 integration test"

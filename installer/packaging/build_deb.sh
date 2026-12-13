#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
VERSION="$(python3 -I -B installer/packaging/verify_deb.py --print-version)"
OUTPUT=""
while (( $# )); do
    case "$1" in
        --version|--output)
            if (( $# < 2 )); then echo "Missing option value" >&2; exit 2; fi
            case "$1" in
                --version) VERSION="$2" ;;
                --output) OUTPUT="$2" ;;
            esac
            shift 2 ;;
        *) echo "Use --output FILE and --version VERSION" >&2; exit 2 ;;
    esac
done
if [[ ! "$VERSION" =~ ^[0-9][0-9A-Za-z.+~:-]{0,79}$ ]]; then
    echo "Invalid bounded Debian version" >&2; exit 2
fi
dpkg --validate-version "$VERSION"
OUTPUT="${OUTPUT:-${HOME}/CloudStick-Builds/cloudstick-installer_${VERSION}_all.deb}"
if [[ -e "$OUTPUT" || -L "$OUTPUT" ]]; then
    echo "Refusing to overwrite existing output" >&2; exit 2
fi
mkdir -p -- "$(dirname -- "$OUTPUT")"
WORK="$(mktemp -d)"
CANDIDATE="$(mktemp "$(dirname -- "$OUTPUT")/.cloudstick-build-XXXXXX")"
trap 'rm -rf -- "$WORK"; rm -f -- "$CANDIDATE"' EXIT
python3 -I -B installer/install.py verify
python3 -I -B installer/packaging/verify_deb.py --stage "$WORK/package" --version "$VERSION"
dpkg-deb --root-owner-group -Zxz --build "$WORK/package" "$CANDIDATE"
# Atomic no-clobber publication, including concurrent builders of the same name.
ln -T -- "$CANDIDATE" "$OUTPUT"
sha256sum -- "$OUTPUT"
echo "SUCCESS: Candidate built; no package installed: $OUTPUT"

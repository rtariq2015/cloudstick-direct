"""Offline QA only. Compare the prepared product with the extracted installer."""
import sys
from pathlib import Path


def inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Product directory missing or invalid')
    files = set()
    for entry in root.iterdir():
        if entry.is_symlink():
            raise ValueError('Unexpected product link')
        if entry.is_dir():
            files.update(entry.name / child for child in inventory(entry))
        elif entry.is_file():
            files.add(Path(entry.name))
        else:
            raise ValueError('Unsupported product entry')
    return files


def verify_product(source, extracted):
    expected = inventory(source)
    actual = inventory(extracted)
    if not expected:
        raise ValueError('No product files found')
    missing = len(expected - actual)
    extra = len(actual - expected)
    changed = sum((source / p).read_bytes() != (extracted / p).read_bytes()
                  for p in expected & actual)
    if missing or extra or changed:
        raise ValueError(f'Product mismatch. Missing {missing}, changed {changed}, extra {extra}.')
    return len(expected)


if __name__ == '__main__':
    try:
        count = verify_product(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError, IndexError) as exc:
        raise SystemExit(f'Product verification failed. {exc}') from None
    print(f'Verified {count} product files')

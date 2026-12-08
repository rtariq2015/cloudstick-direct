# Retired components

## December 8, 2026 source cleanup

Removed from the maintained installer:

- backup_manager.py
- compressed_recovery.py
- Unused legacy backup_cycle() helper

The original source remains available at Git commit
3cfdd2927df237a69cce338cb99e3efdfa8eb29b.

The retired compressed-image tools may still be needed
to verify or reconstruct historical backups. Retrieve
the original versions for approved recovery operations.

Native Filen provides independent automatic cloud file
backup. It is not a replacement for system-image recovery.

Historical provenance and deployed inventory records
remain preserved.

The reduced 47-file installer passed integrity checks
and all 190 application regression tests.

No production Raspberry Pi changes were made.

# CloudStick Direct — Consolidated Baseline

Date: December 8, 2026

## Current deployed architecture

- Raspberry Pi Zero 2 W
- USB mass storage
- Existing read-only USB refresh
- CloudStick website
- Tailscale Funnel
- Storage Manager
- Guardian and clock recovery
- Independent native Filen automatic backup

## Automatic backup

- Filen CLI 0.3.1 ARM64
- Native Local Backup mode
- 60-second debounce
- Five-minute periodic scan
- Persistent native synchronization database
- Independent systemd service
- Automatic startup enabled
- Website-independent operation

## Manual cleanup completed

- Archived 17 historical development scripts.
- Archived four previous installation packages.
- Archived 11 previous website versions.
- Preserved approximately 36 MiB of historical files.
- Removed Rclone, recovering 60 MB.
- Preserved existing recovery checkpoints.
- Preserved Filen authentication and synchronization state.
- Active website source checksum remained unchanged.

## Verification

- Zero failed systemd units at inspection.
- Website, Filen, USB gadget and Tailscale active.
- Read-only USB mount verified.
- Filen reported zero service restarts.
- Laptop USB test file detected by Raspberry Pi.
- Automatic Filen upload confirmed.
- Cloud file contents visually verified.
- No sustained memory pressure observed.

## Remaining qualification

- Post-cleanup website download verification.
- Actual scanner transfers.
- Larger-file backup performance.
- Reboot and mount-loss recovery.
- Complete deployed-source reconciliation.
- Reproducible installer.

## Development policy

Native Filen is the selected automatic cloud backup solution.
Experimental manual Filen and Rclone implementations remain
preserved on the historical development branch.

The Filen service definition under docs/reference is a
documentation reference, not an automatically installed component.

No production changes or deployment are authorized by this document.

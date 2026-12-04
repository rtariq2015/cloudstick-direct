# CloudStick Direct

**A standard USB drive with a lightweight, browser-accessible file library.**

![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%20Zero%202%20W-c51a4a) ![Status](https://img.shields.io/badge/status-integration%20testing-orange)

**Project checkpoint: December 4, 2026.** A working prototype is deployed on the owner's Pi. This repository documents the project status; it is not yet a complete reproducible distribution or a commercially qualified release.

## Current features and evidence

| Component | Status |
|---|---|
| USB mass storage | 16 GiB FAT32 backing image; physical expansion and normal reboot verified |
| Responsive web interface | V8.2-derived interface deployed, including display preferences, search and file browsing |
| Remote access | Tailscale Funnel replaces ngrok and Zrok; public HTTPS authentication and normal reboot recovery tested |
| Browser access | Synthetic protected page tested on cellular with and without a Tailscale client |
| Authentication | Salted PBKDF2 password hash, bounded failed-login attempts and short-lived verified-credential cache; local and public HTTP 401/200 checks passed |
| Downloads | Individual synthetic file and two-file ZIP verified locally against original bytes/SHA-256 |
| Local maintenance | Separate local interface; authenticated remote maintenance POST rejected |
| Clock recovery | Automatic HTTPS fallback checked against two sources; reboot correction verified |
| Guardian | Simplified local health and Funnel configuration monitoring; not an independent end-to-end public reachability probe |
| Wi-Fi management | Saved-network reconnect tested; broader automatic internet-aware failover qualification pending |
| Storage Manager | Read-only capacity and backup inventory; operational controls pending |
| Compressed backup and restoration | Disposable FAT32 end-to-end tests passed, including contents, directories, DOS attributes, modification timestamps and volume identity |
| Maintenance coordination | Lock admission, service snapshots, transaction-state rules and controlled cancellation tested |
| Integrated backup executor V1 | Package prepared; eight automated fixture/simulation tests reported passed; Pi installation and physical execution pending |

## Architecture

```mermaid
flowchart LR
    H[USB host] --> G[USB mass-storage gadget]
    G --> I[16 GiB FAT32 image]
    I --> R[Read-only filesystem view]
    R --> W[Python file interface and authentication]
    W --> T[Tailscale Funnel HTTPS]
    T --> B[Browser]
    M[Local authorized maintenance] --> G
    M --> W
    M -. Planned offline backup .-> A[Verified compressed archive]
    I -. Offline source .-> A
```

The host writes to the virtual USB; browser access is read-only for files. **A simultaneous read-only mount is not a consistent snapshot while the host writes.** Production consistency during concurrent writes remains an important unresolved review area.

## Simplification and resource use

- Removed the separate ngrok and Zrok agents, their obsolete configurations and temporary tunnel test server.
- Consolidated remote connectivity into the existing Tailscale service; retained automatic Wi-Fi management, clock recovery and simplified Guardian.
- Archived 57 historical source versions and seven legacy development scripts; retained recovery images and required storage dependencies.
- Removed the unused rclone graphical application; retained the rclone CLI for optional future backup work, not an active uploader.
- Retained the Raspberry Pi desktop. Storage operations and maintenance are intended to run on demand rather than as permanent daemons.
- Observed available RAM readings of 177 MiB with ngrok and 195 MiB after Funnel migration/reboot (415 MiB usable RAM). Workloads differed; these are not controlled benchmarks or a guaranteed memory saving.

## Storage and recovery

The deployed image remains 16 GiB. Approximately 126 MiB was used in the last reported filesystem reading, with approximately 19.59 GiB of physical space available. Three distinct historical 4 GiB images are retained. One previously verified exact duplicate was removed.

The new compressed file-level backup format records file contents, SHA-256 checksums, directory structure, modification times, FAT attributes, capacity and volume identity. It is stored outside the virtual USB on physical storage. A local backup does not protect against failure of the same microSD card; an independent authorized backup destination is still needed.

Disposable 128 MiB FAT32 backup/restore tests passed, including invalid archive/checksum rejection, and controlled cancellation without publishing a verified archive. Atomic image switching and recovery layout tests passed. A one-time physical expansion from 4 GiB to 16 GiB was completed and reboot tested; generic production resizing and restoration remain disabled. Full-image backup needs additional capacity under the current reserve policy.

## Next milestones

- [ ] Install the consolidated backup integration V1 on the Pi and run its readiness checks.
- [ ] Qualify a locally authorized offline backup, service restoration and interrupted-operation recovery with synthetic data.
- [ ] Qualify generic production restoration and capacity changes; preserve the current 16 GiB configuration by default.
- [ ] Complete local storage-management controls and backup verification/export.
- [ ] Synchronize sanitized source and automated tests into the repository, with independent review.
- [ ] Verify reproducible installation, rollback, resource use and long-duration reliability.
- [ ] Complete security review, workplace authorization and appropriate deployment qualification.

Track storage work in [issue #1](../../issues/1).

## Safety and privacy

This is a development prototype, not a certified medical-data service. Obtain equipment, data-access and network authorization before deployment. Use synthetic data for qualification. Do not commit credentials, authentication hashes, tunnel tokens, live endpoint names, USB images, real reports, or personal data. Public password protection alone does not establish compliance or production security. Privileged storage operations require local authorization and safe host disconnection.

Contributions are welcome in filesystem consistency, crash recovery, authentication, resource usage, reproducible installation and accessible UI. Submit focused changes with test evidence; do not test experimental code on clinical equipment.

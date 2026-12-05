# Project status and technical notes

[Back to the beginner-friendly homepage](../README.md)

Last updated: December 5, 2026.

Milestone 0 update: sanitized source is recovered under `installer/` with offline
activation reference under `reference/`. [Baseline](BASELINE.md) records provenance
and component classifications. Original four test groups now reproduce 27 passes
and one skipped privileged fixture locally; additional consolidation regressions
are described in [TESTING.md](TESTING.md). Independent reviews of baseline `a4ff665`
are complete and draft PR #2 is published. Later read-only recovery confirms 43
selected original payload hashes and five rollback references, with six current
source paths still inaccessible. Full equivalence and acceptance remain blocked.
No live change or hardware test was performed. The device descriptions and
measurements below are retained historical evidence.

Correction attempt 2 resolves review 1's provenance timestamp and capability-warning
findings. All local groups reran with 35 passes and one privileged skip, including
the new provenance check; [independent review 2 accepted that provisional snapshot](REVIEW.md).
The current deployed-evidence update has a separate bounded review before publication.
Known inherited deployment blockers remain unchanged and explicitly documented.

## Current device

The developer's Raspberry Pi Zero 2 W runs a 16 GiB FAT32 USB gadget, a read-only Python file website, Tailscale Funnel, Guardian, clock recovery, Wi-Fi management and local maintenance controls. The desktop is retained. Concurrent access to a writable FAT image is not a guaranteed consistent snapshot.

## Historical handoff evidence and limitations

| Component | Evidence |
|---|---|
| USB storage | Physical expansion from 4 to 16 GiB and reboot tested |
| Remote website | Protected HTTP access and cellular browser access tested |
| Downloads | Synthetic individual and bulk ZIP contents verified |
| Networking | ngrok and Zrok removed; Funnel reboot recovery tested |
| Clock | HTTPS fallback and reboot correction tested |
| Guardian | Periodic local health and configuration checks; not independent end-to-end monitoring |
| Backup executor | Installed; eight fixture tests passed on Pi; actual current USB backup blocked by SSH safety gate |
| Restoration candidate | Installed; six simulated tests passed on Pi; real 16 GiB reconstruction pending |
| Historical recovery | Three 4 GiB images compressed losslessly to approximately 208.49 MiB total; original hashes matched; one full reconstruction passed |
| Storage cleanup | 12 GiB reclaimed; last reported available space 30.76 GiB; original live image preserved |
| Backup inventory | Catalog, publisher, five-minute timer and website API installed; browser display qualification pending |
| Memory | 415 MiB RAM, 1,054 MiB configured swap (ZRAM and disk-backed overflow); last reported 187 MiB available RAM |
| Installer | Private baseline staged successfully; eight simulated fresh provisioning tests passed; real fresh hardware installation pending |
| Atomic activation | Disposable-file recovery rehearsal passed; live activation disabled |
| Desktop mode | Desktop retained; complete mode transition not requalified |
| Public source | Publication pending privacy and dependency review |

## Remaining work

- [x] Publish a sanitized provisional application/installer baseline in draft PR #2.
- [ ] Complete authoritative source reconciliation: 43 current payload hashes match selected exports; six files remain inaccessible.
- [ ] Resolve confirmed review findings through a separately bounded fix scope; Pullfrog's approval check remains failed.
- [ ] Complete coordinated live image activation and interrupted-operation recovery.
- [ ] Physically qualify backup and 16 GiB restoration with safe host disconnection and local console access.
- [ ] Qualify fresh installation, boot configuration, dependency setup and commissioning.
- [ ] Review concurrent filesystem consistency, security and authorized deployment.

## Safety

A local backup on the same microSD card is not an independent disaster-recovery copy. Do not bypass local maintenance gates. Use synthetic data in testing, and obtain appropriate authorization before workplace use. No actual device addresses, credentials or reports belong in this repository.

Multi-device support and other enhancements are deferred until the original single-device system is complete.

## Current read-only source reconciliation

[Deployed evidence](DEPLOYED-BASELINE.md) distinguishes current runtime configuration
from fresh-installer defaults. The current UI runs, maintenance socket listens, and
refresh/Guardian/clock/backup-status timers are enabled/listed. The image's metadata
reports 16 GiB, its mounted view is VFAT read-only, and Funnel configuration targets
protected loopback port 8091. No stored files/images/authentication data were opened,
no authenticated browser/USB test was run, and the device was unchanged.

The latest deployed website/Guardian bytes exactly match Final Update exports.
All 43 readable payload files match selected original source hashes; five rollback
references were recovered privately. Six inaccessible paths prevent full equivalence.
The selected package query found no `mtools` package; dependency qualification remains.
Existing isolated tests report 35 passes/one privileged skip, with an additional
Pullfrog-reported reproduction. Independent reviews are complete for baseline
`a4ff665`; [outstanding findings](REVIEW.md) and physical qualification remain.

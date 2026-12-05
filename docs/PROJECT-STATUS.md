# Project status and technical notes

[Back to the beginner-friendly homepage](../README.md)

Last updated: December 5, 2026.

## Current device

The developer's Raspberry Pi Zero 2 W runs a 16 GiB FAT32 USB gadget, a read-only Python file website, Tailscale Funnel, Guardian, clock recovery, Wi-Fi management and local maintenance controls. The desktop is retained. Concurrent access to a writable FAT image is not a guaranteed consistent snapshot.

## Evidence and limitations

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

- [ ] Sanitize application source and installer before public publication.
- [ ] Complete coordinated live image activation and interrupted-operation recovery.
- [ ] Physically qualify backup and 16 GiB restoration with safe host disconnection and local console access.
- [ ] Qualify fresh installation, boot configuration, dependency setup and commissioning.
- [ ] Review concurrent filesystem consistency, security and authorized deployment.

## Safety

A local backup on the same microSD card is not an independent disaster-recovery copy. Do not bypass local maintenance gates. Use synthetic data in testing, and obtain appropriate authorization before workplace use. No actual device addresses, credentials or reports belong in this repository.

Multi-device support and other enhancements are deferred until the original single-device system is complete.

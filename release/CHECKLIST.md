# Preparing the first CloudStick Direct release

[Home](../README.md) · [Build inventory](README.md) · [Setup guide](../docs/START-HERE.md) · [Updates](../docs/UPDATING.md)

**Current setup candidates** · Pi apps dev19, updater dev20.6 and Link dev20.10. The [existing-card release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10) stays in place. The dated sections below are evidence for earlier versions.

## Physical test preparation

- [x] Verify GitHub's public authority and installed update tool on an existing Pi. Record the public app and recovery hashes separately.
- [x] Keep private USB permissions, pairings, backup accounts and test fixtures out of the two distribution files.
- [ ] Use only an approved **spare** card to check the final image. Verify first boot, accounts, USB, a sample backup and download, the website login and startup after restart. Preserve the working card.
- [ ] On a clean supported laptop, test the exact Link installer, initial pairing and status check. Test an upgrade separately. A clean installation does not enroll a drive automatically.
- [ ] Review redistribution permissions, the exact release commit, setup file hashes and restore procedure. Verify each staged download before requesting publication.
- [ ] Keep the latest Pi update endpoint on the signed plan when publishing setup downloads. Confirm the updater can still verify it.

## Historical offline dev20.5 checks

- [x] Validate both key files on new and existing virtual cards. Refuse an incomplete pair before package download.
- [x] Check recovery, a higher revision and another restart on both cards. Preserve local data and services.
- [x] Check the first automatic listing with 128 sample backups per card. Verify that a forced failure keeps the last list intact.
- [ ] Qualify the release identities, rebuild and recheck the exact production files. Recheck USB setup under load on a spare device.

See the [virtual test procedure](../device/cloudstick-os/image/virtual-pi/README.md#public-key-setup-and-backup-listing-with-dev205) and [test limits](../docs/KNOWN-ISSUES.md).

## Private in-place test

- [x] Compare the single step with the tested dev18 to dev19 path. Verify both sets of tools and the exact [recovery packages](../docs/KNOWN-ISSUES.md#dev204-private-preparation).
- [x] Verify both signatures, the file list and the finished private file in the packaged updater and Link.
- [x] Check the actual test device, recovery files and private verification keys. Verify the [supervised in-place installation](../docs/KNOWN-ISSUES.md#revision-9-installation) and the [same five samples through Filen and the public website](../docs/KNOWN-ISSUES.md#revision-9-backup-and-website).
- [ ] Qualify the public signing identities and recoverable key backups separately. Never promote the private update to the public channel.

## Local dev20.4 updater checks

- [x] Verify [recovery retries](../device/cloudstick-os/image/virtual-pi/README.md#recovery-retries-with-dev204) on both virtual Pi histories and the laptop.
- [x] Complete the [independent review](../docs/KNOWN-ISSUES.md#dev204-independent-review) of the dev20.4 updater and unchanged Link dev20.2.

## Local dev20.3 updater checks

- [x] Run the [rollback and cleanup tests](../device/cloudstick-os/image/virtual-pi/README.md#rollback-and-cleanup-with-dev203) on the laptop and both virtual cards.
- [x] Independently reviewed Pi updater dev20.3 with unchanged Link dev20.2.
- [x] Address [R203-1](../docs/KNOWN-ISSUES.md#dev204-recovery-retries) in dev20.4 local tests.

## Local dev20.2 checks

- [x] Use the packaged laptop app and test signatures to check missing replies, blocked transfers and a separately approved continuation.
- [x] Run the [pause and recovery checks](../device/cloudstick-os/image/virtual-pi/README.md#interrupted-updates-with-dev202) on both disposable cards.
- [x] Independently reviewed the dev20.2 package snapshot. See the [two findings](../docs/KNOWN-ISSUES.md#dev202-independent-review).
- [x] Address R202-1 and R202-2 in the [dev20.3 local tests](../docs/KNOWN-ISSUES.md#dev203-rollback-and-cleanup).

## Local dev20.1 checks

- [x] Confirm the [removal and result checks](../device/cloudstick-os/image/virtual-pi/README.md#recovery-and-result-checks-for-dev201) on both disposable cards and the packaged laptop app.
- [x] Reviewed dev20.1 independently. The [three findings](../docs/KNOWN-ISSUES.md#dev201-installation-results) led to dev20.2.

## Earlier local reusable tool checks

- [x] Verify the same Link and Pi updater across two app releases and both starting histories, including rollback, replays and restart. See [the virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#reusable-tool-trials).
- [x] Force a real unpack conflict on disposable copies of both histories, check recovery and retry replacement.
- [ ] Independently verify the release candidate on a supported device. The synthetic successor is only a test fixture.

## Local dev19 checks

- [x] Match all five packages to the current inventory. Verify the same dev18 recovery and dev19 replacement packages for [both starting cards](../device/cloudstick-os/image/virtual-pi/README.md#upgrade-and-rollback-from-both-dev18-histories).
- [x] Use offline lab signatures to test recovery after activation, refusal of the failed revision, installation of a later revision and restart. Preserve each drive, its original settings and previous recovery data. Check the local website password prompt and Guardian timer.

## Historical checks for dev18 and the dev18.1 tools

- [x] Rebuild the five dev18 and dev18.1 packages and compare them with the [previous build inventory](https://github.com/rtariq2015/cloudstick-direct/blob/c9a51cffd60985041ace9c859f2bbefc3cac440f/release/SHA256SUMS).
- [x] Check the signed upgrade, rollback and restart on a virtual Pi. Verify that a loaded USB drive blocks installation.
- [x] Verify a supervised in-place update on one existing Pi after safe eject with the USB cable attached. Verify five Filen downloads and five separate website downloads. [Test scope](README.md#results-on-one-existing-pi).
- [x] On a [disposable virtual Pi](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater), check automatic updater installation, uninterrupted SSH, completion on normal startup, the publisher key and rejection of an altered update. One clean virtual card passed preparation, setup and two normal starts with the final files in place from the beginning. The older signed offer stopped before download or installation.

## Candidate files for review

| File | Purpose |
| --- | --- |
| CloudStick-OS-42.16-Zero2W.img.xz | Compressed image for a blank Raspberry Pi Zero 2 W card |
| CloudStick-Link-dev20.10_all.deb | Debian-based Linux laptop installer |

Link the [illustrated guide](../docs/CloudStick-Guide.pdf) directly. Put the two download checksums in the release notes and retain the [five package hashes](SHA256SUMS) for builders. Do not upload a laptop's private permission package.

## What still needs to happen

Complete [physical qualification and release review](#physical-test-preparation). A setup-only draft must stay unpublished until approved.

## Keep download names separate from build names

CloudStick Link is a renamed copy of its verified build. The image contains the first-boot packages and a fresh operating system. Keep the older update and recovery packages available to the updater at their signed URLs. GitHub also provides source archives for developers.

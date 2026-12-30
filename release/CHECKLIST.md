# Preparing the first CloudStick Direct release

[Home](../README.md) · [Build inventory](README.md) · [Setup guide](../docs/START-HERE.md) · [Updates](../docs/UPDATING.md)

**Preview 42.16 with Pi updater dev20.4 and Link dev20.2** is a release candidate. The existing-card test used dev19 Pi apps. Keep this draft unpublished and retain recovery files separately. See the [illustrated guide](../docs/CloudStick-Guide.pdf).

- [x] Independently review the reusable format, both verification roles and recovery in this local candidate.
- [ ] Check initial tool delivery and trust setup separately on supported devices. No lab signing keys or synthetic successor packages belong in the release.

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

| File | Review status |
| --- | --- |
| CloudStick-Guide.pdf | 14 pages covering new installations, existing cards and day-to-day use |
| CloudStick-Link-dev20.2_all.deb | Renamed copy of the verified Linux laptop package. Check the [build hash](SHA256SUMS) against the original name. |
| SHA256SUMS | Checksums for the guide and Link installer only. The separate build inventory covers five packages. |

Keep the new Zero 2 W test image, unsigned update plan, private trial files, recovery copies and credentials out of this draft. The new public update format requires two separate trusted public keys. First boot currently stages only the publisher reference. The second key must be independently provisioned before the Pi can accept this update format. See [preparing an update plan](../device/cloudstick-os/automation/PRIVATE-UPDATES.md#preparing-an-update-plan).

## What still needs to happen

- [ ] **New Pi.** Qualify the final Zero 2 W image, including both approved public verification keys and both recovery services. Exclude personal accounts, private keys, saved pairing, backups and device data. Follow the guide on a spare card through first boot, accounts, USB, backup, website and restart. Never distribute a copy of a working card.
- [ ] **Existing Pi.** Approve the public verification key and release signing process. Document supported starting cards, how to install both tools, the verified recovery path and how users confirm the key. Test the actual signed public update and recovery. Never distribute a private trial or its recovery files.
- [ ] **Online updates.** Repeat the local update and recovery checks with the final release signature. Verify that a configured Pi finds the correct signed release information and files through the intended GitHub channel. Keep any unqualified preview out of the stable channel.
- [ ] **Laptop.** Check the final Link download on a clean supported Linux laptop. Follow pairing, status, installation and recovery instructions with the exact companion software.
- [ ] **Downloads.** Match the release to the approved commit. Include the tested card image, signed update and required public updater files, laptop installer, illustrated guide and checksums for the actual download names. Download the draft files and verify them again. A checksum detects a changed file. It does not replace signature verification.
- [ ] **Publication.** Resolve blocking review findings, obtain approval for the merge and release, then publish and recheck the links from a signed-out browser. Update the availability notices only when the named downloads work.

## Keep download names separate from build names

The earlier draft used **CloudStick-Link-dev18.1_all.deb**, a renamed copy of its Link package, and **CloudStick-Guide.pdf**, the illustrated preview guide. Its attached **SHA256SUMS** covers those two download names only. Keep those files with the dev18 draft. The [build inventory](SHA256SUMS) covers all five current build outputs. Generate checksums for the actual user downloads separately and verify the downloaded copies. GitHub may also show automatic source archives.

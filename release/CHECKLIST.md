# Preparing the first CloudStick Direct release

[Home](../README.md) · [Build inventory](README.md) · [Setup guide](../docs/START-HERE.md) · [Updates](../docs/UPDATING.md)

**Preview 42.16 dev18 with dev18.1 tools** is the working reference. Keep the draft unpublished while the items below are open. Older previews remain available for recovery and historical reference. Never mix their packages with this set.

## What has passed

- [x] Rebuild all five packages from the selected source and compare each byte with the tested package. [Build checksums](SHA256SUMS) use the original build names.
- [x] Check the signed upgrade, rollback and restart on a virtual Pi. Verify that a loaded USB drive blocks installation.
- [x] Verify a supervised in-place update on one existing Pi after safe eject with the USB cable attached. Verify five Filen downloads and five separate website downloads. [Test scope](README.md#results-on-one-existing-pi).

## What still needs to happen

- [ ] **New Pi.** Build a clean Zero 2 W image from the reviewed source. Exclude personal accounts, keys, saved pairing, backups and device data. Follow the guide on a spare card through first boot, accounts, USB, backup, website and restart. Never distribute a copy of a working card.
- [ ] **Existing Pi.** Approve the public verification key and release signing process. Document supported starting cards, how to install both tools, the verified recovery path and how users confirm the key. Test the actual signed public update and recovery. Never distribute a private trial or its recovery files.
- [ ] **Online updates.** Verify that a configured Pi finds the correct signed release information and files through the intended GitHub channel. Keep any unqualified preview out of the stable channel.
- [ ] **Laptop.** Check the final Link download on a clean supported Linux laptop. Follow pairing, status, installation and recovery instructions with the exact companion software.
- [ ] **Downloads.** Match the release to the approved commit. Include the tested card image, signed update and required public updater files, laptop installer, illustrated guide and checksums for the actual download names. Download the draft files and verify them again. A checksum detects a changed file. It does not replace signature verification.
- [ ] **Publication.** Resolve blocking review findings, obtain approval for the merge and release, then publish and recheck the links from a signed-out browser. Update the availability notices only when the named downloads work.

## What belongs in this draft

The laptop package **CloudStick-Link-dev18.1_all.deb** is a renamed, byte-identical copy of the Link package in the build inventory. **CloudStick-Guide.pdf** is the illustrated preview guide. The attached **SHA256SUMS** lists those two download names only. The five-package [build inventory](SHA256SUMS) is for reproducing the build. GitHub may additionally show source archives for developers.

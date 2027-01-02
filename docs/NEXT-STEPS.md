# Next steps and priorities

## CloudStick dev24 and Link dev20.17 offline kit · 2027-01-02T12:28:06Z

Check the current branch with Greptile after owner sign-in and repository access. Review the results before considering a separate physical test on a spare card. Keep the SD image and unsigned test files local.

## Shared Guardian reporting and consolidation review · 2027-01-02T11:40:47Z

Package the reporting changes together under a new test version. Test installation, upgrade and rollback on the virtual Pi and verify paired Link with both versions before physical testing. Keep critical recovery actions independent. See [consolidation priorities](SERVICE-RECOVERY.md#what-to-combine-first).

## Guardian reporting and service recovery review · 2027-01-02T05:13:34Z

Test per-check results and freshness on a disposable Pi with reporting interrupted, then verify first boot and reboot with automatic installs off. See [recommended order](SERVICE-RECOVERY.md#recommended-order).

Suggested request — “Fix Guardian result and freshness reporting locally and test it on the virtual Pi and Link before deployment.”

## Guardian reporting restored · 2027-01-02T05:04:12Z

On the next disposable image, check that Guardian reporting starts after setup and after a normal reboot with automatic updates still off.

Suggested request — “Test Guardian reporting on a fresh virtual Pi image and after a reboot.”

## Guardian verification · 2027-01-02T02:18:49Z

Finish signing in through the existing supervised laptop terminal. Verify two scheduled readings and a completed Guardian result in Link. Do not launch another login.

Suggested request — “I signed in through the existing Guardian terminal. Check the result.”

## Guardian status reporting · 2027-01-02T00:21:39Z

Use the existing pending decision for one supervised login to verify two timed readings and a completed Guardian result in Link.

Suggested request — “Approve one replacement login and verify after Guardian finishes.”

## CloudStick Link dev20.16 · laptop and Check Pi · 2027-01-01T23:49:58Z

Keep dev23 installed. Check the status collection timer and Guardian’s last result with a separately approved read-only check before changing settings.

Suggested request — “Check why Guardian has no recent report on the Pi. Leave settings unchanged.”

## Link dev20.16 · manual sign-in · 2027-01-01T23:15:52Z

If approved, install Link dev20.16 on the laptop with dev20.15 available for recovery. Check the paired Pi once under separate login approval.

Suggested request — “Install the tested Link dev20.16 on my laptop and verify the app.”

## Link Updates · verified version check · 2027-01-01T23:03:18Z

Keep dev23 installed. Test the default terminal sign-in with multiple SSH identities offline and improve the explanation when no compatible release exists. Test a future release that supports dev23 before offering it.

Suggested request — “Test Link sign-in and the no-compatible-update message offline. Leave the Pi unchanged.”

## Link Updates · fresh card identity · 2027-01-01T22:55:31Z

Close the Link windows before completing the approved laptop trust change and one supervised version check. Retain the existing verification receipt.

Suggested request — “Link is closed. Continue the approved check once.”

## Dev23 with Link Updates · verified spare and laptop · 2027-01-01T22:04:52Z

Shut down the Pi, start the new card with USB data disconnected and complete Setup. Verify the new card identity before pairing and checking the Pi from Link.

Suggested request — “I finished Setup. Check Link and the Pi versions without installing another release.”

## CloudStick Link Updates · phases 1 and 2 · 2027-01-01T20:48:54Z

Confirm first startup on the spare dev23 card. Then arrange a separately approved check of pairing, installed versions, recovery readiness and the two candidate packages before any physical installation.

Suggested request — “Check the spare Pi and laptop for a supervised Updates test without formatting the SD card or installing anything.” See the [Updates guide and test record](../release/link-updates/README.md).

## Link dev20.14 installed and verified · 2027-01-01T19:24:57Z

Complete first startup of the verified dev23 card. Pair the intended Pi in Link and use Overview → Check now to confirm the verified public address if public sharing is enabled.

Suggested request — “I finished setup on the new card. Help me verify the pairing and website link.”

## Dev23 spare card verified · 2027-01-01T19:04:22Z

Shut down the Pi, disconnect power and set the original card aside. Insert the verified spare. Leave the USB data port empty, connect a display and keyboard, then use separate power for first setup. See [first startup](START-HERE.md#start-the-pi-for-the-first-time).

Suggested request — “I have booted the dev23 card. Help me verify first startup.”

## Dev23 fresh installation preparation · 2027-01-01T18:24:18Z

Check the exact card before confirming the write. Let Imager finish verification, then start the Pi with separate power and the USB data cable disconnected.

Suggested request — “Imager finished verification. Help me check first startup on the new card.”

[Dev23 image and test results](../release/dev23/README.md)

## CloudStick OS dev23 and Link dev20.14 package tests · 2027-01-01T17:51:30Z

Check which desktop and helper are installed on the intended test Pi before selecting an upgrade path. Keep the working card intact. The dev23 image is for a spare card only.

Suggested request — “Check whether my Pi matches the tested starting version for dev23, without installing anything.”

[Build and test results](../release/dev23/README.md)

## Website name and shared address preview · 2027-01-01T15:39:27Z

Package the Pi changes together with the matching Link build and verify fresh setup, upgrade and rollback offline before physical testing.

Suggested request — “Package the website name setting and both address displays, then test fresh setup, upgrade and rollback on the virtual Pi.”

[Website name guide](WEBSITE-NAME.md)

## CloudStick OS dev22.1 fresh installer · 2027-01-01T14:38:58Z

Keep the current installation if it already reached Accounts. For physical validation, identify a spare card and confirm the dev22.1 image checksum before requesting permission to erase that card.

Suggested request — “Check the spare card and prepare a dev22.1 fresh installation test. Wait for my approval before erasing anything.”

[dev22.1 test report](../release/dev22.1/README.md)

## CloudStick installation progress after restart · 2027-01-01T13:54:12Z

Package the revised setup screen under a new version and test that package before any physical rollout. Keep a successful existing installation in place.

Suggested request — “Prepare a new version with the progress fix and test the packaged installer on the virtual Pi. Leave the working Pi and SD cards unchanged.”

[Progress tests](../device/cloudstick-os/image/card/test_setup_gtk.py) · [Test record](PROJECT-STATUS.json)

## Spare card verified for dev22 · 2027-01-01T13:11:55Z

Shut down the Pi and remove power before changing cards. Set the original card aside. Start with the verified spare, screen, keyboard and separate power. Leave the USB data port empty during setup. See [first startup](START-HERE.md#start-the-pi-for-the-first-time).

## CloudStick dev22 and Link dev20.13 combined virtual Pi test · 2027-01-01T13:01:49Z

Identify a spare microSD and verify the dev22 image hash. Obtain specific erase approval before writing anything. Test the exact image on a separately identified spare card and verify Link with that Pi. Verify a real release separately before distribution.

Suggested request — “Identify my spare card for a dev22 test and check the image. Leave the working Pi and both cards unchanged.”

[Combined virtual Pi report](../release/dev22/README.md).

## CloudStick To Go and Link reliability and speed review · 2027-01-01T12:18:27Z

Assemble the changes under a new candidate version and test a fresh install, upgrade and rollback together on the virtual Pi before seeking approval for a spare-card test. The [refinement report](SYSTEM-REFINEMENT.md) includes the proposed multi-device roadmap. Low-risk local refinement, tests and planning were approved. Hardware, publication and major account or device changes require separate decisions.

## Automatic Wi-Fi recovery and clock checks after setup · 2027-01-01T11:48:28Z

Keep the image private until a separately approved spare-card test verifies both timers and a fresh clock report on real hardware. Existing installations can keep their settings. See [timer controls](../device/cloudstick-os/recovery/README.md#wi-fi-disconnects-and-restart-pi-in-link).

## Wi-Fi restart readiness and clock diagnostics · 2027-01-01T11:23:58Z

Consider starting and verifying the clock timer after a successful installation and checking normal time sync directly before the fallback. Preserve an explicit opt-out. See [verification limits](PROJECT-STATUS.json).

## CloudStick Link dev20.12 laptop verification · 2027-01-01T11:11:13Z

With separate permission, check recovery timer status and system time on the Pi without changing settings. The earlier spare image predates the WiFiAuto default. Check before enabling anything.

## Automatic Wi-Fi recovery after setup · 2027-01-01T10:54:23Z

After setup on the earlier spare, enable the installed timer in place if desired. A real Wi-Fi loss test needs separate approval. See [Wi-Fi recovery settings](../device/cloudstick-os/recovery/README.md#wi-fi-disconnects-and-restart-pi-in-link).

## Spare card verified · 2027-01-01T10:22:40Z

With the Pi powered off, use the verified spare in a supervised first-start test. Keep the original card safe and leave the USB data port empty during setup. See [first startup](START-HERE.md#start-the-pi-for-the-first-time).

## Spare-card image verification · 2027-01-01T10:04:03Z

Identify the spare card again and obtain explicit erase approval before writing the verified image. Use the local dev21 Zero 2 W test image and Link dev20.12. Leave the working card in place until the spare has been verified. Follow the [spare-card instructions](START-HERE.md#write-the-card-with-raspberry-pi-imager).

## Wi-Fi recovery and Link corrections · 2027-01-01T01:44:11Z

Check the exact corrected packages before preparing a matching spare-card image. Confirm the target and obtain separate erase approval before writing. The existing setup draft predates these fixes. Keep the working installation in place.

## Corrected Wi-Fi recovery and Link review · 2026-12-31T23:59:35Z

Keep installation on hold. With owner approval, address the retry loop, restart preparation failure and unreadable history message from the [corrected package review](WIFI-RECOVERY-RECHECK.md). Run the new failure cases and repeat the virtual Pi and laptop checks before considering hardware.

## Wi-Fi recovery and Link fixes · 2026-12-31T23:49:23Z

Review the exact local Pi dev21 and Link dev20.12 packages against the [original five findings](WIFI-RECOVERY-REVIEW.md). The 395 targeted tests and three-boot guest trial passed. Keep the installed software unchanged until a separate supervised hardware decision.

## Wi-Fi recovery and Link review · 2026-12-31T23:30:11Z

Hold the local candidate. Correct the USB reattachment race and recovery from a confirmed failure before reboot submission. Address the three remaining findings, then verify all five cases and the earlier virtual scenarios before a separate hardware decision. See the [Independent Wi-Fi recovery review](WIFI-RECOVERY-REVIEW.md).

## Wi-Fi recovery and Restart Pi · 2026-12-31T23:24:16Z

Review the local Pi dev21 and Link dev20.12 packages, the manual confirmation and the backup checkpoint together. Before distribution, use a separately approved spare Pi to test an actual Wi-Fi drop with a safely ejected drive, a mounted-drive refusal and recovery after boot. Leave the setup image in draft.

## Wi-Fi recovery and event history review · 2026-12-31T22:49:47Z

Agree on a local recovery design and its safety checks before deploying anything. Suggested request — Show Wi-Fi recovery attempts and reasons for a skipped restart in Link, and test offline.

## Setup draft installer · 2026-12-31T22:05:02Z

Leave setup unpublished. When a spare card is available, confirm its identity, test fresh setup and pair the Pi with Link dev20.11. Finish release review before publication.

## Release draft cleanup · 2026-12-31T21:58:29Z

Keep the remaining CloudStick OS setup draft unpublished until the physical test and release review. Check the current laptop installer again before publishing the setup bundle.

## Download guide published · 2026-12-31T21:50:00Z

The instructions are public. When a spare card is available, identify it and check the approved target before writing. Confirm the release checklist before publishing any OS image.

## Download guide and Raspberry Pi Imager · 2026-12-31T21:43:50Z

Review [PR #19](https://github.com/rtariq2015/cloudstick-direct/pull/19) for the simpler download page. The [physical checklist](../release/CHECKLIST.md#physical-test-preparation) remains separate. Keep the working card intact.

## Link dev20.11 main page verified · 2026-12-31T20:23:48Z

Use [Download CloudStick Link dev20.11](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-link-20.11/CloudStick-Link-dev20.11_all.deb) once for older versions. In dev20.11, select **Update Link → Check for updates**. Verify the full installation from inside Link when a later release is available.

## Link dev20.11 published · 2026-12-31T20:13:28Z

Use the [published Linux installer](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-link-20.11/CloudStick-Link-dev20.11_all.deb) for the first upgrade from an older build. Existing dev20.11 users can select **Update Link → Check for updates**. Review [PR #18](https://github.com/rtariq2015/cloudstick-direct/pull/18) for the main-page download link. Leave the separate setup image in draft.

## Link dev20.11 installation · 2026-12-31T20:02:02Z

The laptop installation is complete. Open **CloudStick Link → Update Link → Check for updates** when you want to check for a new version. The [illustrated guide](UPDATING.md#update-link) shows what to expect.

Keep both setup downloads in draft. Test a newer public offer and interruption recovery in a disposable environment before wider distribution. The spare-card test can wait for a separate card.

## Link dev20.11 · 2026-12-31T19:53:56Z

The laptop test build is ready. With owner approval, preserve dev20.10 for recovery, close Link and use the normal laptop installer once. Verify **Update Link** with and without a saved pairing. The [guide](UPDATING.md#update-link) explains which button to use.

Before publication, test a real newer verified offer, cancellation and recovery on a disposable Linux system. Keep the two setup downloads in draft. Return to the spare-card test when a separate card is available.

## Spare-card and Link checks · 2026-12-31T18:10:38Z

Identify the spare microSD before any write. Protect the working card and the paired Link profile. Complete the spare-card and clean laptop checks in the release checklist.

## Setup guide published · 2026-12-31T17:53:02Z

The guide is live. Keep the new downloads in draft for the [physical test plan](../release/CHECKLIST.md#physical-test-preparation). Check redistribution terms before authorizing publication.

## CloudStick 42.16 · Two setup downloads · 2026-12-31T17:21:22Z

Review [PR #17](https://github.com/rtariq2015/cloudstick-direct/pull/17) for the source and plain-language guide. Keep setup downloads unpublished. Check the [physical test list](../release/CHECKLIST.md#physical-test-preparation) with a spare card and a clean laptop. Review redistribution terms. When authorized, update the availability wording in the home page and setup guide together, verify both public download links, and confirm the signed update channel still selects the right release.

The owner can approve merging PR #17 while keeping both downloads in draft.

## CloudStick Link dev20.10 · Automatic USB mounting · 2026-12-31T16:55:49Z

Use Files to access CLOUDSTICK. Eject after copying and wait for backups before choosing Reconnect USB. Proposed next release work is to separate the fresh Pi image and laptop app from automatic update files in the guide. Verify a clean installation and upgrade before offering each download. See [the existing-card release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10).

## CloudStick Link dev20.9 · Saved Pi login verified for USB · 2026-12-31T16:35:24Z

Open CLOUDSTICK in Files when needed. Choose Pi login in Link to change or forget the saved password.

## CloudStick Link dev20.8 · USB reconnect verified · 2026-12-31T16:02:57Z

Open CLOUDSTICK in Files. After ejecting, wait for backups and choose CloudStick Link → USB drive → Reconnect USB.

## Mounted USB eject verified · 2026-12-31T15:28:32Z

Leave the drive ejected until needed. For everyday use, save and close files, open CloudStick Link → USB drive, select Safely eject once and wait for Ejected.

## Link USB check completed · 2026-12-31T15:15:27Z

Leave the drive ejected until needed. For a future mounted-drive check, save and close files before using CloudStick Link → USB drive → Safely eject.

## Link USB check · 2026-12-31T14:30:01Z

Approve the supervised restart and eject check when the laptop is available for Pi sign-in. Leave both cables connected and save open work first.

## Link dev20.7 · 2026-12-31T14:20:32Z

The next time the drive is loaded, save and close open files, then use CloudStick Link → USB drive → Safely eject. Confirm that Ejected appears without an administrator prompt.

## Five-file check complete · 2026-12-31T14:01:39Z

No action is needed for this test. Leave the sample copies in place. The CloudStick USB drive is safely ejected.

## Earlier check, now resolved · 2026-12-31T13:16:20Z

After the separate decision, confirm release of the existing drive and compare the same five files from Filen and the public website. Do not repeat the original write or restart.

## Existing Pi updater · 2026-12-31T12:31:47Z

The in-place updater installation and GitHub comparison are complete. Use a future release that explicitly supports dev19 for the next application upgrade. Keep the dev20.4 recovery copy.

Suggested request — Check the next release for a supported upgrade from dev19 before installing it.

## Public existing-card release · 2026-12-30T22:09:37Z

Revision 10 is live. If the Pi already runs dev19, leave the apps alone. For dev18 cards, first check the exact installed versions and the recovery copies. The one-time switch to the GitHub updater still needs its own reviewed installer. Automatic installation starts off.

Next, prepare the separate updater and its rollback copy for a spare-card test. Obtain approval for physical changes. Keep the working Pi unchanged and do not write an SD card for an ordinary app update.

[CloudStick revision 10](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10) · [GitHub verification](../release/README.md#github-release-verification) · [Published checksums](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-r10/SHA256SUMS)

## GitHub release protection and revision 10 · 2026-12-30T18:11:20Z

Release protection is on. Keep the current downloads in draft. Review the one-time installation of updater dev20.6 on an existing Pi and verify its recovery package. Use revision 10 only on its supported dev18 starting version. A Pi already on dev19 needs no repeat installation of that app pair.

After release review and owner approval, verify a published immutable release from a signed-out connection. Check the signed release record, exact source revision, update files and recovery files. Do not promote an unqualified preview to get a test result.

[Release files](https://github.com/rtariq2015/cloudstick-direct/releases) · [How verification works](../release/README.md#github-release-verification) · [Update instructions](UPDATING.md)

## GitHub verification for public Pi updates · 2026-12-30T17:29:04Z

Review how to install the new updater once on an existing Pi and who can publish an official release. The new public path no longer needs a second personal signing key. Keep private Link verification separate. Retain all recovery files.

After approval, enable immutable releases, prepare the exact plan and packages on a new draft, then obtain publication approval. Verify the resulting GitHub signature and actual downloads before recommending an update. Test a spare device separately. Leave the current Pi and GitHub settings unchanged for now.

Suggested request

> Review the GitHub updater and its first installation path without publishing or changing my Pi.

[Update guide](UPDATING.md) · [Test procedure](../device/cloudstick-os/image/virtual-pi/README.md#github-verification-with-dev206) · [Release checks](../release/README.md#github-release-verification)

## Earlier checks

The previous two-key public release steps below are historical.

## Release backup identity check · 2026-12-30T16:01:19Z

Identify the independent release approver and verify their public key separately. If no approver key exists, arrange one-time setup with approval. Confirm recovery for both current signing identities before signing or testing the production image. Keep the working card intact and the downloads in draft.

Suggested request

> Help me arrange a separate release approver and a recovery check for both keys. Keep the existing keys intact and leave downloads in draft.

[Release checklist](../release/CHECKLIST.md#physical-test-preparation) · [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680`

## Preview 42.16 release check before physical testing · 2026-12-30T15:23:50Z

Identify an independent release approver. Check their public key against a separately confirmed fingerprint and verify that both signing identities can be recovered. If the approval identity does not exist, obtain explicit approval for setup and backup before proceeding.

Rebuild with both approved public keys, compare both builds, verify both signatures and repeat the virtual tests on the exact release files. Then request a spare-card test and recheck USB setup under load.

Suggested request

> Plan the one-time release approval key and recovery setup. Keep all keys and passwords out of chat. Leave the downloads in draft.

[Release checklist](../release/CHECKLIST.md) · [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680`

## Updater dev20.5 on new and existing virtual cards · 2026-12-30T15:06:24Z

Verify the independent public approval identity and backup arrangements before authorizing a production build. Rebuild with both approved public keys and repeat the [release checks](../release/CHECKLIST.md) before publishing. Keep the draft private.

Suggested request

> Check the two public verification identities and backup readiness for the release. Keep the downloads in draft and leave my devices unchanged.

Local changes on the tree of [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680` · [Virtual test procedure](../device/cloudstick-os/image/virtual-pi/README.md#public-key-setup-and-backup-listing-with-dev205)

## Fresh setup and public update rehearsal on two virtual Pis · 2026-12-30T13:56:48Z

Provide both verified public keys in fresh setup and the upgrade path for existing cards. Retest acceptance and refusal on both virtual Pis before the [public release checks](../release/CHECKLIST.md). Keep downloads in draft. Check the backup listing on the first boot under load.

Suggested request

> Set up both update verification keys for new and existing installations and retest on both virtual Pis. Keep downloads in draft.

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Main `76306fe768e8668f2152ea38b49ad3a718ea1680` · [Virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md)

## First release candidate and illustrated user guide · 2026-12-30T12:43:22Z

Review PR #16 for the homepage and source. Keep downloads in draft. Follow the [release checklist](../release/CHECKLIST.md) for a fresh spare card, a clean laptop and a signed public update.

Suggested request

> Merge PR #16 for the guide and source only. Keep all downloads in draft.

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Source `7927cf60523de867d547bd8ec377336149f9fa7e` · [Build details](../release/README.md)

## Automatic backup and public website test after revision 9 · 2026-12-30T12:27:18Z

The [five-file checks](KNOWN-ISSUES.md#revision-9-backup-and-website) cover the current test. All five automatic Filen copies and all five downloads from the signed-in public website matched the originals. The queue cleared. Keep the test samples and recovery copies. Public rollout remains separate.

Suggested request

> Review the remaining release requirements for this build.

## Supervised in-place test of private revision 9 · 2026-12-30T11:57:43Z

The [installation checks](KNOWN-ISSUES.md#revision-9-installation) cover the private update only. Private revision 9 installed in place. The drive returned, the backup queue was empty and Link showed Guardian passed after the first check caught a status refresh in progress. Keep the recovery copies. Public release and an end-to-end backup test require separate scope.

Suggested request

> Review the private test results and the remaining release requirements.

## Read-only readiness for the private revision 9 test · 2026-12-30T11:37:25Z

The [readiness checks](KNOWN-ISSUES.md#revision-9-device-readiness) cover the private update only. The existing dev18 installation passed the readiness check. Link dev20.2, Pi updater dev20.4 and both verification keys still need setup. Before any changes, get separate permission for tool installation and verification key setup. Recheck the drive and backup queue immediately before installation.

Suggested request

> Prepare the supervised in-place test for approval without formatting the card.

## Private in-place test preparation for Preview 42.16 dev20.4 · 2026-12-30T11:26:43Z

The [private test preparation](KNOWN-ISSUES.md#dev204-private-preparation) covers the update and rollback packages. The private file and recovery copies passed offline checks. Device readiness remains unverified. With separate approval, check the actual Pi read-only before installing anything. Match the dev18 files and history. Verify independent trust provisioning and recovery before physical testing. Keep downloads private.

Suggested request

> Check my Pi and laptop for this private update without installing anything or formatting the card.

## Independent review of Preview 42.16 dev20.4 · 2026-12-30T11:07:56Z

The [dev20.4 review](KNOWN-ISSUES.md#dev204-independent-review) confirmed the recovery correction. Prepare the reviewed files as a private release candidate. Verify the publisher and approval keys, delivery of the updater and Link, and the recovery copies before testing on a spare Pi card and a clean laptop. Keep downloads in draft. See the [release checklist](../release/CHECKLIST.md#what-still-needs-to-happen).

Suggested request

> Prepare the reviewed dev20.4 release candidate and a checklist for testing on a spare card and clean laptop. Keep it private and leave my devices unchanged.

## Preview 42.16 dev20.4 · Recovery after an interrupted installation · 2026-12-30T06:35:09Z

The [recovery retry results](KNOWN-ISSUES.md#dev204-recovery-retries) passed on the laptop and two virtual Pis. Independently review the dev20.4 Pi updater and unchanged Link dev20.2, including R203-1. Use the exact local [package list](../release/SHA256SUMS). Keep downloads in draft. No installation on a physical device was part of this work.

Suggested request

> Run the independent security and data integrity review of Preview 42.16 dev20.4.

## Independent review of Preview 42.16 dev20.3 · 2026-12-30T05:36:56Z

One medium issue remains in the updater installation process. See [R203-1](KNOWN-ISSUES.md#dev203-independent-review). Keep the draft unpublished. Make retries preserve unresolved updater recovery records. Verify matching and mismatched retries on both virtual card histories before release review. Keep the working devices unchanged.

Suggested request

> Fix R203-1 and test interrupted updater retries on both virtual Pi setups and the laptop.

## Preview 42.16 dev20.3 · Pi updater · 2026-12-30T03:17:58Z

The [rollback and cleanup results](KNOWN-ISSUES.md#dev203-rollback-and-cleanup) passed on the laptop and both disposable ARM cards. Independently review the dev20.3 Pi updater with unchanged Link dev20.2 against R202-1 and R202-2. Use the exact local [package list](../release/SHA256SUMS). Keep downloads in draft. See the [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#rollback-and-cleanup-with-dev203). This work did not change an installed device.

Suggested request

> Run the independent security and data integrity review of Preview 42.16 dev20.3.

## Independent review of Preview 42.16 dev20.2 · 2026-12-30T01:04:44Z

Keep the release in draft. See the [two review findings](KNOWN-ISSUES.md#dev202-independent-review). Prevent reuse of a rolled-back file after a different update. Finish interrupted recovery cleanup only when the original updater and history match. Test both fixes on disposable cards and in Link. Keep the existing working installation as it is.

Suggested request

> Fix R202-1 and R202-2 and test both on the virtual Pi and laptop. Leave my devices and downloads unchanged.

## Preview 42.16 dev20.2 · Link and Pi updater · 2026-12-30T00:49:10Z

The three [verified fixes](KNOWN-ISSUES.md#dev202-installation-results) passed offline checks. Review the exact dev20.2 Link and Pi updater packages against R201-1 through R201-3, including lost replies and recovery after a restart. Keep hardware and downloads unchanged. Use the [five-package inventory](../release/SHA256SUMS) and the [virtual Pi procedure](../device/cloudstick-os/image/virtual-pi/README.md#interrupted-updates-with-dev202). The dev19 app pair is unchanged. The synthetic next version is for tests only.

Suggested request

> Run the independent security and data integrity review of Preview 42.16 dev20.2.

## Independent review of Preview 42.16 dev20.1 · 2026-12-29T23:37:15Z

Keep downloads in draft. Read the [review findings](KNOWN-ISSUES.md#dev201-installation-results). Distinguish a verified stop before installation from a partial update and an unknown result. Preserve the last completed step across a restart. Test each case with and without a lost reply.

Suggested request

> Fix the three dev20.1 update reporting issues and test low space, a pause between steps and service recovery on both virtual Pi histories and laptop Link. Leave the installed apps and GitHub unchanged.

## Updater and Link fixes · Preview 42.16 dev20.1 · 2026-12-29T23:30:23Z

Independently review the corrected updater, Link and both virtual recovery results before release. See the [three fixes and test limits](KNOWN-ISSUES.md#recovery-and-link-results). Keep downloads in draft.

Suggested request

> Review the three dev20.1 fixes and their virtual Pi and laptop test results independently. Keep the working devices and GitHub unchanged.

## Independent review of the universal updater and Link · 2026-12-29T22:29:33Z

Hold the release. Address the [three review findings](KNOWN-ISSUES.md#universal-updater-and-link-review). Guard removal while recovery is needed. Record early rollback results and support verified status checks on the older updater. Test each case offline before another release decision.

Suggested request

> Fix the three dev20 review findings. Test safe removal on both virtual cards and lost replies with current and older Link result readers. Keep the installed apps and GitHub unchanged.

## Reusable updater · 2026-12-29T22:22:07Z

Local upgrade and rollback tests passed. Review the reusable tools and their signed plans independently. Before any rollout verify the two approval roles, tool provisioning, actual release files and real-device recovery. See the [ARM test procedure](../device/cloudstick-os/image/virtual-pi/README.md#reusable-tool-trials).

Suggested request

> Run an independent security and data integrity review of the reusable updater and CloudStick Link. Keep the physical devices and GitHub unchanged.

## Reusable updater research · 2026-12-29T21:32:31Z

[One updater for many releases](ARCHITECTURE.md#one-updater-for-many-releases) is a research proposal. Build a reusable updater and Link reader for offline testing. Fix interrupted tool replacement before rollout. Prove two consecutive signed app upgrades and rollback on both virtual card histories with unchanged tools. Keep [DEV19-R1](KNOWN-ISSUES.md#dev19-interrupted-updater-replacement) open until the actual package failure test passes.

Suggested next request — “Build the reusable updater and test two consecutive updates and rollback on both virtual Pi starting cards. Keep the live devices and GitHub unchanged.”

## dev19 independent review

2026-12-29T20:44:25Z UTC

**Hold publication for [DEV19-R1](KNOWN-ISSUES.md#dev19-interrupted-updater-replacement).** Fix recovery after an aborted updater replacement and test the real package failure path on disposable virtual cards with both dev18 histories. Keep the [release checklist](../release/CHECKLIST.md) open. No approval to change installed software or publish was used.

Suggested next request — “Fix the interrupted updater replacement and verify recovery, upgrade and rollback on both virtual Pi starting cards.”

## dev19 upgrade and rollback · 2026-12-29T20:36:08Z

The local dev19 updater and Link now recognize both tested dev18 histories. Before distribution, review the exact final build, prepare the intended signed release and separately verify the GitHub path and supervised hardware. Keep the older recovery sets. No release or device change is authorized by the virtual tests.

[Both starting cards](../device/cloudstick-os/image/virtual-pi/README.md#upgrade-and-rollback-from-both-dev18-histories) · [Release checklist](../release/CHECKLIST.md)

## Fresh card and update compatibility · 2026-12-29T19:37:18Z

The fresh installer passed from the beginning on one virtual card. The next update needs a recovery pair made from the matching dev18 helper and desktop. Test the next release and rollback on both a fresh card and a card upgraded from dev16. Preserve each original installation record and the existing recovery files. Keep public downloads on hold pending those tests, publisher recovery, physical testing and delivery checks.

[Virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Next update](../release/README.md#preparing-the-next-update-from-dev18)

## Automatic updater setup on fresh cards · 2026-12-29T18:54:17Z

The virtual Pi now installs the updater on a fresh card. Verify the publisher identity and its independent recovery copy. Use a compatible newer release to test installation and rollback from fresh dev18 before qualifying a spare physical card and live delivery.

[Virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Release checklist](../release/CHECKLIST.md)

## Public update preparation and fresh virtual install · 2026-12-29T17:56:11Z

A new card reaches Accounts but has no updater or publisher key. Verify the publisher backup and identity. Plan installation of both the updater and verified trust for new cards, then test the next upgrade from that fresh starting point. Keep the public release on hold.

[Status and scope](PROJECT-STATUS.md) · [Release checklist](../release/CHECKLIST.md)

## First public release preparation · 2026-12-29T17:26:43Z

Review the proposed GitHub page and unpublished laptop package, guide and checksums. Get approval before merging. Follow the [release checklist](../release/CHECKLIST.md) for the clean image, signed public update, recovery and new-card tests. Earlier entries below are history, not pending requests to repeat device work.

## Preview 42.16 dev18 · live website downloads verified · 2026-12-29T17:11:08Z

No further restart or drive test is needed for this check. Put files intended for the website inside the shared folder chosen in Storage & login. Keep the recovery copies.

Review the local changes and prepare matching downloads separately before a public release.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · remote website download preparation · 2026-12-29T17:02:56Z

Use the existing laptop prompt. Check safe eject and backup status before any restart. After verifying the returned drive and paired connection, test downloads inside the configured website folder.

[Website setup](START-HERE.md#optional-public-website)

## Preview 42.16 dev18 · signed-in website check · 2026-12-29T16:55:36Z

When supervised access is available, use a known sample in the selected website folder. Verify it on the public site and compare the download with the original. A restart by itself does not move files into that folder.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · website sign-in and release status · 2026-12-29T16:49:05Z

Sign in to the public website using the website account from Storage & login. Check the selected shared folder and verify a known sample download before declaring website access tested.

GitHub main matches merged PR #14. It includes the dev18 source and guides. The tested dev18.1 update tools and their guide are two local commits ahead. GitHub lists older previews only.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · verified automatic Filen backup and public login · 2026-12-29T16:34:12Z

Keep the verified installation and recovery copies. No more transfers are needed for this check. Signed-in website use and a full restore are separate tests.

[Setup and backup guide](START-HERE.md)

## Preview 42.16 dev18 · backup and public website checks · 2026-12-29T16:20:32Z

Use the existing five-file decision. After approval, verify the drive and Pi again, check the route and queue, safely eject after writing, then compare the five automatic cloud copies. Keep the cable connected.

[Setup and backup guide](START-HERE.md)

## Preview 42.16 dev18 · physical update with USB connected · 2026-12-29T15:56:36Z

Keep both recovery kits. No repeat install is needed. For a future check, allow the next scheduled status sample if Guardian still says Checking while the service reports success. One supervised installation on a single device with an ejected drive. No reboot, formatting, real cloud transfer, public website test, USB file content comparison or automatic update change. This is a private preview.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · supervised physical update · 2026-12-29T15:45:27Z

Sign in at the existing laptop administrator prompt. Check its saved result before continuing. Confirm Install on the laptop only after Link passes. Keep the drive ejected and both cables attached.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · physical update preparation · 2026-12-29T15:25:26Z

Use the pending connected update decision when a supervised sign-in is possible. Leave the drive ejected, USB data and power connected, and Link closed. If approved, verify the Pi first. Then update the tools and confirm Install on the laptop.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · update after USB eject · 2026-12-29T15:02:13Z

Validate both dev18.1 tools on a separately approved, supervised test Pi with a connected USB cable and test files. Check eject, backup completion, drive return and the saved update result. Keep the previous recovery kit. The earlier physical setup instructions apply only to the original tools. Do not reuse a previous approval for this test.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 in-place update check · 2026-12-29T14:36:15Z

Keep power and Wi-Fi on. When someone is at the laptop, safely eject the drive if mounted, unplug only the USB data cable and confirm the replacement sign-in. Check the package is still valid, then verify the idle backup queue, recovery files, website and Guardian before installation.

[Update from a laptop](UPDATING.md)

## Preview 42.16 dev18 website and Guardian update · 2026-12-29T14:10:25Z

Compare a representative installation with the supported starting files before a physical trial. Keep the current recovery kit. Finish the device checks and release review before offering downloads.

Suggested request — Check whether my existing Pi matches the tested starting version. Report any differences before installing anything.

[Test details](../release/README.md#dev18-virtual-update) · [Update guide](UPDATING.md)

## Preview 42.16 dev17 virtual installation tests · 2026-12-29T13:07:15Z

Plan a reversible update for the website and Guardian on existing cards. Test that migration separately before preparing a device release.

Suggested request — Check how to update the website and Guardian on my existing card without formatting it. Keep testing on the virtual Pi.

[Test details](../release/README.md#dev17-virtual-installation-tests) · [Update guide](UPDATING.md)

## Preview 42.16 dev17 offline checks · 2026-12-29T11:40:49Z

Test the signed dev16 to dev17 upgrade and rollback on a disposable virtual Pi. Verify a fresh installation separately. Check how to deliver the website and Guardian changes to existing cards before live use.

Suggested request — Test the signed dev17 upgrade, rollback and a fresh install on the virtual Pi only. Keep my working Pi and SD card unchanged.

[Dev17 test details](../release/README.md#dev17-offline-results) · [Update guide](UPDATING.md)

## CloudStick dev16 audit and five-file test · 2026-12-29T11:18:52Z

[Audit and test results](../release/README.md#dev16-checks-on-29-december-2026) · [Setup guide](START-HERE.md)

Address the interrupted-update and Home recovery cases first. Verify the remaining six findings and reconcile older test fixtures before qualifying a new card or release.

Suggested request — Fix and test interrupted Link updates and Home rollback on the laptop and virtual Pi. Keep the working card untouched.

## CloudStick dev16 backup sign-in · 2026-12-29T10:59:14Z

[Setup and backup guide](START-HERE.md)

Use the existing laptop terminal. Press Enter and sign in there if prompted. Keep USB data and power connected. Check the test receipts before continuing.

Suggested request — I signed in to the open backup test window. Please check the result.

## CloudStick dev16 website and backup checks · 2026-12-29T05:22:17Z

[Setup and backup guide](START-HERE.md) · [Installation record](PROJECT-STATUS.md#cloudstick-dev16-installed-in-place--2026-12-29t023457z)

Connect the USB data cable and close open drive files. Use the existing decision for one supervised sign-in and a five-file test. Safely eject after writing, keep the cable connected and compare the five automatic Filen copies.

Suggested request — The drive is connected and files are closed. Approve one verified non-admin login and the five-file backup test. Leave the test copies in place.

## CloudStick dev16 installed in place · 2026-12-29T02:34:57Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

The installation is complete. Reconnect USB data for normal use. Use CloudStick Link → Check now for a fresh reading. Keep the recovery copies and do not reinstall revision 5.

Suggested request — Show me how to check the latest status in CloudStick Link.

## CloudStick dev16 supervised installation · 2026-12-29T02:23:34Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

Complete the first terminal sign-in on the laptop. Check the existing receipt before continuing. Use the same approved sequence and keep USB data unplugged.

Suggested request — I signed in to the open terminal. Check the result and continue the approved installation.

## CloudStick dev16 installation readiness · 2026-12-29T01:31:11Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

Use the existing installation decision. If approved, verify the Pi before changes, back up the tools and update trust files, then verify both installations and the service readings.

Suggested request — Approve the pending private dev16 installation and verification on both devices, including both supervised logins, the verification key changes and the idle connection refresh.

## CloudStick 42.16 dev16 private update prepared · 2026-12-29T00:34:53Z

[Build inventory](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Before any installation, verify the current software, saved recovery state, idle drive and approved publisher identity. Keep the old tools and verification files for recovery.

Suggested request — Check readiness for the private dev16 update without formatting my SD card. Keep installation separate.

## CloudStick 42.16 dev16 signed virtual Pi upgrade and rollback · 2026-12-29T00:25:51Z

[Build and results](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Before deployment, verify the intended installation and agree on the production signing and recovery plan for the matching Link, updater and app package. Keep the lab key separate. No physical Pi access, live laptop installation, production signing, real USB or cloud transfer. The guest used synthetic data and simulated approval and service inputs.

Suggested request — Check which dev16 update files and approvals a physical Pi would need. Keep the devices unchanged.

## CloudStick 42.16 dev16 automatic Link refresh · 2026-12-29T00:01:31Z

[Pi connection](../device/cloudstick-os/firstboot/direct_server.py) · [Link](../device/cloudstick-os/laptop/start.py) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Prepare a separate dev15 to dev16 test upgrade and recovery pair. Verify the first activation and the standard Link sign-in on a disposable Pi before considering installation. No access to the working Pi or change to the installed laptop app. The tests used synthetic data. A listener already running dev15 needs one initial activation of the new code. Future refreshes can wait for sessions to end or maintenance to be resolved.

## CloudStick 42.16 dev15 private connection refresh · 2026-12-28T23:45:03Z

[Release inventory](../release/SHA256SUMS) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

On a disposable Pi, test the standard Link sign-in and how existing private connections pick up new software after an update. One supervised refresh with the existing pairing. No reboot, administrator changes, new pairing, backup changes or cloud transfer. The dashboard check used a fresh instance. Previously open windows may need Check now.

## CloudStick 42.16 dev15 in-place update · 2026-12-28T23:38:16Z

[Build and tests](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Test the normal Link sign-in and status refresh on a spare setup before wider release. Keep the working installation and recovery files intact. The paired connection could not display recent Guardian results, although the Pi itself reported success. One physical in-place upgrade. No SD card formatting, reboot, new pairing, real cloud transfer, public endpoint check or physical rollback test. No public release.

## CloudStick 42.16 dev15 upgrade and recovery · 2026-12-28T22:56:42Z

[Build and tests](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Local source `f967e9abe971c4be87687734e03faff1242a8415`. Review the exact local package set and recovery path. Before any real installation, verify the intended starting version and test on a spare physical card with disposable files.

Suggested request — Review the saved dev15 updater changes and prepare a spare-card test plan. Leave the working Pi alone.

## CloudStick Direct release preparation · 2026-12-28T22:29:10Z

[Draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14) · [Build and audit](../release/README.md)

Prepare the exact supported upgrade and recovery set and the matching card image. Verify installation, interrupted setup and rollback in disposable virtual Pi copies before any physical test.

Suggested request — Build and test the dev15 upgrade, rollback and fresh setup on the virtual Pi only. Keep my working Pi and SD card unchanged.

Earlier entries below are historical.

## Link 42.16 dev14 remote installation · 2026-12-28T21:55:13Z

[Remote installation](PROJECT-STATUS.md#link-4216-dev14-remote-installation) · Review the final Link package and the handling of interrupted transfers before authorizing a supervised hardware test.

Suggested request — Review the dev14 laptop installer and its update safeguards without making any device changes.

## Preview 42.16 dev13 supervised installation · 2026-12-28T21:34:05Z

[Supervised installation](PROJECT-STATUS.md#preview-4216-dev13-supervised-installation) · Design a permanent Install button for future updates in Link. Include delivery checks, progress, recovery and compatible history reporting.

Suggested request — Plan a permanent Install button in Link with sign-in, delivery checks and a clear result if recovery is needed.

## Preview 42.16 dev13 signing readiness · 2026-12-28T21:04:15Z

[Signing readiness](PROJECT-STATUS.md#preview-4216-dev13-signing-readiness) · Confirm an approved signing environment before creating a release. Then verify both trust records, delivery through Link and the separate installation result.

Suggested request — Confirm the signing method for this build and check that the paired Pi can receive it.

## Preview 42.16 dev13 updater setup · 2026-12-28T20:48:41Z

[Updater setup](PROJECT-STATUS.md#preview-4216-dev13-updater-setup) · Plan trusted release signing and a supervised test of each delivery method. Leave the schedule unchanged until separately approved.

Suggested request — Prepare a signing and verification plan for GitHub and manual delivery. Do not publish or install an update.

## Preview 42.16 dev13 readiness prerequisites · 2026-12-28T20:28:44Z

[Readiness](PROJECT-STATUS.md#preview-4216-dev13-readiness-prerequisites) · Plan first-use setup separately. Verify the updater, recovery services and revision history before signing. Keep the SD card in place.

Suggested request — Prepare an in-place setup plan for the updater and Link without changing either device.

## Preview 42.16 dev13 update readiness · 2026-12-28T20:19:26Z

[Readiness](PROJECT-STATUS.md#preview-4216-dev13-update-readiness) · Wait for a decision on the pending read-only login request. Check the installed files and recovery status only after explicit approval.

Suggested request — Review the pending login request before any protected checks. Keep the SD card intact.

## Preview 42.16 dev13 in-place update preparation · 2026-12-28T20:03:40Z

[Preparation](PROJECT-STATUS.md#preview-4216-dev13-in-place-update-preparation) · Obtain approval for a verified read-only check of the Pi. Confirm the installed files, update revision, queue, free space and recovery readiness before any signing or change.

Suggested request — Prepare the read-only Pi check for approval. Do not install, restart or format anything.

## Preview 42.16 dev13 independent review · 2026-12-28T19:52:46Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev13-independent-review) · Prepare a supervised first-use checklist for the private update. Verify starting versions, recovery copies, publisher trust and the paired login before requesting approval for physical testing.

Suggested request — Prepare the one-time private update checklist for my Pi and laptop. Leave the installed programs and SD card unchanged.

## Preview 42.16 dev13 private update fixes · 2026-12-28T19:41:09Z

[Private update](PROJECT-STATUS.md#preview-4216-dev13-private-update-fixes) · Prepare the one-time checklist for a supervised private update. Verify the starting versions, publisher, login method and recovery copies before seeking approval for a physical test.

Suggested request — Prepare the one-time setup checklist for the private update and explain what I will see. Leave both devices unchanged.

## Preview 42.16 dev12 independent review · 2026-12-28T19:18:17Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev12-independent-review) · Correct the recovery history and Link transfer messages. Retest interrupted recovery, both sides of the send decision and closing the window during a transfer before a physical trial.

Suggested request — Fix the three review findings and test Preview 42.16 dev13 on the virtual Pi and laptop. Leave the installed apps and physical Pi unchanged.

## Preview 42.16 dev12 private update fixes · 2026-12-28T19:11:39Z

[Private update](PROJECT-STATUS.md#preview-4216-dev12-private-update-fixes) · Plan the first supervised private update. Verify the starting versions, recovery copies, publisher and login method before requesting separate approval for setup and hardware testing.

Suggested request — Prepare the one-time setup checklist for the private update and explain what I will see. Leave both devices unchanged.

## Preview 42.16 dev11 independent review · 2026-12-28T18:55:42Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev11-independent-review) · Correct the failed-restore message, review window handling and SSH prerequisites. Test these cases, update, rollback and restart in the lab before a physical trial.

Suggested request — Fix the three dev11 review findings and repeat the private update and recovery tests on the virtual Pi and laptop. Keep the physical Pi unchanged.

## Preview 42.16 dev11 private update · 2026-12-28T18:47:16Z

[Private update](PROJECT-STATUS.md#preview-4216-dev11-private-update) · Review the one-time setup and recovery plan for the two dev11 packages, trusted publisher and paired SSH identity. Obtain approval before provisioning or testing hardware.

Suggested request — Prepare a supervised first-use plan for the private update. Include how to verify the signer, paired Pi and recovery copies. Leave the hardware unchanged.

## Preview 42.16 dev10 update readiness · 2026-12-28T18:08:01Z

[Update readiness](PROJECT-STATUS.md#preview-4216-dev10-update-readiness) · Prepare a trusted delivery path for the reviewed package set. Validate it on the virtual Pi before checking the physical installation, backup queue, USB disconnect and rollback copies under separate approval.

Suggested request — Plan a private, signed update option for dev10. The current updater would need changes to support it. Keep the live Pi unchanged.

## Preview 42.16 dev10 independent review · 2026-12-28T17:31:31Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev10-independent-review) · Prepare a supervised spare-card trial of dev10. Verify the starting installation, the separate updater and recovery copies before requesting any live changes. Keep the working card intact.

Suggested request — Prepare the supervised spare-card test plan for Preview 42.16 dev10, including recovery and backup checks. Leave the working Pi unchanged.

## Preview 42.16 dev10 installation and diagnostics · 2026-12-28T17:01:08Z

[Installation and diagnostics](PROJECT-STATUS.md#preview-4216-dev10-installation-and-diagnostics) · Run the full independent security and data integrity review of dev10 before physical testing. Keep the working Pi unchanged.

Suggested request — Run the independent security and data integrity review of Preview 42.16 dev10, including the separate updater, without changing the live Pi.

## Preview 42.16 dev9 independent review · 2026-12-28T16:44:24Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev9-independent-review) · Fix the missing backup messages first. Add checks for incomplete manual installs and customized startup settings. Repeat the offline update, rollback and diagnostic checks before physical testing.

Suggested request — Fix the three dev9 review findings and test the next preview on the virtual Pi, including the diagnostic history, installation checks and rollback. Leave the physical Pi unchanged.

## Preview 42.16 dev9 update verification · 2026-12-28T16:33:46Z

[Update verification](PROJECT-STATUS.md#preview-4216-dev9-update-verification) · Run a full independent security and data integrity review of dev9 before physical testing. Keep the working Pi unchanged.

Suggested request — Run the independent security and data integrity review of Preview 42.16 dev9, including the separate updater, without changing the live Pi.

## Preview 42.16 dev8 independent review · 2026-12-28T16:15:56Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev8-independent-review) · Fix the two updater findings and repeat the offline virtual Pi upgrade, rollback and backup checks. Leave the working Pi unchanged.

Suggested request — Fix both dev8 update issues and test the next preview on the virtual Pi, including the old updater and a backup worker that stops during startup.

## Preview 42.16 dev8 backup recovery · 2026-12-28T16:06:46Z

[Backup recovery](PROJECT-STATUS.md#preview-4216-dev8-backup-recovery) · Review the complete dev8 package set and the separate updater step before physical testing. Keep the working Pi unchanged.

Suggested request — Run the independent security and data integrity review of Preview 42.16 dev8, including the updater, without changing the live Pi.

## Preview 42.16 dev7 independent review · 2026-12-28T15:49:32Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev7-independent-review) · Fix the interrupted-upload case and repeat the offline backup, update and rollback tests. Leave working devices unchanged.

Suggested request — Fix the backup retry issue in dev7 and test it on the virtual Pi, including an edit before the previous upload is confirmed.

## Preview 42.16 dev7 compatibility and rollback · 2026-12-28T15:38:51Z

[Update and rollback](PROJECT-STATUS.md#preview-4216-dev7-compatibility-and-rollback) · Review the exact dev7 packages and the separate updater installation step before planning a supervised spare-device check. Keep the working card intact.

Suggested request — Review the dev7 upgrade and rollback packages for physical testing. Leave the working Pi unchanged.

## Preview 42.16 dev6 update and rollback · 2026-12-28T15:15:51Z

[Update and rollback](PROJECT-STATUS.md#preview-4216-dev6-update-and-rollback) · Fix the upgrade so it verifies the original installation and updates the matching card files, USB monitor and backup worker together. Retest on the virtual Pi before any hardware update.

Suggested request — Fix the in-place update and recovery issues. Test upgrade, restart and rollback on the same virtual card without formatting it. Leave the physical Pi unchanged.

## Preview 42.16 dev6 backup protection · 2026-12-28T14:54:44Z

[Backup checks](PROJECT-STATUS.md#preview-4216-dev6-backup-protection) · Prove in-place upgrade and rollback for the card scripts, installed monitor, backup worker and services on the virtual Pi before physical testing.

Suggested request — Fix the in-place upgrade and service recovery path, then test upgrade, restart and rollback on the virtual Pi. Leave the physical Pi alone.

## Preview 42.16 dev5 review and project audit · 2026-12-28T14:20:07Z

[Review and audit](PROJECT-STATUS.md#preview-4216-dev5-review-and-project-audit) · First establish when the computer has finished writing and protect untracked Filen files. Then test an upgrade from the previous card, service recovery, website timing and sign-in availability.

Suggested request — Fix the two backup integrity gaps first and demonstrate them with offline interrupted-copy and conflicting-file tests. Keep my Pi unchanged.

## Preview 42.16 website setup · 2026-12-28T13:55:34Z

[Website setup tests](PROJECT-STATUS.md#preview-4216-website-setup) · Review the dev5 installer and desktop packages together before testing publication on a spare Pi.

Suggested request — Run the independent security and data integrity review of Preview 42.16 dev5 website setup.

## Preview 42.16 dev4 website startup · 2026-12-28T13:28:54Z

[Public access check](PROJECT-STATUS.md#preview-4216-dev4-website-startup) · Use the website credentials chosen in Storage & login to check one test file privately. Keep real data off the test drive.

Suggested request — Help me verify a signed-in download using a test file without sharing my password.

## Preview 42.16 dev4 public access · 2026-12-28T12:47:24Z

[Public access check](PROJECT-STATUS.md#preview-4216-dev4-public-access) · Keep the USB data cable unplugged and the Pi powered. Decide whether to restart the Pi normally before another supervised setup check.

Suggested request — Review the pending decision for one controlled restart and a supervised website check.

## Preview 42.16 dev4 website check · 2026-12-28T11:52:11Z

[Website check](PROJECT-STATUS.md#preview-4216-dev4-website-check) · Review the last connection error before any further setup. Keep the working card intact.

Suggested request — Review the connection failure using the sanitized error message only. Do not connect again.

## Preview 42.16 dev4 folder backup test · 2026-12-28T05:01:31Z

[Folder backup test](PROJECT-STATUS.md#preview-4216-dev4-folder-backup-test) · Keep the working card. Review the new combined image and staged downloads separately before any public software release.

Suggested request — Review the combined preview image and download package for a supervised spare-card trial. Keep the working card unchanged.

## Preview 42.16 dev4 restart and backup check · 2026-12-28T04:25:43Z

[Restart and backup check](PROJECT-STATUS.md#preview-4216-dev4-restart-and-backup-check) · Keep the current card. Check the reopened Home screen and review the remaining recovery limits before any wider rollout.

Suggested request — Check the updated Home and Link screens and explain any remaining warnings.

## Preview 42.16 dev4 supervised update · 2026-12-28T03:53:16Z

[Supervised update complete](PROJECT-STATUS.md#preview-4216-dev4-supervised-update) · Reopen CloudStick Home and CloudStick Link to see the new screens. Review the remaining recovery limits before wider distribution. Use one Link window when changing versions. Keep both recovery packages.

Suggested request — Check the updated pairing screens and explain any warnings before planning a wider rollout.

## Preview 42.16 dev4 independent review · 2026-12-28T03:04:56Z

[Read the independent review](PROJECT-STATUS.md#preview-4216-dev4-independent-review). Prepare a supervised in-place update and rollback plan for 42.15. Verify both versions and obtain separate approval before changing either device.

Before any approved trial, finish pending requests, close Link and stop the old connector. Use one Link window when reopening and check the saved Pi. Keep the verified 42.15 packages available. The trial has not been authorized.

Suggested request — Prepare the supervised dev4 update and rollback plan. Keep my current SD card and leave both devices unchanged.

## Preview 42.16 dev4 pairing fixes · 2026-12-28T02:57:47Z

[Read the fixes and test results](PROJECT-STATUS.md#preview-4216-dev4-pairing-fixes). Run an independent security and data integrity review of the two 42.16 dev4 packages before supervised physical testing.

Keep the current SD card. Finish any pairing or pending requests and close all Link windows before a future update. The test packages are local. A live update needs a verified release and separate approval.

Suggested request — Review the Preview 42.16 dev4 Pi and CloudStick Link packages independently for security and data integrity.

## Preview 42.16 dev3 independent review · 2026-12-28T02:34:30Z

[Read the independent review](PROJECT-STATUS.md#preview-4216-dev3-independent-review). Before wider use, stop retries when the saved Pi changes, keep old and new Link windows separate during updates and explain recovery after an interrupted save.

For supervised testing, finish all pairing and pending requests first. Close both versions of Link, then open just the intended version. Leave Orca idle when switching connections. Confirm the saved Pi before sending requests. Hardware testing requires separate approval.

Suggested request — Address the three review findings and repeat the affected offline tests. Keep the physical Pi, SD card and installed laptop app unchanged.

## Pairing update and rollback · 2026-12-28T02:05:29Z

[Read the update and rollback results](PROJECT-STATUS.md#pairing-update-and-rollback). Review the exact Pi and Link development packages before a supervised update on real devices.

Before switching versions, finish or cancel pairing and close all Link windows. Keep the SD card. After reopening Link, check the saved Pi before starting a new pairing. The original 42.15 packages remain available for recovery.

Suggested request — Run the independent security and data integrity review of the 42.16 dev3 update and rollback fixes.

## Final pairing review · 2026-12-28T01:45:54Z

[Read the review](PROJECT-STATUS.md#final-pairing-review). Prepare and test the update and rollback procedure offline, including how to close older Link windows before switching versions.

Keep the current SD card. Finish or cancel any pairing, then close the old app before starting the updated one. Check both devices if the result is unclear.

**Suggested request**

Test the update and rollback on the virtual Pi and an isolated laptop profile. Keep the installed apps and SD card unchanged.

## Pairing fixes and in-place update test · 2026-12-28T01:33:52Z

[Offline test results](PROJECT-STATUS.md#pairing-fixes-and-in-place-update-test). Independently review the two corrected development packages before a supervised update on real devices.

Keep the existing 42.15 card. While using the older app, open only one Link window at a time. If you cancel as the laptop connects, check the Pi and choose **Revoke** if access is still on.

**Suggested request**

Run the independent security and data integrity review of the corrected CloudStick pairing screens and the faster display code.

## Pairing interface review · 2026-12-28T01:07:43Z

[Review results](PROJECT-STATUS.md#pairing-interface-review). Fix the three pairing blockers and the two smaller issues locally. Repeat the focused checks and independent review before a physical trial.

For an existing installation, use one Link window at a time. If you cancel during approval, return to **Settings → Remote help** and check the state on the Pi. Choose **Revoke** there if you want to end access. Pairing is optional for backups.

**Suggested request**

Fix the three pairing blockers, clean up failed saves and make the comparison lines match. Retest on the virtual Pi and laptop before another independent review.

## Pairing interface preview · 2026-12-28T00:48:46Z

[Local test results](PROJECT-STATUS.md#pairing-interface-preview). Review the local pairing changes before packaging them for a physical trial. Use the 42.15 instructions on existing installations.

**Using Preview 42.15 now**

The Pi displays the code. Enter it in CloudStick Link on the laptop. If Link already shows a saved Pi, use **Check now** for that Pi. Only use **Forget pairing** to remove an old connection you no longer need. Revoke access on the old Pi first if available. Get a fresh code if the previous one was shared or expired. Compare both full lines before approving. Pairing is optional for backups.

**Suggested request**

Review the new CloudStick Link and Pi pairing screens for security and data integrity, including the saved pairing and expiry paths.

## Preview 42.15 card verification · 2026-12-28T00:04:39Z

[The card passed full image verification](PROJECT-STATUS.md#preview-4215-card-verification). With the Pi powered off, insert the verified card. Leave the USB data cable unplugged. Apply power through PWR IN and follow First start in the local checklist.

Keep the Pi powered while setup finishes. Wait for Installation 100% complete and Connect your accounts. Stop if setup shows an error. A pause at 33% or 66% can occur while a stage is running. Leave sign-in, pairing and USB and cloud tests for separately approved steps.

**Suggested request**

Walk me through the first start of Preview 42.15 with USB data unplugged.

## Preview 42.15 spare card preparation · 2026-12-27T23:51:51Z

The [spare card kit](PROJECT-STATUS.md#preview-4215-spare-card-preparation) is ready. Set the working card aside. Connect only the intended spare and request a read-only check. Confirm the exact target and approve erasing it separately before any write.

After a separately approved write and readback, check that setup reaches Accounts, the selected drive survives a restart, and the Guardian warning appears before any Wi-Fi change. Compare the three website downloads with the sample files. Stop on any mismatch. Reserve pairing, revocation and the paused backup restart and Filen round trip for separate approval.

**Suggested request**

Check the intended spare card for Preview 42.15. Do not erase or write it yet.

## Preview 42.15 independent review · 2026-12-27T23:39:50Z

[Preview 42.15 passed independent review for a fresh spare-card trial](PROJECT-STATUS.md#preview-4215-independent-review). Prepare the Preview 42.15 spare-card test plan with sample files. Keep the working card intact and obtain separate approval before writing any card.

During the trial, check the Wi-Fi warning without switching networks. Verify laptop pairing and revocation, restart with a backup paused, then test a small sample backup. Download each sample from Filen and compare it with the original.

The standard updater preserves the existing website and maintenance files. Delivery to an existing card and rollback still need separate validation.

**Suggested request**

Prepare Preview 42.15 for a supervised spare-card test with sample files. Do not write the card yet.

## Preview 42.15 · 2026-12-27T23:03:52Z

Both [website fixes and offline checks](PROJECT-STATUS.md#preview-4215-test-record) are complete. Run the independent security and data integrity review of the exact Preview 42.15 kit and image before a physical trial.

Check that a missing response, sign-in during a pending repair and an unrelated result cannot cause a repeat or a false success. Verify that the Guardian warning explains what may disconnect and that cancelling sends no action. Compare the kit and image with the recorded checksums.

**Suggested request**

Run the independent security and data integrity review of Preview 42.15.

After review, request separate approval for a supervised spare-card trial. Use sample files and verify a downloaded Filen copy against its original.

## Preview 42.14 independent review · 2026-12-27T22:10:23Z

The [independent review](PROJECT-STATUS.md#preview-4214-independent-review) is complete. Keep the working card intact. The reviewer recommends only a separately approved, supervised trial on a spare card with sample files.

Prepare a supervised spare-card trial with synthetic files. Keep website repairs out of that trial. Correct both website issues before relying on those controls.

On a blank spare, verify setup reaches Accounts and compare the sample drive before and after a restart. Stop if the drive changes unexpectedly. Confirm the approved target before any write. Obtain separate permission before live pairing, a cloud transfer or any work on the existing card.

Keep repair controls disabled after a dropped reply until a fresh check resolves the result. Explain Guardian’s possible network switch before confirmation. Test both paths offline.

The ordinary updater preserves the older website and service files. Installing the desktop update alone cannot deliver the full repair fix to an existing card. Upgrade and rollback still need a separate preservation test.

**Suggested request** · Prepare the Preview 42.14 spare-card test plan with sample files. Leave the working card alone and wait for my approval before writing any card.

## Preview 42.14 · 2026-12-27T21:49:07Z

The three recovery fixes and [offline tests](PROJECT-STATUS.md#preview-4214-test-record) are complete. Review the exact Preview 42.14 packages and image independently for security and data integrity. Keep the working card unchanged.

Check Home after a failed save. Confirm that a pause or new pairing cannot bypass review. Interrupt an offline website repair, restart the process and guest, and confirm that stale approvals cannot release a new task. Compare the full test drive before and after recovery.

**Suggested request**

Run the independent security and data integrity review of Preview 42.14.

After review, request approval for a supervised spare-card trial with sample files. Confirm laptop pairing and revocation, compare a Filen download with its original, then qualify upgrade and rollback separately.

## Preview 42.13 independent review · 2026-12-27T20:11:59Z

The [independent review](PROJECT-STATUS.md#preview-4213-independent-review) is complete. Keep the working card intact. The reviewer supports only a separately approved, supervised setup and storage test on a fresh spare card with disposable files. Hold general release, upgrades, live Link with Orca and unattended use.

Fix all three recovery issues, then test Preview 42.14 on the virtual Pi and offline laptop before another independent review.

1. **Wrong Home version after a failed save** · Confirm the running Home version directly. When that cannot be verified, show “Version unconfirmed” everywhere. Keep automatic retries blocked for versions already tried.
2. **Link forgets an unfinished task when access changes** · Keep the unfinished task on the Pi until the owner reviews that exact task. Cut off access immediately, keep prior approvals invalid and keep the old details private from a newly paired laptop.
3. **The local website forgets an unfinished repair** · Save the repair record before starting. Keep it through restarts, block new repairs until the owner reviews any unknown result and keep sign-in sessions temporary.

Repeat the failed fallback save, pause during a task, lost results across restarts, removal and new pairing, and the local website restart after the waiting period. Check that every task runs at most once. Verify the original setup, SSH, drive identity and backup protections again.

The updater keeps the installed storage software. Older cards still need a tested upgrade and rollback path that preserves files, accounts, the backup destination and the backup setting.

**Suggested request** · Fix the three Preview 42.13 findings and test Preview 42.14 on the virtual Pi and laptop with synthetic data only. Leave my physical Pi and working card unchanged.

## Preview 42.13 · 2026-12-27T19:54:12Z

The two Link fixes and [offline tests](PROJECT-STATUS.md#preview-4213-test-record) are complete. Review the exact Preview 42.13 packages and image independently for security and data integrity. Keep the working card unchanged.

Check the installed Home version after success, failure and rollback. Verify that stale reviews cannot release an interrupted task and that a fresh approval is required before another action. Recheck SSH recovery and drive preservation.

**Suggested request**

Run the independent security and data integrity review of Preview 42.13.

After review, request approval for a supervised spare-card trial with sample files. Confirm laptop pairing and revocation, compare a Filen download with its original, then qualify upgrade and rollback separately.

## Preview 42.12 independent review · 2026-12-27T18:44:53Z

The [independent review](PROJECT-STATUS.md#preview-4212-independent-review) is complete. Keep the working card intact. The reviewer supports a supervised fresh spare-card test with sample data if separately approved. Hold upgrades, live Link and Orca pairing, and unattended use.

Fix both Link issues locally and test Preview 42.13 on the virtual Pi and offline laptop before a hardware trial.

1. **Update status after failure or rollback** · Keep protection against repeated attempts. Report the running Home version and the last outcome separately across the Pi, history, MCP and Link. Limit the message to Home.
2. **Unfinished work after a restart** · Keep the unknown result for the same pairing across restarts. Block new requests until someone reviews that exact task on the Pi. Expire unused approvals. Never replay the task or let a revoked or replacement pairing acknowledge it.

Repeat the cases with successful installation, failed activation, rollback, interrupted work before and after a simulated restart and changed pairing. Check that each operation runs at most once and that no earlier approval can be reused. Keep the existing SSH, drive identity, backup pause and recovery tests.

The updater keeps the installed storage software. Older cards still need a tested way to receive the storage fixes and roll back while preserving files, accounts, backup destination and pause settings.

**Suggested request** · Fix the two Preview 42.12 findings and test Preview 42.13 on the virtual Pi and laptop, using simulated connections.

## Preview 42.12 · 2026-12-27T18:15:47Z

The owner authorized the five local fixes and virtual Pi and laptop checks. [Preview 42.12 passed those tests](PROJECT-STATUS.md#preview-4212-test-record).

Review the exact Preview 42.12 packages and image independently for security and data integrity. Keep the working card unchanged. Recheck the final setup write, SSH and Guardian recovery, the backup list after restart and on an open page, and both laptop changes.

**Suggested request**

Run the independent security and data integrity review of Preview 42.12.

After review, request approval for a supervised spare-card trial with sample files. Confirm laptop pairing and revocation, compare a Filen download with its original, then qualify upgrade and rollback separately.

## Preview 42.11 independent review · 2026-12-27T17:13:35Z

The [independent review](PROJECT-STATUS.md#preview-4211-independent-review) is complete. Keep the working card intact. Hold upgrades, routine live pairing and unattended use. The reviewer would allow a separately approved, supervised test on a disposable spare card with synthetic files. We recommend fixing the five issues first.

Fix the five findings locally and repeat the interruption, recovery, backup list and laptop checks on Preview 42.12 before physical testing.

1. **Saving setup progress** · Inject a write confirmation error with SSH skipped, successful and interrupted. Keep Guardian and Accounts waiting until the record is confirmed. Recover once without repeating installation or changing the drive.
2. **Backup list after a restart** · Retain a recent snapshot across a failed check and restart. Label it as previous until a new check succeeds. Verify the result even when the clock changes.
3. **Backup list on an open page** · Leave the page open past seven minutes. Recheck while visible, show stale data clearly, and let a timed-out request finish with a useful retry option.
4. **Update results in Link** · Make the Pi, history and laptop agree on all five replies. Distinguish an available update, an up-to-date device, a queued update, an unconfirmed result and a missing update source. Verify normal checks still work after each.
5. **Interrupted maintenance** · Interrupt the handler before the result is saved. Detect abandoned work, show that the outcome is unknown and require local review. Never repeat an action automatically.

Keep the existing tests for SSH, drive identity, backup pause, user approval and rollback. Test a fresh card separately from an upgrade. The existing updater preserves the installed storage software. Installing the general helper alone would leave an older card without the new backup list behavior. Moving this change to an existing card needs a separate migration and rollback test with the drive, accounts, destination and pause setting preserved.

**Suggested request** · Fix the five Preview 42.11 findings, build Preview 42.12 and test it on the virtual Pi and in the offline laptop lab. Keep my physical Pi, cards and accounts unchanged.

## Preview 42.11 · 2026-12-27T16:56:03Z

**Review the exact Preview 42.11 kit and image independently for security and data integrity. Keep the working card unchanged.**

Use the [tested checksums](PROJECT-STATUS.md#preview-4211-test-record). Check setup both before and after its final success record, native SSH recovery, the first drive check, stale backup lists, and the laptop’s handling of expired or mismatched requests. Use isolated fixtures. Review the changes against the two findings from 42.10.

**Suggested request** · Run the independent security and data integrity review of Preview 42.11.

Keep installation, real accounts, Orca registration, physical testing, release and merge separate.

## Preview 42.10 independent review · 2026-12-27T15:15:10Z

The [independent review](PROJECT-STATUS.md#preview-4210-independent-review) is complete. Keep the working card unchanged. Hold upgrades and unattended use. The reviewer would allow a supervised trial on a spare card with synthetic files only after separate approval. We recommend correcting both issues first.

1. On a fresh card, keep Guardian off after incomplete setup and on after recorded success. Recheck both SSH starting states, ordinary errors, abrupt stops and the next boot. Preserve user settings and storage.
2. Find where the initial check spends its time. Show the date of the last successful check and a clear message when a refresh is late or fails. Preserve the previous list until a complete refresh succeeds. Repeat individual and simultaneous starts.
3. Verify the corrected kit and repeat the four checks from the previous review. Keep synthetic files and service substitutes in the virtual Pi.

**Suggested request** · Fix both Preview 42.10 findings, build Preview 42.11 locally and test a fresh installation, interruptions, restarts and a delayed backup list on the virtual Pi. Leave my physical Pi and cards unchanged.

## Preview 42.10 · 2026-12-27T14:57:30Z

**Next decision** · Request an independent security and data integrity review of the exact Preview 42.10 kit and image before any spare-card trial.

Review the [tested files](PROJECT-STATUS.md#preview-4210-test-record) by checksum. Check recovery with remote login on and off, changed service settings, locked Accounts, startup timing and the seven drive comparisons. All three simultaneous starts hit the 45-second limit while gathering the list of local backups. Each recovered on a scheduled retry. Both individual checks finished on the first try in about 23–26 seconds. The delay under load still needs investigation. This job does not transfer files to Filen.

**Suggested request** · Run the independent security and data integrity review of Preview 42.10. Check SSH recovery, virtual Pi results, startup timing and storage preservation. Keep the physical Pi and accounts unchanged.

Keep the working card intact. Hold physical installs and upgrades until review and separate approval. A signed upgrade and a recovery test require separate qualification.

## Preview 42.9 · 2026-12-27T13:37:56Z

**Next decision** · Correct the interrupted SSH change with remote login already running. Retest both starting states, then independently review the corrected build before a physical trial.

When SSH starts out running with startup off, stop setup before the final marker and check the process and startup setting immediately and after a restart. Keep the service identity checks. Restoration after shutdown does not resolve the failure to restore the setting immediately. Repeat the same test with SSH initially stopped. Run individual boots before a separate timing stress test. Keep the [tested files](PROJECT-STATUS.md#preview-429-test-record) unchanged during review.

**Suggested request** · Fix the additional SSH recovery issue and test both SSH starting states on the virtual Pi. Keep the working card and live accounts unchanged.

Earlier requests to fix the four issues and the temporary warning are complete for the local candidate. No physical trial or software release is approved.

## Preview 42.8 independent review · 2026-12-27T12:53:38Z

**Next decision** · Fix the four findings on a local candidate, starting with the Filen pause. Repeat the failure cases and the virtual Pi restart checks before any physical trial.

1. Protect an accepted pause during update recovery. Verify both the paused and normally running cases.
2. Preserve Guardian after setup has recorded success. Verify service cleanup now and after a restart, including the case where SSH was already running.
3. Clear stale laptop results after failed checks, keep real SSH warnings visible on Home and check that successful setup does not briefly report a failure.
4. Repeat the [review cases](PROJECT-STATUS.md#preview-428-independent-review) and fresh virtual installation on matching artifacts. Keep signed upgrade, rollback and hardware qualification separate.

**Suggested request** · Fix the four Preview 42.8 review findings, correct the temporary SSH warning and test the next preview on the virtual Pi. Leave the working card and live accounts unchanged.

The earlier request to run the independent review has been completed.

## Preview 42.8 · 2026-12-27T12:36:56Z

**Next decision for the owner** · Review the matched 42.8 kit and unbooted image, including interrupted SSH changes and when Accounts unlocks.

1. Check the [test record](PROJECT-STATUS.md#preview-428-test-record) and confirm the reviewer has the same artifacts.
2. Review the three corrections, including starts interrupted before completion and earlier success records that no longer apply.
3. Use the findings to decide whether to authorize a supervised test on a spare card. Keep working cards unchanged. A signed upgrade and rollback require separate evidence.

**Suggested request** · Run the independent security and data integrity review of Preview 42.8 using the local kit and image. Leave the physical Pi and cloud accounts unchanged.

The Manager draft and the local build are separate. Merging a documentation update does not ship the installer.

### Checks to repeat when setup changes

- Record the source, kit and image checksums together. Use separate disposable copies for normal setup and interrupted setup.
- On a clean boot, check both ways SSH can accept connections. Verify a previously running SSH service keeps its original process during successful setup.
- Stop installation before the final success record, restart and check the same drive is present, remote login is back to its earlier state and Accounts is still locked.
- On a successful restart, verify setup ran only once, services started and Accounts opened. Keep virtual test results separate from physical tests and cloud transfer checks.

<details>
<summary>Earlier records and decisions</summary>

## Current priority — December 8, 2026

- Manual Raspberry Pi cleanup completed.
- Native Filen automatic backup tested successfully.
- Rclone removed from the reference Pi.
- Website and Filen operate independently.
- Historical experiments preserved separately.
- Complete remaining functional qualification.
- Consolidate GitHub and refresh Trail-Code.
- Complete the existing unified installer.

See [Consolidated baseline](CONSOLIDATED-BASELINE.md).

Earlier entries below are historical.


## Current — combined candidate accepted; exact-head owner merge decision

The fixed Codex reviewer accepted tree `f24a9db463598ec386cce9d3435a9b2c6847b354`; source, pinned fixture metadata and all11hardening hashes verified. Publish the accepted candidate and factual receipt, then request the two final remote heads as one ordered merge package: PR6 first, ancestry check, retarget/check/merge PR7. Parent alone remains incomplete. No third correction loop, no Pi deployment. Then resume the existing bounded offline installer milestone. Earlier pending/current sections below are historical.


## Current — final integration candidate awaits primary review

The bounded correction is complete:27distinct Python methods, Bats9 and native persistence passed. Review the exact combined candidate once; no third implementation loop. If accepted, publish corrections and request owner approval for the two exact PR heads in order. Parent PR6 alone retains the reported issues; corrected integration requires dependent PR7. Pullfrog prior-head COMMENTED and CodeRabbit runSUCCESS are not approval of new corrections. See SUPPLEMENTARY-REVIEW.md. Earlier pending/current sections are historical.


## Current — ordered integration preparation

PR6 b180ee7 precedes PR7 ba228660. Primary source hashes match accepted candidates. Complete supplementary review, then request owner approval for ordinary merge of PR6, ancestry verification, retargeting PR7 to main and final checks before PR7 merge. CI absence and bot draft skips are not approval. See [integration readiness](INTEGRATION-READINESS.md). Resume the existing offline installer floor after consolidation; all nine [future features](FUTURE-FEATURES.md) remain deferred. Earlier current/pending sections below are historical.


## Current — owner approved dedicated hardening draft publication

Independent review1accepted the scoped ten-call source candidate. Ownerapproval
covers onecommit/push/dedicateddraftPR basedon readinessPR6 only; no merge, installation
or installerdevelopment. ActualPR/head/checkevidence is recorded aftercreation in
GitHubmetadata. Allsource/tests/candidatepins unchanged; only approvalreceipt added.
Earlier pendingapproval entries below are historical.


## Current — hardening accepted; draft code-publication decision next

The separate fixed Codex reviewer accepted the ten-call candidate, not a Pi install.
54distinct worker tests passed; independent6passes/1temporaryfixtureblocked.
Only code-publication approval is requested now: dedicated draftPR dependent onPR6,
no merge/install/installer implementation. No further tests/reviews are needed for
this factual review receipt; previous pending entries below are historical.


## Current — ten-call local hardening candidate awaits code review

The reporting-only assessment publication is complete in PR6 at b180ee7.
The new isolated hardening candidate changes ten direct executable selections and
required candidate hashes only; 54 distinct synthetic/regression tests passed.
Fixed independent code review is next. Source publication requires separate
authorization; no installer implementation or Pi changes have occurred.
Earlier pending report/publication entries below are historical.

## Current — local executable-path candidate awaits review

Updated 2026-12-07T11:56:37.536946Z. Coordinator: independently review the exact staged candidate and its seven focused tests plus47existing regressions. Suggested owner prompt after acceptance: Review the focused hardening result before defining installer development scope. No code publication or installer execution is currently authorized. See [focused report](EXECUTABLE-PATH-HARDENING.md).

## Current — owner approved reporting-only publication

The owner approved publication of the seven documentation files after both checks
completed. Formal reporting-only BLOCKED verdicts are preserved; no independent
publication acceptance or third review is claimed. All233dispositions are unchanged.
No code, tests, scans or Pi operations. Return to the existing spare-SD installer
roadmap; report approval itself grants no hardware or production authority.
Earlier pending owner/review entries below are historical.


## Current — assessment and both checks completed; owner publication disposition

All233findings are triaged; substantive ledger/source checks passed. Both review
verdicts withheld publication on reporting wording. The coordinator now records
completed review2 truthfully; independent publication acceptance is not claimed.
The2/2review budget is consumed; no third loop. Exact reporting-only publication
awaits owner disposition. No source changes, rescans, tests or Pi actions occurred.
Earlier pending-confirmation entries below are historical.


## Current — triage complete; reporting correction awaits final confirmation

Independent review1 confirmed all233dispositions and targeted source context.
Publication was blocked only by stale commit/task/blocker labels; these are now
corrected. Final confirmation2/2 is next, without repeat scans or source changes.
Then publish the report and prepare the existing installer scope. Older future-triage
entries below are historical; ten PATHtrust findings remain unresolved.

## Current — static findings triaged; independent confirmation pending

All233retained public-source diagnostics classified exactly once in48groups:
0confirmed diagnostic-backed defects,74contextual warnings,75style/maintainability,
74test-only,10needing launch-PATH evidence. No new scan/test/fix or Pi operation.
Independent confirmation precedes publication. Then prepare existing spare-SD
installer scope; no implementation/hardware/release approval is inferred.
Maximum safe local44counterpart coverage is closed with exclusions.
See [assessment](STATIC-FINDINGS-ASSESSMENT.md). Older next actions are historical.


## Current — maximum safe local coverage accepted; static findings next

The44counterpart historical view and coverage matrix passed final bounded provenance
verification2/2.25Python files are indexed;19supporting counterparts are present but
not parsed. Fiveknown deployed variants and unclassified extras remain excluded.
Current-device completeness is unknown. Metadata/checksum investigations are closed;
no new Pi reads or source export are planned. Next: read-only assessment of retained
Ruff/Bandit findings on unchanged sanitized public code, not fixes or installer execution.
Earlier next-step/approval-pending entries below are historical.


## Current — approved metadata collection succeeded; source coverage partial

At2026-12-07T04:48:51Z, the reviewed R3one-shot succeeded across three roots:
51entries scanned,17known-path exclusions,28additional regular entries/sixdirectories.
Two directories match a cache-name pattern;28regular entries/fourdirectories remain
unknown. Names and contents were not exported. This is tentative metadata classification,
not complete deployed-source inventory or indexing. No new protected reads/source
export/Pi changes. Operation consumed once; no replay. Next assess the smallest safe
source/privacy disposition; any elevated access needs exact owner approval. Earlier
pending-approval/review paragraphs below retain their historical preparation context.


## Current — DSI collection approval pending

Final independent review2/2 accepted corrected candidate tree5ba586d3 and R3package
for requesting ONE unprivileged metadata-only collection. Owner approval is pending;
no connection, protected read or source export occurred. Rejected R2 stays blocked,
correction2/review2 exhausted. Metadata categories do not establish source eligibility
or complete deployed coverage. Older next-step entries below are historical.

## Published readiness draft

[PR #6](https://github.com/rtariq2015/cloudstick-direct/pull/6) contains the reviewed
ShellCheck/Bats and existing-agent source, sanitized device baseline and current
limits. Source candidate95d6a6754e66be13c351f9802c49c6fd9ec10c4a matches accepted
tree7c43c63e4d7e01de9155d95c84e1c61cf26baed1. CodeRabbit did not review the draft;
no hosted Actions/check runs were observed; Pullfrog was not invoked. Owner merge
approval is required. Next prepare the existing spare-SD installer scope; no Pi or
application changes, automatic merge/release/deployment or repeated old audits.

## Latest — consolidated verified readiness draft

ShellCheck/Bats configuration and SSH readiness are consolidated with the bounded
device baseline and explicit DecisionGate/Fleet/Gitleaks limits. See
[verified readiness](VERIFIED-READINESS.md). No new Pi/application/Gitleaks operation.
Prior dated preparation/blocker entries below are historical where superseded.

## Latest — bounded device baseline collected

Collection succeeded at2026-12-07T02:24:21Z. Of49selected files,38match GitHub,
5match known deployed/original receipts,6remain protected; none missing. No
unaccounted readable difference after retained-receipt reconciliation. Twelve
selected units were nonfailed. Unknown shallow entries remain unclassified.
See [baseline and limits](PHYSICAL-DEVICE-INTELLIGENCE.md) and
[structured measurements](DEVICE-BASELINE.json). Earlier SSH255 records below
are historical; no new connection is needed now. Next prepare the existing
spare-SD installer scope; preserve coverage gaps and production boundaries.

## 2026-12-07 — Physical device collection access blocker

ShellCheck/Bats and the bounded read-only collector are independently accepted.
All49 GitHub source references are verified at main d5923fce98144333bfbabea52fdefd039aaac335.
One-shot SSH exited255 without a validated device report; cause unknown in sanitized
evidence. Preserve the consumed receipt; do not replay. Restore existing trusted SSH
access without changing keys/trust/network/production settings; record any replacement
invocation separately. Inventory and health remain unknown. Fleet integration is
unsupported; Gitleaks inactive. See [disposition](PHYSICAL-DEVICE-INTELLIGENCE.md).
No installer implementation, commit or push occurred.

## 2026-12-07T00:50:07.938737Z — Integration audit finalized

**Focused audit complete.** Main Trail is independently accepted and fresh:59files/816nodes/2102edges; skeleton/callers retrieval works. [Consolidated state matrix](INTEGRATION-STATUS.md) distinguishes installed/enabled/configured/operational/automatic. Five tools remain operational in retained environment; GitHub connector works, standalone GitHub MCP/Context7/Serena remain unconfigured as current duplicates. Optional panel/editor smokes are limited; no teams/queue/cloud actions. Historical Pullfrog workflow success did not mean approval (approval check FAILED); CodeRabbit PR5check SKIPPED. Final reporting check confirmed prior corrections, found inherited commit-label wording, and coordinator corrected it against Git metadata under the standing factual-report rule; no third review claimed. No Pi/app/global change or old-suite rerun.

## 2026-12-07T00:46:17.016241Z — Focused integration state audit

Main Trail configuration independently **ACCEPTED**:59files/816nodes/2102edges, freshness/status/skeleton/callers/source binding verified. [Integration matrix](INTEGRATION-STATUS.md) separates installation, enabling, project configuration, bounded operational checks and automatic usage. GitHub connector works; standalone GitHub MCP/Context7/Serena are absent and not justified duplicates. Optional4panels/syntheticSQLiteeditor loads passed within narrow limits; Ensemble not invoked. Historical Pullfrog workflow/check succeeded but approval-verdict check **FAILED**; latest CodeRabbit PR5check **SKIPPED**. Reporting wording and canonical recording are corrected; final reporting confirmation pending. No Pi/application/global permission change, new paid integration, or unchanged test-suite rerun.

## 2026-12-07T00:29:23.642123Z — Tooling merged into main

Owner approved and [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) merged normally at **2026-12-07T00:28:18Z**, merge `b068d5f1b8c3b453ec1f8f5830fde7db34d57ff4`. Main is synchronized and tooling/config/tests match accepted commit9898ce1/treee4f16da9. Persistent automatic task-selection rules are now on the default branch; reuse the retained tooling-worktree environment instead of reinstalling it. Fresh checkouts require explicit local setup once. Existing ten tooling tests, fresh-process16-version/desktop-mobile checks and independent fresh-session review remain valid; no unchanged tests rerun for this merge/report. CodeRabbit check SKIPPED, Pullfrog not invoked; no bot approval inferred. No Pi/application/global configuration changes. All prior retry counters and limitations remain. No approval pending for tooling; next proposed scope is the existing fresh installer for a spare SD card.

## 2026-12-07T00:24:24.378821Z — Development tooling setup accepted

**Configured and independently accepted for draft publication.** Five isolated tools (pytest/Hypothesis/Ruff/Bandit/Playwright),16hash-locked packages, persistent stage/task rules and6fresh-session scenarios are ready in the tooling worktree. Corrected tests10pass; fresh processes resolve16versions, rerun the same10tests and pass desktop/mobile offline smoke. Independent final review2/2 accepted commit9898ce14d97e6814069edfb844be12da0884203b/treee4f16da905e2fd69f7a9fbe558cf8f1ebc978071 with no blockers; prior three guard findings corrected. Existing87passes/one root-only skip and scanner133/100 baseline findings remain separate. No Pi/application/global configuration changes. Fresh-process/new-reviewer-session persistence passed, not an actual Orca restart or OS-enforced automation. [Draft PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) awaits owner review and merge approval; current-head hosted bot approval is not claimed. Retain the topic worktree/environment; default branch receives rules only after merge. Next owner prompt: “Review PR #5 with me.”

## Tooling guard correction candidate — 2026-12-07T00:13:35.872694Z

Fixed review1 BLOCKED tree132a429d on overflow verdict, inherited pytest overrides and optimized-Python wheel hash guard; six task-rule recovery passed. Implementation2/2 corrects all three locally: original focused reproduction3failed/6passed, corrected10passed, controlled fresh environment and desktop/mobile smoke passed. Ruff defaults133/Bandit100 findings retained, zero scan errors; no app suite rerun, dependency refresh or Pi action. Fixed review2/2 of the final staged tree is next; no automatic third cycle, commit or push. Earlier six-test candidate and pending-review entries remain historical. See DEVELOPMENT-TOOLS.md and TOOLING-EVALUATION.md.

## Durable tooling policy candidate — 2026-12-06T23:58:36.657610Z

CD-DEVTOOLS-20261206 completion amendment: AGENTS/policy document automatic task choices, explicit roles, evidence deduplication and selected existing integrations. Wrapper resolves local tools from any directory, fails closed for unknown commands/missing environment and keeps caches local. Controlled fresh processes passed locked-version validation, six tooling tests and desktop/mobile synthetic smoke; allowlisted global config hashes unchanged. This is not an Orca restart or platform enforcement test. Historical87application passes/one root skip retained without rerun; HTTP remains installed. Independent fresh fixed reviewer must recover six scenario choices from project instructions and review the exact staged tree before coordinator publication. No worker commit/push, Pi or global configuration change; prior counters retained. See DEVELOPMENT-TOOLS.md.

## Local tooling candidate — 2026-12-06T23:53:20.152358+00:00

CD-DEVTOOLS-20261206: isolated five-tool environment and hash-locked synthetic tooling candidate on rtariq2015/devtools-optimization, base f24516fc. Existing87passes/one root skip; properties2pass; desktop/mobile smoke passed. Ruff133/Bandit100 baseline findings retained. Independent tooling review and coordinator draft publication remain next; no worker commit/push or Pi action, no old budget reset. Prior cooperative HTTP remains installed. See DEVELOPMENT-TOOLS.md.
# Next steps and priorities

## 2026-12-06T23:44:23.037228Z — HTTP installation complete

**Cooperative HTTP is installed.** Owner manual checksum-verified installation returned INSTALLED and retained backups. Separate unprivileged read-back at **2026-12-06T23:43:17Z** matched both installed hashes to the receipt, passed syntax, confirmed original folder permissions and website active/running with expected HEAD401/authentication challenge. Only the website restarted; USB, storage image, mounts, network, Funnel and credentials were unchanged. Selected-file verification is not authenticated-download, timing fault-injection or full hardware acceptance. Connected/writable USB residual risk and cooperative HTTP exclusions remain. Earlier failed updater packages/rollback and all counters are preserved; no new application test suite was run for this report. CodeRabbit prior draft skip/Pullfrog non-invocation remain unchanged; fixed source and scoped helper reviews supply the recorded acceptance. No active PR; PR4 merged. Next proposed work is bounded completion of the existing fresh installer for a spare SD card, then separately approved qualification/release. Suggested owner prompt: “Let us scope the existing installer for a spare SD card.”

## 2026-12-06T23:38:35.677091Z — Manual read-only patch validation next

The cooperative HTTP source is merged in PR #4 but **not installed**. The latest updater attempt rolled back before replacement publication and restored metadata. A dated read-only snapshot at 23:11:05 UTC found original source hashes, private permissions and active website/expected HEAD401. Owner-provided checks then identified one mismatched patch containing unnecessary unchanged UI context. The narrowed patch passed fixed review; a diagnostic-only warning containment correction independently passed 31 mocked checks. Two reviewed diagnostic files were privately transferred with checksum verification. Next: owner runs the supplied **read-only in-memory transformation check**, then coordinator assesses installation readiness. No consumed updater replay; no USB, network or credential change. Test/review evidence remains synthetic, and current health after dated observations is unknown. CodeRabbit prior draft skip and Pullfrog non-invocation remain unchanged; no fresh bot approval. Existing owner continuation and all prior counters persist; no new approval requested.

Accepted R11 fresh private upload completed with validated receipt and reached the actual sudo password cue. Owner authentication is pending in the fresh terminal. Application installation is NOT yet confirmed; no success receipt. Private staging file only has been created by this retry so far. Repaired bundle passed independent confirmation; previous consumed attempts preserved. USB/network/credentials unchanged.

Next: Enter Pi account sudo password only at active cue in fresh terminal, then coordinator validates receipt and scoped verification; no typing after STOP or blind replay.

Use CloudStick update — fresh password terminal only. Keep password out of chat; no characters appear while typing, press Enter once.


## CD-PDI local preparation — 2026-12-07T01:42:58.671722Z

ShellCheck0.12.0 and Bats1.14.0 are installed in the retained native prefix, configured explicitly for this topic checkout and functionally verified in fresh processes. Bats9 synthetic contracts remain unchanged; they do not implement or validate an installer. Eleven tooling tests and six focused private collector/comparison tests pass. Initial tooling run found the checkout browser binding absent (10pass/1fail); reusing the existing approved browser cache resolved it, then11passed, without download. Previous five-tool guards/configuration remain; global configuration allowlist hashes unchanged.

Prepared private fixed49path hash/shallow-metadata/health package; no source export, app import/execution, privileged operation or live collection. Dated installed hashes are references, never current health. Exact GitHub main SHA/file comparison awaits coordinator read-only verification. Fleet1.5.1 required safe Pi integration unsupported per fixed architecture assessment; no Fleet config/pairing or adapter added. Independent review pending; no commit/push/merge. Gitleaks removed from active roadmap by owner; retained inactive privately, never invoked or made a publication gate. Existing installer roadmap remains proposed and unimplemented.

Next: coordinator independently reviews exact staged tree and private package; resolves GitHub main comparison, then considers bounded read-only collection under current milestone authority.

## 2026-12-07T03:54:57.280220+00:00 — Deployed-System Intelligence local candidate

Local tooling/tests and index-selection rules prepared against PR6baseaeff4085.
38dated and5historical public-equal blobs reconstructed;6excluded.
No new Pi access or application/installer edits. Independent review, bounded transport
adapter and exact metadata-package approval remain coordinator work. See
[coverage and limits](DEPLOYED-SYSTEM-INTELLIGENCE.md). Prior reports below retain
their historical scope; no new bot/independent approval or publication is claimed.

## 2026-12-07T04:01:13.164200Z — DSI preparation dependencies completed locally

Tentative metadata categorization now excludes exact original49paths from additional
counts; names/contents stay private and categories never establish source eligibility.
Private pinned one-shot adapter reuses accepted drain/resolver, verifies offline,
and consumes a receipt before any connection; no live operation occurred.
9metadata and9adapter tests passed; initial9results and unchanged snapshot/index
evidence retained. Coordinator independent review and exact owner package approval
are next; no publication/SSH/auth probe, source export, app/installer change or retry reset.
The initial Trail background-upkeep uncertainty remains. See
[coverage](DEPLOYED-SYSTEM-INTELLIGENCE.md).

## 2026-12-07T04:11:18.936985Z — DSI review1 blocked; correction2 awaits final review

Review1/2 BLOCKED exact tree9d898d9badf7f5fbea128830d80e997926d55f83 and R2package
for swallowed deadline and detected-entry-change success propagation. Correction2/2
propagates deadline to main failure and preserves changed/unavailable root states.
7new regression methods passed, including10deadline-phase subcases and original-defect
reproductions; previous adapter/snapshot/index evidence reused. R3package and corrected
candidate await coordinator review2/2; no third automatic cycle or owner execution
approval implied. No source export, Pi/socket/auth operation, publication or app/installer
change. Snapshot43 remains mixed-date public reconstruction; initial Trail upkeep
uncertainty retained. See [scope and limits](DEPLOYED-SYSTEM-INTELLIGENCE.md).

## 2026-12-07T05:06:04.306149Z — Maximum safely eligible LOCAL historical view44

Added only the already-identified old public maintenance blob with per-file commit/date;
existing43source bytes preserved.44public mappings=38dated+6historical;5deployed variants
excluded. One necessary refresh passed:25Python files/312nodes/967edges;19nonparsed
counterparts present. Freshness, six maintenance functions/nine imports/caller relations
and existing backup query verified; prior tests reused, no broad tests/scanners.
Current-device coverage remains partial; unknown28regular/fourdirs and2tentative caches
stay ineligible. Stopped checksum preparation stays stopped; no Pi/auth/network/source
export or app/tool/test edits. Coordinator verify provenance/reporting, then requested
read-only Ruff/Bandit assessment; no fixes/installer implementation inferred.
See [coverage](COVERAGE-MATRIX.md) and [planning-only3component proposal](SOURCE-ACQUISITION-PROPOSAL.md).

</details>

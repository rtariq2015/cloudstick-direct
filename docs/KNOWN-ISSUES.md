# Known issues and evidence gaps

## CloudStick dev24 and Link dev20.17 offline kit · 2027-01-02T12:28:06Z

The dev24 kit still needs physical testing. An upgrade preserves a disabled reporting schedule from dev23. Confirm the setting on the target before relying on periodic reports. Recovery after an interruption does not establish support for downgrading a confirmed release. The earlier Link can show *Unknown* for a more specific Guardian warning.

## Shared Guardian reporting and consolidation review · 2027-01-02T11:40:47Z

The earlier dev23 and Link dev20.16 packages still use the older reporting rules. The new templates need a separate integrated build, update and rollback test. Live Funnel, Filen transfers, USB and Pi performance remain unverified for this candidate.

## Guardian reporting and service recovery review · 2027-01-02T05:13:34Z

Link can show a successful Guardian exit when a check reported a problem. A cached result can remain visible for nearly 20 minutes after collection stops. Both were reproduced with simulated inputs. No website outage was established on the Pi. See [offline evidence and limits](SERVICE-RECOVERY.md#evidence-and-limits).

## Guardian reporting restored · 2027-01-02T05:04:12Z

The missing report was resolved on the checked Pi. Startup registration was verified on disk. A physical reboot, a new installation with this fix and end-to-end backups were outside this check. Link can show Checking while a run is in progress.

## Guardian verification · 2027-01-02T02:18:49Z

The replacement login is approved. The terminal was waiting for local sign-in at the last check. No new Pi change was confirmed.

## Guardian status reporting · 2027-01-02T00:21:39Z

Reporting is off on the checked Pi. A replacement login awaits owner approval. No new card image was published or flashed. The installer change has local test coverage only. No physical reboot, backup transfer or public download was tested.

## CloudStick Link dev20.16 · laptop and Check Pi · 2027-01-01T23:49:58Z

Guardian was scheduled, but Link had no recent result. The paired diagnostic summary had no collector reading within 20 minutes and no Guardian result. This does not establish a Guardian failure. No real backup, download or Pi installation was tested.

## Link dev20.16 · manual sign-in · 2027-01-01T23:15:52Z

Password sign-in now comes first when both methods are available. A saved login still uses the laptop password manager. No physical sign-in was tested with dev20.16. A fresh card still needs its own verified identity. The lab reproduced the symptom. The earlier physical terminal did not record its precise failure reason.

## Link Updates · verified version check · 2027-01-01T23:03:18Z

The standard terminal closed before confirming login. Its exact cause remains unknown. A direct password check worked. Fresh pairing still requires a separate SSH trust step. This check did not test installation, rollback or file backups.

## Link Updates · fresh card identity · 2027-01-01T22:55:31Z

Live software versions and update eligibility remain unconfirmed. A version check does not test an installation, backup or restore. No release, drive operation, password storage or Pi configuration change was made. Automatic pairing alone does not provision the update identity.

## Dev23 with Link Updates · verified spare and laptop · 2027-01-01T22:04:52Z

Physical first boot, pairing with the fresh card, real backups and a live Pi update through Link remain unverified. The virtual Pi had no network. No existing running Pi was accessed.

## CloudStick Link Updates · phases 1 and 2 · 2027-01-01T20:48:54Z

Simulated GitHub metadata, release authority, USB and login. The virtual Pi had no network. No live GitHub update, real Wi-Fi or Tailscale transfer, physical power cut or hardware qualification. The dev23 card still needs the matching updater for this control. The check still depends on a compatible verified public Pi release. Publishing only a laptop installer does not provide a Pi update. Earlier drafts and devices were left alone. See the [Updates guide and test record](../release/link-updates/README.md).

## Link dev20.14 installed and verified · 2027-01-01T19:24:57Z

The website controls were checked with simulated communication only. First boot and end-to-end pairing on the physical dev23 card are still unverified.

## Dev23 spare card verified · 2027-01-01T19:04:22Z

Readback verified the written image only. It did not test unused capacity or boot the Pi. Live services, USB operation and backups have not been tested on this installation.

## Dev23 fresh installation preparation · 2027-01-01T18:24:18Z

The local dev23 source image passed its checks. A physical installation still needs Imager verification and a successful first boot. Writing an image erases the selected card.

[Dev23 image and test results](../release/dev23/README.md)

## CloudStick OS dev23 and Link dev20.14 package tests · 2027-01-01T17:51:30Z

The upgrade started from a clean dev22.1 desktop with the dev22 helper. Other combinations, real USB, sign-in, public DNS and Filen still need separate verification. The emulator showed printer and CPU driver warnings. The laptop rollback reinstalled the saved package explicitly. The generic virtual trial fixture still targets older versions. One optional native-tool check skipped.

[Build and test results](../release/dev23/README.md)

## Website name and shared address preview · 2027-01-01T15:39:27Z

The virtual Pi used simulated network replies. A real Tailscale name change, certificate issue and public verification remain untested. The earlier installers lack these changes. A stale Link reading needs Check now. An interrupted or unrecognized change requires review before retrying.

[Website name guide](WEBSITE-NAME.md)

## CloudStick OS dev22.1 fresh installer · 2027-01-01T14:38:58Z

The progress fix now ships in the private dev22.1 image. Previously written cards keep their original screen. The virtual test used simulated delays and status gaps. The exact cause of the earlier physical pauses remains unconfirmed. The emulator reported two printer startup errors with printing disabled in the test harness, plus a CPU frequency driver warning. None came from a CloudStick service. Hardware timing, real accounts and public access still require separate checks.

[dev22.1 test report](../release/dev22.1/README.md)

## CloudStick installation progress after restart · 2027-01-01T13:54:12Z

The revised screen was tested on a virtual Pi alongside the dev22 installer. It has yet to ship in a versioned package. A gap in progress readings can explain the disappearing bar. The reason for any specific pause on hardware is unknown. A genuine error still requires attention. No reinstall is needed solely for this display fix.

[Progress tests](../device/cloudstick-os/image/card/test_setup_gtk.py) · [Test record](PROJECT-STATUS.json)

## Spare card verified for dev22 · 2027-01-01T13:11:55Z

The readback covers the image region. It does not test the remaining card capacity or confirm that the Pi has booted. Physical performance, USB, account pairing and live backups remain unverified for this card.

## CloudStick dev22 and Link dev20.13 combined virtual Pi test · 2027-01-01T13:01:49Z

The staged updater originally omitted its own version from its install checks. The corrected dev20.7.1 passed a same-version reinstall. No hardware, live GitHub release, Wi-Fi outage, public site or real Filen transfer was tested for this build. Other source versions and real power loss remain unverified. Both virtual images showed two print service warnings with printing disabled in the lab. Earlier damaged-copy retention and overlapping network probe design questions remain open.

[Combined virtual Pi report](../release/dev22/README.md).

## CloudStick To Go and Link reliability and speed review · 2027-01-01T12:18:27Z

The earlier AutoTimers image does not contain these refinements. Real Pi performance, live publishing and real Filen transfers remain unverified for the candidate. Do not reuse the old package version for distribution. The [refinement report](SYSTEM-REFINEMENT.md) also covers damaged-copy retention and separate network checks.

## Automatic Wi-Fi recovery and clock checks after setup · 2027-01-01T11:48:28Z

First commissioning halted at a duplicate card mount. Used guest memory for the simulated time response and resumed from the untouched prepared copy. The card safety check remained in force. This was an isolated ARM64 test with a simulated drive and simulated network time. It did not test real time servers, a physical Wi-Fi outage or a cloud backup. The website still relies on the clock report, which can be missing while offline or before the first check. Two printer service warnings also occurred in the earlier virtual baseline.

## Wi-Fi restart readiness and clock diagnostics · 2027-01-01T11:23:58Z

The earlier dev21 card leaves Wi-Fi recovery off. The newer local installer enables it after setup. The clock timer is a separate option. The website can miss working network time when its fallback report is absent. Public setup changes labels and the website address, so the original file digest alone cannot identify a configured copy.

## CloudStick Link dev20.12 laptop verification · 2027-01-01T11:11:13Z

The website diagnostic for automatic recovery checks Guardian. It cannot establish whether automatic restart after Wi-Fi loss is enabled. The fallback clock timer is separate from normal time synchronization. A missing fallback result alone cannot establish a wrong system time.

## Automatic Wi-Fi recovery after setup · 2027-01-01T10:54:23Z

The first simulated outage produced an unconfirmed restart request. The second test lacked a service fixture and correctly blocked before a restart. With the missing fixture restored and all nine services checked, the approved offline repeat verified a restart, lockout through continued loss, a preserved backup queue, a manual guest restart and a persistent opt-out. No physical radio, USB controller, online backup or live Pi check. The virtual Pi uses simulated network conditions and storage. The two printer service warnings also appeared in the prior baseline.

## Spare card verified · 2027-01-01T10:22:40Z

The spare card passed a full write and readback. First startup on a physical Zero 2 W is pending. The earlier virtual test does not establish physical Wi-Fi or USB behavior.

## Spare-card image verification · 2027-01-01T10:04:03Z

The local dev21 image passed the virtual fresh install. The published downloads and draft image are unchanged. The isolated guest still reports two printer unit failures while printing is masked, as in the prior guest. Physical Wi-Fi recovery, USB and Link still need testing. Automatic restart stays off by default. Boot confirmation can be delayed until the next recovery check. See the [spare-card build notes](../device/cloudstick-os/recovery/README.md#wi-fi-disconnects-and-restart-pi-in-link).

## Wi-Fi recovery and Link corrections · 2027-01-01T01:44:11Z

The [three review findings](WIFI-RECOVERY-RECHECK.md) passed local regression checks. An exceptionally slow or changing file can still delay a restart. Physical radio and USB behavior remain unverified. The first guest run exposed early timer activation. The corrected package was disabled on first boot and started only when requested in the second trial.

## Corrected Wi-Fi recovery and Link review · 2026-12-31T23:59:35Z

The [corrected package review](WIFI-RECOVERY-RECHECK.md) supersedes the earlier local assessment. Offline upload retries can keep slow file checks from finishing. A failure before restart can block later requests for the rest of the boot. Link cannot distinguish missing or unreadable history from an empty list. All three reproduced with synthetic data. The USB drive safety fix passed the reviewed cases.

## Wi-Fi recovery and Link fixes · 2026-12-31T23:49:23Z

The [original five findings](WIFI-RECOVERY-REVIEW.md) passed local regression checks. The first guest run blocked safely during startup. The second passed after allowing startup to settle. The exact cause of the first delay remains unconfirmed. A lost reply can intentionally hold backups until a verified boot. File cancellation takes effect between reads. See the [restart safety and recovery guide](../device/cloudstick-os/recovery/README.md#wi-fi-disconnects-and-restart-pi-in-link). Physical recovery remains unverified.

## Wi-Fi recovery and Link review · 2026-12-31T23:30:11Z

A late USB attachment may allow host writes during shutdown. A refused restart may leave the backup worker stopped. A slow file can exceed the checkpoint deadline. Manual restart requires prior history and a failed refresh can display old history as current. All five were reproduced under synthetic conditions. No physical file loss was observed. See the [Independent Wi-Fi recovery review](WIFI-RECOVERY-REVIEW.md).

## Wi-Fi recovery and Restart Pi · 2026-12-31T23:24:16Z

A virtual radio or USB reading cannot establish physical recovery. The timer requires matching components and explicit activation. A mounted, suspended or uncertain drive prevents automatic restart. A long file verification can delay it. The cause of any earlier physical outage remains unknown. Two ancillary development-tool runs encountered different local path errors. No final independent release review has run.

## Wi-Fi recovery and event history review · 2026-12-31T22:49:47Z

The most recent 24 sampled events can omit earlier changes and the reasons for automatic recovery decisions. A successful Guardian check does not establish Wi-Fi or backup success. No device history was collected.

## Setup draft installer · 2026-12-31T22:05:02Z

The draft installer now matches the public Link release. Physical verification and distribution review of the setup pair remain pending.

## Release draft cleanup · 2026-12-31T21:58:29Z

The remaining setup draft contains an earlier Link build than the public laptop release. Use the [public Link download](../README.md#downloads) on the laptop. Physical card testing is still pending.

## Download guide published · 2026-12-31T21:50:00Z

The public walkthrough is available. A fresh installation on a real spare card remains unverified. No new hardware failure was observed.

## Download guide and Raspberry Pi Imager · 2026-12-31T21:43:50Z

The 42.16 image passed first start, setup and restart on an offline virtual Pi. A fresh installation on a physical spare card remains untested. The public release marked Latest serves the Pi updater and includes an earlier Link installer. Use the [laptop download](../README.md#downloads) for the current version.

## Link dev20.11 main page verified · 2026-12-31T20:23:48Z

The main-page download is current. A later in-app installation, clean Linux installation and recovery from interruption still need separate testing.

## Link dev20.11 published · 2026-12-31T20:13:28Z

The public installer now matches the installed version. The app verified it live. Testing the offer with a simulated lower version did not install a later build. A real later update, clean Linux installation and interruption recovery are still unverified. Until PR #18 merges, use the [Link release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-link-20.11) directly instead of the old main-page button.

## Link dev20.11 installation · 2026-12-31T20:02:02Z

Real desktop approval and a local upgrade have now passed on one Linux laptop. GitHub still offers an older build, so installing a newer release directly from GitHub remains unverified. Recovery after an interrupted installation and a clean laptop installation remain separate checks. No automatic rollback is claimed.

## Link dev20.11 · 2026-12-31T19:53:56Z

The older public release cannot demonstrate a live upgrade to a newer build. Tests used a real package and simulated authorization and activation. Desktop authorization, actual installation, recovery after interruption and a clean Linux install remain open. The pre-install guard checks the package status file and pending journal, with other package-manager metadata outside its scope. There is no automatic laptop rollback. Keep the prior installer available. No Pi, account or download changes were made.

## Spare-card and Link checks · 2026-12-31T18:10:38Z

No spare card was available. Two isolated package installation attempts stopped on file ownership. Unpacked app and installed desktop tests do not establish clean OS installation or real Pi connectivity. No live Pi or cloud activity.

## CloudStick 42.16 · Two setup downloads · 2026-12-31T17:21:22Z

The exact image has passed an offline virtual installation and restart. Physical USB, hardware startup, account sign-in and cloud transfers still need spare-card checks. The Link installer matched a previously tested package. A separate unpack check preserved a sample pairing and confirmed that the package includes no local USB permission. A clean laptop test remains. Only the older Link dev20.2 is currently public. Retain the existing update assets and URLs.

Check redistribution rights before making the image available to everyone. Keep the setup draft separate from GitHub’s latest signed release. Recheck the paired setup guide and download links on the release commit.

## CloudStick Link dev20.10 · Automatic USB mounting · 2026-12-31T16:55:49Z

The extra permission is specific to the laptop account and enrolled volume details. Other apps under that account can request a mount for matching media. No file was written to test write access. This test does not cover other operating systems or a new cloud transfer. GitHub revision 10 contains Link dev20.2. The main guide still describes the public update as pending. The new Link and a fresh-card image are not in that release. The owner approved one laptop upgrade, the scoped USB permission, one safe eject if needed and one verified saved login for a guarded USB reconnect and mount test. No publication approval.

## CloudStick Link dev20.9 · Saved Pi login verified for USB · 2026-12-31T16:35:24Z

Other apps with access to an unlocked password manager could use the saved Pi password. A locked password manager can still ask to be unlocked. No saved-login installation of a real Pi update was tested. The physical result covers one laptop and one paired Pi. The owner approved the laptop installation, password manager storage, safe eject and a verified reconnect login. The owner separately approved one further login after the scan. No publication approval.

## CloudStick Link dev20.8 · USB reconnect verified · 2026-12-31T16:02:57Z

One paired laptop and drive were tested. The service checks do not verify a new upload or public download.

## Mounted USB eject verified · 2026-12-31T15:28:32Z

The mounted-drive check passed on the enrolled laptop and drive. The USB cable stayed connected. No new upload, website download or busy-drive test was part of this run.

## Link USB check completed · 2026-12-31T15:15:27Z

The live test covered a loaded drive that the laptop had already left unmounted. The combined unmount and eject path has simulation coverage only. No new file was created or checked in the cloud.

## Link USB check · 2026-12-31T14:30:01Z

A disabled button with no media confirms only the initial safety check. Password-free release of a loaded volume remains unverified.

## Link dev20.7 · 2026-12-31T14:20:32Z

The private rule covers matching removable USB volume details for one login. Other software under that login can request eject for a matching drive. A live loaded-drive test remains open. No general disk access was granted.

## Five-file check complete · 2026-12-31T14:01:39Z

This laptop required a permission prompt to finish ejecting the drive. Both download checks passed after release. Unattended eject remains unverified.

## Earlier check, now resolved · 2026-12-31T13:16:20Z

The laptop denied background eject. The timed check ended before the Pi reported a release. The upload and both download comparisons remain unverified.

## Existing Pi updater · 2026-12-31T12:31:47Z

Revision 10 is for dev18. The device already had matching dev19 apps from a private installation, so the updater did not apply that release. The old offer would report blocked on this private revision. No update for an existing dev19 installation was requested. Automatic installation remains off. The test covered the local website password challenge, backup readiness and a live GitHub check. It did not exercise public website downloads, a new Filen upload or startup after a reboot.

## Public existing-card release · 2026-12-30T22:09:37Z

The missing public release reported below is resolved. This release is for eligible dev18 installations using updater dev20.6. It does not include that one-time updater installer or a new SD image. The older tagged guide and repository front page predate release availability. Follow the release notes for download status.

During the pre-upgrade dev18 boot, the first backup listing reached its 45-second timeout. A scheduled retry completed in 8.6 seconds and produced a fresh listing for that boot. No failed CloudStick units remained. Two print-service warnings came from the virtual profile with printing disabled. The runner stopped during commissioning but the emulator continued. The saved log and partition checks confirmed clean completion. A test script name conflict stopped the initial timer rehearsal before installation. The correction affected the temporary test only.

The update plan expires on 29 January 2027 at 12:31:44 UTC. An isolated guest used captured responses, so this test does not establish hardware compatibility, continuous network access or the state of a physical Pi. The opt-in timer was started only for the guest trial.

[CloudStick revision 10](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10) · [GitHub verification](../release/README.md#github-release-verification) · [Published checksums](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-r10/SHA256SUMS)

## GitHub release protection and revision 10 · 2026-12-30T18:11:20Z

The repository setting is now enabled. The blocker is the absence of a published immutable CloudStick release. GitHub returned no regular latest release or proof for revision 10. The newest draft has Link, the guide and checksums. Its contents cannot update a Pi. The offline installation result does not establish that GitHub delivery works.

Revision 10 covers the dev18 to dev19 Pi apps. It expires on 29 January 2027 at 12:31 UTC. The public reader in updater dev20.6 needs separate initial installation and review. The latest source on GitHub does not yet include that local updater change.

[Release files](https://github.com/rtariq2015/cloudstick-direct/releases) · [How verification works](../release/README.md#github-release-verification) · [Update instructions](UPDATING.md)

## GitHub verification for public Pi updates · 2026-12-30T17:29:04Z

GitHub’s immutable release setting was off when checked. The public verifier requires an immutable release, the correct project, a valid GitHub signer, a supported starting version and an unexpired plan. Verify the first installer separately. Changes to GitHub’s signing authority require a reviewed updater. Older versions and private Link transfers retain their own requirements.

The upgrade used an offline simulated successor. Testing included real package installation and recovery, a simulated interruption and a reboot. Physical power loss, real CloudStick release downloads and live backup delivery remain untested here. Scoped scans reported 23 Ruff style findings and 19 low Bandit findings, with no medium or high Bandit findings. Independent migration review covered source only.

[Update guide](UPDATING.md) · [Test procedure](../device/cloudstick-os/image/virtual-pi/README.md#github-verification-with-dev206) · [Release checks](../release/README.md#github-release-verification)

## Earlier checks

The previous two-key public release steps below are historical.

## Release backup identity check · 2026-12-30T16:01:19Z

The December 11 backup receipt matches the retired publisher key by fingerprint and normalized public file checksum. The current publisher key was generated on December 29. Its creation record shows no completed backup. The old receipt cannot verify the current publisher or the independent approval key.

This was a records check. No private key was read, no cloud account was opened and no backup was restored. A copy elsewhere is still possible.

[Release checklist](../release/CHECKLIST.md#physical-test-preparation) · [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680`

## Preview 42.16 release check before physical testing · 2026-12-30T15:23:50Z

The publisher public key matched the release record and verified the signature on historical revision 8. The available secondary keys belonged to private testing or the virtual lab. Neither qualifies for public releases. No trusted production approval key, independently verified fingerprint or successful recovery check was found.

The dev18 to dev19 plan is only for a supported dev18 starting point. A Pi already on dev19 cannot demonstrate that upgrade. An older base image, a private trial file and a tools-only package are ineligible for release. No production image or signed update was produced.

Rebuild with both approved public keys, compare both builds, verify both signatures and repeat the virtual tests on the exact release files. Then request a spare-card test and recheck USB setup under load.

[Release checklist](../release/CHECKLIST.md) · [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680`

## Updater dev20.5 on new and existing virtual cards · 2026-12-30T15:06:24Z

A real second public verification key and its independently reviewed fingerprint are still missing. The public image build stops without them. The local tools-only package inventory does not provide production trust.

One concurrent setup run timed out during USB monitor registration before updater activation. One isolated retry from the saved setup point passed with unchanged packages and the original 30-second limit. The cause under load is unconfirmed.

The original dev18.1 tool timed out on its first automatic backup listing before the upgrade. The new timer waits two minutes from activation. The fresh listing then took 5.95 seconds. With 128 sample archives on each card, the first run after restart took 3.04 seconds on the new card and 7.68 seconds on the upgraded one. On each card a separate forced timeout kept the last list intact, a refresh succeeded and all 128 checksums matched.

Two offline ARM64 guests used generated data, simulated USB hardware, a local feed and test signatures. Only the test process used a substitute publisher reference. No live GitHub update, physical card, real USB transfer, Filen upload or public site test ran.

Local changes on the tree of [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680` · [Virtual test procedure](../device/cloudstick-os/image/virtual-pi/README.md#public-key-setup-and-backup-listing-with-dev205)

## Fresh setup and public update rehearsal on two virtual Pis · 2026-12-30T13:56:48Z

The fresh installer supplies the publisher reference only. Both test systems refused a signed public update before fetching packages when the approval key was missing. Providing the second test key allowed the identical offer through. This protects the Pi, but the default setup cannot yet accept public updates. See the [first boot installer](../device/cloudstick-os/image/firstboot_updater.py) and [update verifier](../device/cloudstick-os/automation/update_plan.py).

On both normal boots the first local backup listing timed out after 90 seconds. Each timer recovered automatically. The successful runs took 3.30 seconds on the new card and 5.91 seconds on the older one. The cause is unconfirmed. This measures the local listing only.

The offline ARM64 tests used simulated USB hardware, generated data, a local feed and temporary keys. The newer test version is a fixture. These runs do not verify live GitHub delivery, public signatures, physical power loss, real USB activity, Filen transfers or a clean laptop install.

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Main `76306fe768e8668f2152ea38b49ad3a718ea1680` · [Virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md)

## First release candidate and illustrated user guide · 2026-12-30T12:43:22Z

The local card image passed static checks only. First boot stages the publisher reference. Public updates still require a separate trusted approval key, verified key backups, both signatures and tests of online delivery and recovery. No public Pi installer or update is ready. The first static inspection flagged an existing home folder. The original operating system templates matched, the system account directory was empty and both boot configuration files matched the distribution. These limited checks do not qualify an image for public use.

A read-only reviewer queried the checksum wording. The updated table names both downloads. A second read confirmed the Link hash and download names but counted six build entries. Direct file enumeration and checksum verification established exactly five build packages and two downloads. The review covered text and the staged diff. Package and PDF checks were separate. At the source commit, CodeRabbit skipped the draft. No GitHub Actions, GitHub reviewer approval or new Pullfrog review was recorded.

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Source `7927cf60523de867d547bd8ec377336149f9fa7e` · [Build details](../release/README.md)

## Revision 9 backup and website

**2026-12-30T12:27:18Z · All five automatic Filen copies and all five downloads from the signed-in public website matched the originals. The queue cleared.** Five files in five folders totaled 65,755 bytes, including two identically named files with different contents. The laptop verified the writes and safely ejected the drive with the cable connected. Automatic verification took about 670 seconds from the source check. Both download paths matched the expected size and SHA-256 digest for every file. One supervised non-administrator Pi login and one real five-file test were approved and used. No additional login or retry is authorized.

An independent offline check matched the shared subfolder paths used by the backup worker, queue and Filen reader. The local rehearsal refused duplicate writes, wrong or damaged file data and seven unsafe queue conditions. No new application code, PR, GitHub Actions, CodeRabbit or Pullfrog review. One paired device and one batch of synthetic files. Both source and cloud samples remain in place. No physical rollback, restart, settings change, publication, personal file download or deletion.

## Revision 9 installation

**2026-12-30T11:57:43Z · Private revision 9 installed in place. The drive returned, the backup queue was empty and Link showed Guardian passed after the first check caught a status refresh in progress.** Rechecked the signed private application update and four matching packages for the tools and recovery. Verified Link dev20.2 against all 48 installed files. Confirmed Pi updater dev20.4 and both dev19 applications. The service snapshot caught a running status collection. Two seconds later, the history recorded a passing Guardian result that Link displayed. Both administrator changes, private verification keys and two supervised connections were approved. Both connections are closed. The laptop confirmation applied only to this file.

An independent static check identified a recovery gap in the local installation procedure for an interrupted package configuration. The revised procedure checks the original journal and snapshot before restoring. An isolated rehearsal accepted the expected recovery states and refused eight unsafe cases. The [earlier independent review](KNOWN-ISSUES.md#dev204-independent-review) did not review this follow-up. No new GitHub Actions, CodeRabbit or Pullfrog result applies. No formatting, reboot, new signing, cloud backup test, public route change or publication. A service check cannot verify a new cloud upload or public download.

## Revision 9 device readiness

**2026-12-30T11:37:25Z · The existing dev18 installation passed the readiness check. Link dev20.2, Pi updater dev20.4 and both verification keys still need setup.** The paired Pi reported running services and a passing Guardian result. The separate read-only check matched 592 package files and hooks across three packages. It verified the previous recovery copies, boot recovery services, clock and free space. The drive was ejected and backup was idle at the time of the check. The installed laptop app matched all 47 files in its earlier package. The signed test file and recovery tools still matched their checked copies. Installing the new tools and setting up both verification roles are separate steps.

The first static check did not inspect the imported functions. The follow-up covered the called functions and found no write or cloud operation. This local check is separate from the earlier [dev20.4 review](KNOWN-ISSUES.md#dev204-independent-review). No new GitHub Actions, CodeRabbit or Pullfrog result applies. No installation, formatting, restart, upload, change to trust or access to personal files. No release or hardware acceptance.

## Dev20.4 private preparation

**2026-12-30T11:26:43Z · The private file and recovery copies passed offline checks. Device readiness remains unverified.** The checked plan moves dev18 apps to dev19 in one step. The four app packages include both originals for recovery. The separate tools are Pi updater dev20.4 and Link dev20.2. The saved earlier tools are dev18.1. No card image is needed.

An independent read-only check matched the complete step against the earlier virtual test and all eight packages against the [current inventory](../release/SHA256SUMS) and the [earlier inventory](https://github.com/rtariq2015/cloudstick-direct/blob/c9a51cffd60985041ace9c859f2bbefc3cac440f/release/SHA256SUMS). Both packaged readers checked the plan and four assets. Each refused seven invalid inputs covering dates, channel and shortened packages. Both packaged readers verified the private file and rejected 12 invalid signed-file cases each. The separate inventory signature and five file hashes passed. Two temporary keys were used under a one-time single-laptop exception. This trial does not qualify production key custody.

The physical Pi still needs a separate check of its identity, starting files, revision history, available space, idle drive, backups and recovery services. Neither device received new software or verification keys. No formatting or publication. See the [physical test gates](../release/CHECKLIST.md#private-in-place-test). The local work is based on c9a51cffd609 with the [reviewed changes](#dev204-independent-review). There is no new PR, Actions, CodeRabbit or Pullfrog result for these changes.

## Dev20.4 independent review

**2026-12-30T11:07:56Z · No confirmed blocker in the inspected updater or Link flows.** Two separate reviewers inspected the same local [five-package build](../release/SHA256SUMS). The reviewed files have snapshot ID `b74cd3291328` and package inventory ID `7baee4294b2f`. The identifiers are shortened SHA-256 values.

- **Recovery.** The reviewer confirmed the [R203-1 fix](#dev204-recovery-retries). A retry now [checks the old record](../device/cloudstick-os/automation/updater_hooks.py#L283) before it continues. Active installation can still finish after unpacking changed files. A successful setup clears the record after registering the services and restoring the history.
- **Security and Link.** The reviewer found no blocker in signed file verification, the separate publisher and approval checks, pairing, installation consent or the [result check](../device/cloudstick-os/laptop/install_protocol.py#L99). A lost reply does not authorize another installation.
- **Offline confirmation.** All 394 regression and compatibility checks passed. In 32 additional cases the package scripts stopped on a changed app, service, launcher or version and continued once the original was restored. We also repeated the [earlier rollback and cleanup checks](#dev202-independent-review). A rolled-back file stayed blocked while its result was retained. A different file could pause, continue and finish. Cleanup passed with and without prior history.

**Limits.** The reviewers inspected code. The coordinator ran the tests separately with temporary files, simulated transport and lab signatures. We verified 818 packaged files and rechecked records for nine [earlier virtual boots](#dev204-recovery-retries), including the automatic inventory retry and the confirmation recovered on the next boot. No new guest boot, physical test, real cloud transfer or production signing took place. The [release checklist](../release/CHECKLIST.md#what-still-needs-to-happen) remains open.

## Dev20.4 recovery retries

**2026-12-30T06:35:09Z · [R203-1](#dev203-independent-review) corrected in local tests.** If an installation stops while replacing the updater, a retry now checks the original version, the exact history and the installed files. A difference stops the retry and preserves both records. A match lets the retry use the existing recovery file. An upgrade already in progress keeps its original record while the files change.

**How we checked it.** The [new tests](../device/cloudstick-os/automation/test_updater_hooks.py#L361) failed on the previous implementation. With the [corrected installer](../device/cloudstick-os/automation/updater_hooks.py#L283), the packaged checks refused all 16 mismatches across dev20.2 and dev20.3 starting files. All 16 matching or active cases kept the same recovery file. Cleanup also passed 28 checks across seven updater versions. On each of two offline ARM setups, we tested both interruption points with and without an existing history. See the [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#recovery-retries-with-dev204).

**Fresh dev18 baseline before the new updater.** The first local backup listing failed and the scheduled retry succeeded during the same boot. No failed CloudStick units remained at the final check.

**Upgraded card.** The console recorded a confirmed upgrade and clean shutdown but missed the last test message. The first monitor stopped. Before the remaining reboot checks, we verified the completion record, installed updater version, history and package status on the same virtual card. There was no pending report, recovery hold or leftover private update key. The cause of the missing line is unknown. The upgrade ran only once.

**Limits.** This protects a record that still exists. It cannot reconstruct one already overwritten by an older release. The tests used disposable cards and synthetic data. Independent review of this build and physical acceptance remain pending.

## Dev20.3 independent review

**2026-12-30T05:36:56Z · R203-1 · Medium · Retrying an updater installation can replace the original recovery record**

The security review found no new issue in the checks for signatures, pairing, approval or results shown in Link. Both reviewers found that R202-1 was addressed. For R202-2, the [cleanup step](../device/cloudstick-os/automation/updater_hooks.py#L232) now handles both interruption points and keeps the saved record if the files or history differ. The remaining issue occurs on a later attempt to install the updater itself.

1. An interruption leaves the original updater record behind before migration starts or just after the prior history is restored.
2. The updater files or history change. Cleanup detects the difference and stops.
3. With no migration in progress, [a new attempt](../device/cloudstick-os/automation/updater_hooks.py#L280) can [replace the saved record](../device/cloudstick-os/automation/updater_hooks.py#L200) with the changed state. A later rollback check then accepts that state. The original comparison is lost.

**Reproduction.** Eight isolated cases reproduced this using copies of dev20.2 with the packaged dev20.3 callbacks. We varied both interruption points, the presence of prior history and a change to either the history or an updater file permission. Eight controls retained the original contents. These tests exercised the callback logic in temporary directories. They did not demonstrate loss of personal files or backups. They did not run a physical installation.

**Correction to verify.** Before saving a new record, check for an existing one under the updater lock. Reuse it only when its version, original history and files match exactly. Otherwise stop and preserve both the record and current history. Extend the [mismatch checks](../device/cloudstick-os/automation/test_updater_hooks.py#L341) through another installation attempt. Also verify a normal retry and the [existing migration guard](../device/cloudstick-os/automation/test_updater_hooks.py#L385).

**Evidence.** The [five-package inventory](../release/SHA256SUMS) matched the archives. We checked 818 packaged files and the records of nine earlier virtual boots. All 380 standard and compatibility checks passed. Separate tests covered lost replies, signed update sequences and 24 cleanup cases across six package versions. The new mismatch tests above go one step beyond the previous checks. The [earlier startup timeout](#dev203-rollback-and-cleanup) remains recorded separately.

## Dev20.3 rollback and cleanup

**2026-12-30T03:17:58Z · Fixed in local testing.** Both [dev20.2 findings](#dev202-independent-review) affected the Pi updater. Link and the apps on the Pi are unchanged. See the [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#rollback-and-cleanup-with-dev203) and [instructions for checking an update](UPDATING.md#if-the-connection-drops-during-installation).

- **R202-1.** The Pi now checks the exact signed file and target revision against its recent final results before starting another installation. A rollback ends that file. The test refused the old file after a different update, let a new file pause and resume, and finished the following update. Each step ran once.
- **R202-2.** When cleanup resumes, the updater compares the saved version, installed files and original update history. A match lets it clear the leftover record without rewriting an already restored journal. A mismatch keeps the recovery information in place. Both interruption points passed with and without previous history.

**Separate startup observation.** Before installing the new updater, the fresh dev18 virtual Pi timed out on its first local backup list. The scheduled retry produced a list from the current boot and the final service checks passed. The cause of the first timeout is unknown. No real cloud backup ran.

**Limits.** The check uses up to 16 recent final results. It does not rebuild older conflicting records. Preserve the recovery files if the history is uncertain. Independent review of the changed updater and physical acceptance are still pending.

## Dev20.2 independent review

**2026-12-30T01:04:44Z · Keep the draft unpublished.** Two independent reviewers inspected the local Link and Pi updater packages. The [three earlier corrections](#dev202-installation-results) held for the cases they addressed. The security reviewer found no new defect in the reviewed trust, approval and result checks. The data integrity reviewer identified two further cases. Both reproduced offline.

### R202-1 · Medium · An old update can block a later one

A private update containing steps 8 through 11 rolls back at step 8. A different signed update then takes the Pi directly to the versions needed for step 10. Selecting the first file again passes the [target check](../device/cloudstick-os/automation/private_install.py#L73) and the [next step check](../device/cloudstick-os/automation/device_update.py#L1058). Both use revision numbers. Neither checks whether this exact file already has a final result.

With that sequence, **Check install** can [show the previous rollback](../device/cloudstick-os/automation/private_install.py#L132) after a new low-space stop or pause. If the file finishes, the Pi has two different final results for it. [Saving history](../device/cloudstick-os/automation/device_update.py#L745) then stops the next valid update. The installed version stays in place. This requires a new selection and approval. No unattended installation was observed.

**Correction to test.** Decline a file with a matching retained final receipt before starting it again. Keep the actual rollback point available for a different signed release. Verify that a genuinely paused file can still continue. Test the sequence above through the next valid update, including lost replies, on both card histories.

### R202-2 · Low · Interrupted cleanup can block updater removal

An interrupted replacement can leave a saved copy of the previous updater information. This can happen [just before recording the replacement](../device/cloudstick-os/automation/updater_hooks.py#L275) or [just after restoring the original history](../device/cloudstick-os/automation/updater_hooks.py#L248). The next cleanup [returns early](../device/cloudstick-os/automation/updater_hooks.py#L237), while the [removal check](../device/cloudstick-os/automation/updater_hooks.py#L118) still sees unfinished work. The earlier files and update history remained intact. The simulated removal stopped.

**Correction to test.** Have repeated cleanup compare the saved version, installed files and original history before clearing the leftover record. Keep the record if anything differs. Test both interruption points with and without a previous history. Leave the recovery files in place until the updater can verify them.

**Evidence.** The [reviewed package list](../release/SHA256SUMS) matched all 818 packaged files. We checked records for nine earlier offline virtual boots. All 327 regression and compatibility checks passed. Additional signed test plans with lost replies passed in the normal continuation and rollback cases. The focused reproductions used the packaged decision and history code with synthetic software versions, simulated installation and temporary files. They showed conflicting results or blocked removal, with no observed loss of user files. No new ARM boot, physical Pi, real backup, public release or power-cut test was part of this review.

## Dev20.2 installation results

**2026-12-30T00:49:10Z · Fixed in the local candidate.** The [dev20.1 findings](#dev201-installation-results) below describe the earlier tools. See the [update guide](UPDATING.md#if-the-connection-drops-during-installation) and [virtual Pi procedure](../device/cloudstick-os/image/virtual-pi/README.md#interrupted-updates-with-dev202).

- **R201-1.** Link explains when the Pi stopped for low space before changing an app. A check after a missed reply can retrieve this result when the record matches the exact file, target and unchanged update state. A fresh attempt still needs approval.
- **R201-2.** Link shows the last finished revision and blocks replacement until **Review pause…**. Reviewing lets you choose a file. It sends nothing. On the migrated virtual card, the simulated USB drive returned after the first step. A second safe eject and explicit confirmation ran only the remaining step.
- **R201-3.** The Pi withholds a result until recovery finishes. On the fresh virtual card the service started on the next attempt. The private file's partial result remained available after a separate signed update and a restart. It never counted as final success.

**Limits.** If the disk is too full to save a refusal and the reply is lost, Link keeps installation blocked until the outcome can be verified. Missing, mismatched or expired history also needs attention. The Pi keeps at most 16 paused files and 16 final receipts. The new tools still need independent review and hardware checks.

## Dev20.1 installation results

**2026-12-29T23:37:15Z · Hold release.** Two independent reviewers found the original [three corrections](#recovery-and-link-results) effective for the cases they addressed. The following three medium-severity findings affect private updates through Link. The review found no evidence of unauthorized installation, damaged backup files or a false final success.

1. **R201-1 · No space before installation.** The [space check](../device/cloudstick-os/automation/device_update.py#L1032) can stop a valid plan before changing an app. [The Pi](../device/cloudstick-os/automation/private_install.py#L60) responds with an unknown result. [Link](../device/cloudstick-os/laptop/delivery.py#L132) then requires a final result that this attempt never created. Freeing space and choosing **Check install** leaves both send and install blocked for this pairing. Return a verified “Not started” result with a reason only when no step began. Test an explicitly approved retry after space is restored.
2. **R201-2 · Waiting between steps.** If step one succeeds and the [next idle check](../device/cloudstick-os/automation/device_update.py#L1106) fails, the [plan](../device/cloudstick-os/automation/device_update.py#L1062) returns ordinary waiting. [Link](../device/cloudstick-os/laptop/delivery.py#L246) can replace the saved record on the next transfer without explaining that the Pi changed versions. The same plan can still identify step two. If the waiting reply is lost, **Check install** cannot show this progress. Record and display the completed step, keep its file identity and require a deliberate decision to continue or replace the plan.
3. **R201-3 · Delayed service startup.** When a service needs a second try after step one, [restart recovery](../device/cloudstick-os/automation/device_update.py#L960) can finish that step. [Result lookup](../device/cloudstick-os/automation/device_update.py#L678) correctly avoids claiming final success, but Link cannot recover progress. [A later transaction](../device/cloudstick-os/automation/device_update.py#L709) can leave this file out of the recent results. Preserve a queryable partial result through service recovery, later updates and restart. Confirm that no step repeats without authorization.

**Evidence and limits.** The 296 existing tests passed. Separate offline tests reproduced all three conditions with simulated services, storage or communication. The earlier virtual run also shows the initial low-space stop. The reviewers inspected frozen files. The coordinator matched all 818 package files and checked the existing records for both virtual cards. No new virtual boot, physical device check, public download or real backup was performed.

## Recovery and Link results

**2026-12-29T23:30:23Z · Preview 42.16 dev20.1 tools · Corrected locally.** The dev20 findings below describe the earlier files. The corrected [package list](../release/SHA256SUMS) still needs independent review.

- **U20-1.** The updater refused the 11 initial removal attempts during a lock, unfinished update or recovery. That included a real interrupted activation on the fresh virtual card. Both guests kept their recovery files, then allowed removal and reinstallation while idle. Both startup recovery services were enabled afterward. Debian kept a removal request after refusing to delete the program. Link checked the result with both removal and purge still requested, leaving that selection unchanged. Only the test fixture reset the selection between cases.
- **U20-2.** Link recognized that the first step of a two-step private update had rolled back. It matched the whole file and recorded which step was restored. The result remained available after two later upgrades, a restart and an idle reinstall. A successful first step alone did not count as a complete update.
- **U20-3.** Link read the existing result with the older dev18.1 tool on the migrated card. The laptop check also covered dev19 and dev20.1. Wrong files and revisions stayed unconfirmed. Checking a result never sent the update again.

**Space check.** The first migrated run stopped before changing the apps. Its 64 GiB virtual card still had a 5 GiB filesystem. The test now expands that disposable filesystem as on first boot. The two-step requirement stayed at 256 MiB. Link currently reports an unconfirmed result in this low-space case. Check free space before retrying.

**Limits.** The [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#recovery-and-result-checks-for-dev201) used synthetic data, test signatures, simulated USB and a substitute for the approval prompt. The second app release was a lab fixture. A real power cut, personal data, new website or Guardian templates, production signing, remote login and public downloads were outside these checks.

## Universal updater and Link review

**2026-12-29T22:29:33Z · Preview 42.16 dev20 tools · Hold release.** Two independent reviews produced three distinct findings. The ordinary upgrade and rollback trials passed earlier. These cases concern an interrupted installation or a lost reply.

1. **U20-1 · High · Recovery can be removed too soon.** The [package builder](../device/cloudstick-os/automation/build.py#L49) supplies no pre-removal check. [The installed hook](../device/cloudstick-os/automation/updater_hooks.py#L248) ignores removal and purge. Under [Debian's removal procedure](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html#details-of-removal-and-or-purging), an ordinary uninstall can remove both startup recovery services and their program while a repair is pending. This requires a separate removal action. Prevent removal during active or unfinished work, including migration and recovery holds. Preserve the saved records. On disposable fresh and upgraded cards test busy, interrupted and idle cases, plus ordinary tool replacement.
2. **U20-2 · Medium · An early rollback can leave Link waiting.** Both reviewers traced this to [saved results](../device/cloudstick-os/automation/device_update.py#L678) and [the Pi's result check](../device/cloudstick-os/automation/private_install.py#L73). If step one of two restores the old version and the reply is lost, Link asks about the whole plan. The Pi omits the finished recovery because its step number differs. The [Link check](../device/cloudstick-os/laptop/delivery.py#L132) keeps further transfers on hold. Record the terminal rollback against the exact file, full plan and restored step. Test after a reboot and after another transaction. A successful first step alone must never count as a completed plan.
3. **U20-3 · Medium · New Link cannot read an older saved result.** With a pre-existing uncertain transfer and the dev18.1 Pi tool, the [new query](../device/cloudstick-os/laptop/install_protocol.py#L58) fails the older reader's argument check. The old reader can return the exact result with its previous query. Support the earlier read-only format for existing receipts, always checking the pairing, full file digest and revision. Test a matching result and mismatches without sending a file or repeating an install. This does not make older tools compatible with new update plans.

**Evidence.** The five packages matched the [file list](../release/SHA256SUMS). The offline check examined the actual control files and exercised removal callbacks with simulated state. It did not remove software. Synthetic Link checks kept the early rollback unresolved, matched both final outcomes and rejected mismatched results. No new live or virtual card run. The [earlier virtual trials](../device/cloudstick-os/image/virtual-pi/README.md#reusable-tool-trials) used unchanged website and Guardian templates. Real power loss, changing those templates, real-device protection and production key setup remain unverified.

## Reusable updater · 2026-12-29T22:22:07Z

**Local result.** The dev20 tools can process successive signed app releases using one reader. For [DEV19-R1](#dev19-interrupted-updater-replacement), forced package conflicts on copies of both dev18 histories restored the old tool and original journal state. A clean tool retry passed. The app upgrade and rollback runs used separate copies of the same starting histories.

**Remaining limits.** Production trust setup, independent review, hardware power interruption, GitHub delivery and a release that changes the live website and Guardian templates still need verification. The new format supports the existing application layout. An unfamiliar installation stops safely. A connected USB drive that remounts between steps can require another safe eject. Some older screen wording still refers to four packages, even though a longer plan can contain more. The wired test used one private release per step. The uninterrupted two-step run used the public format with the USB device detached.

## Reusable updater research · 2026-12-29T21:32:31Z

**Routine app releases still depend on matching tools.** The two packaged readers each accepted one exact package pair out of three checked. Version checks also appear in recovery and setup. The [proposed design](ARCHITECTURE.md#one-updater-for-many-releases) has only been modeled offline. Existing dev19 instructions and the open recovery issue below still apply.

## dev19 interrupted updater replacement

2026-12-29T20:44:25Z UTC

**DEV19-R1 · P2 · historical dev19 finding.** While replacing the update tool, an unpack failure can return the previous program but leave its status stuck at “installing.” Automatic updates stop and a manual update asks for recovery. The earlier tests of restoring the CloudStick apps after activation still passed.

The [package builder](../device/cloudstick-os/automation/build.py) lines 49–52 installs only preinst and postinst. The [package hooks](../device/cloudstick-os/automation/updater_hooks.py) lines 155–175 save the previous record under a lock and set `updater-install`. Configuration restores the record. During [Debian upgrade recovery](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html), the incoming package has no postrm cleanup and the previous dev18.1 hooks ignore `abort-upgrade`. The [automatic worker](../device/cloudstick-os/automation/device_update.py) and [manual installer](../device/cloudstick-os/automation/private_install.py) both stop on that temporary state.

**Evidence.** With the exact extracted package scripts and synthetic storage, simulated aborts left the marker in all four cases (no record, ready, confirmed and recovered). The restored worker returned 75 and manual installation returned `recovery-required`. A later successful configuration restored the prior record byte for byte or restored its absence. No loss of the saved record was observed. This simulation omitted real package unpacking, ownership enforcement and service registration. It did not test user files or physical storage.

**Acceptance.** On each [dev18 starting card](../device/cloudstick-os/image/virtual-pi/README.md#upgrade-and-rollback-from-both-dev18-histories), interrupt the tool replacement after the marker is written and during unpack. Verify the restored package is complete before restoring the saved state under lock. Preserve recovery holds and refuse inconsistent files. Verify both update paths work again, then repeat upgrade and rollback without formatting.

## dev19 upgrade and rollback · 2026-12-29T20:36:08Z

Both tested dev18 starting records now work in the offline lab with the matching dev19 tools. The old dev16 offer remains unsuitable for a fresh dev18 card. Devices with missing or mismatched recovery records still need a compatibility check. The public GitHub download and a real power cut were not exercised. A separate injected-overflow developer test could not launch its nested Chromium sandbox. Normal local browser checks passed.

[Both starting cards](../device/cloudstick-os/image/virtual-pi/README.md#upgrade-and-rollback-from-both-dev18-histories) · [Release checklist](../release/CHECKLIST.md)

## Fresh card and update compatibility · 2026-12-29T19:37:18Z

A new dev18 card has no record of installing from dev16. The older signed offer returns blocked even when the dev18 files match. This is a confusing status on that card. The next package set needs explicit support in the Pi and laptop tools, with a verified recovery path for both starting histories. No newer update has been installed or rolled back in this test.

[Virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Next update](../release/README.md#preparing-the-next-update-from-dev18)

## Automatic updater setup on fresh cards · 2026-12-29T18:54:17Z

The missing updater on new cards is resolved in the local virtual build. A fresh dev18 card has no dev16 upgrade history. The existing signed draft is for the earlier dev16 starting point. A newer compatible release, rollback from fresh dev18, independent publisher verification and spare hardware checks are still needed.

[Virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Release checklist](../release/CHECKLIST.md)

## Public update preparation and fresh virtual install · 2026-12-29T17:56:11Z

Fresh setup supplies dev18 apps without the separate updater or publisher trust key. The reviewed dev16 upgrade requires its exact starting files. A fresh dev18 installation lacks the previous migration record. No live online update was attempted. Two printer unit failures in the virtual machine did not affect CloudStick service checks. Verify publisher recovery before release.

[Status and scope](PROJECT-STATUS.md) · [Release checklist](../release/CHECKLIST.md)

## First public release preparation · 2026-12-29T17:26:43Z

The dev18.1 supervised update and separate Filen and website sample tests passed on one existing setup. Fresh installation from a new public card image and a signed public update still need verification. See the [release checklist](../release/CHECKLIST.md). Keep private recovery packages off GitHub. The dated entries below include older findings since resolved.

## Preview 42.16 dev18 · live website downloads verified · 2026-12-29T17:11:08Z

The first public check timed out during startup. The site then required sign-in over HTTPS and all five downloads passed. This test covered the website only. Filen was running, but the new samples were not independently downloaded from Filen. The earlier five-file backup test remains a separate result.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · remote website download preparation · 2026-12-29T17:02:56Z

The live website download check is pending. The ejected drive has not been reconnected. A test on the laptop does not confirm a live download.

[Website setup](START-HERE.md#optional-public-website)

## Preview 42.16 dev18 · signed-in website check · 2026-12-29T16:55:36Z

Live website downloads remain unverified. The offline test used the dev18 website template and simulated storage. It did not exercise the Pi, public transfer or Filen. No new website defect was established.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · website sign-in and release status · 2026-12-29T16:49:05Z

The website shows only the selected USB folder. Filen backs up eligible files across the drive. Matching five files in Filen does not verify website downloads. Waiting for the owner to sign in on the laptop.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · verified automatic Filen backup and public login · 2026-12-29T16:34:12Z

One supervised check of a single drive and five new synthetic files. No existing personal file was selected for comparison. The website test stopped at the password prompt. It did not exercise signed-in browsing or a website download.

[Setup and backup guide](START-HERE.md)

## Preview 42.16 dev18 · backup and public website checks · 2026-12-29T16:20:32Z

The public tests checked the password prompt without signing in. Service status and offline checks cannot prove that Filen received new files.

[Setup and backup guide](START-HERE.md)

## Preview 42.16 dev18 · physical update with USB connected · 2026-12-29T15:56:36Z

The first status check stopped before its optional connection refresh because the collector sampled Guardian while it was still running. The Pi recorded success about four seconds after that sample. A newer scheduled report showed Passed without intervention. Two paired readings and the installed Link display agreed. There was no second SSH service sample or manual connection restart.

One supervised installation on a single device with an ejected drive. No reboot, formatting, real cloud transfer, public website test, USB file content comparison or automatic update change. This is a private preview.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · supervised physical update · 2026-12-29T15:45:27Z

The new app and Link, drive return and final service checks are still outstanding. Do not repeat the signing or the first login. No formatting, reboot, cloud transfer test or public route test. The preflight proves readiness at that time only.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · physical update preparation · 2026-12-29T15:25:26Z

A laptop can report an ejected drive while the Pi still sees suspended USB or an unfinished backup. The Pi must confirm both the eject and idle backups before any change. These local checks do not establish physical acceptance.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · update after USB eject · 2026-12-29T15:02:13Z

The virtual Pi simulated the USB controller, worker workload and operator sign-in. A real host may suspend its USB connection after eject. The updater will wait in that case. This run used no physical devices, real cloud account or public website. The original dev18 tools still require USB disconnection.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 in-place update check · 2026-12-29T14:36:15Z

USB ejection alone does not meet the update requirement. The active USB connection blocked the first check. The physical upgrade, rollback and post-update service checks remain unverified.

[Update from a laptop](UPDATING.md)

## Preview 42.16 dev18 website and Guardian update · 2026-12-29T14:10:25Z

Tested with dev16 on the original 42.15 base. Other starting versions and custom website overrides are outside this test. The virtual Pi used controlled service startup and a delayed Guardian timer. Physical USB, live backup delivery, public access and sudden power loss remain unverified for dev18. Keep earlier recovery copies separate from the [current build inventory](../release/SHA256SUMS). No signed download is available for this preview.

[Test details](../release/README.md#dev18-virtual-update) · [Update guide](UPDATING.md)

## Preview 42.16 dev17 virtual installation tests · 2026-12-29T13:07:15Z

The app update keeps the existing website and Guardian. Their new versions were tested only on the fresh virtual card. Printing was disabled in the virtual Pi, so two CUPS startup checks failed. Physical USB, cloud delivery and a real laptop login remain untested for dev17. Use the [corrected package checksums](../release/SHA256SUMS) to distinguish this build from the earlier dev17 test set. The old set failed fresh setup and should stay out of distribution.

[Test details](../release/README.md#dev17-virtual-installation-tests) · [Update guide](UPDATING.md)

## Preview 42.16 dev17 offline checks · 2026-12-29T11:40:49Z

The new website and Guardian ship in the fresh base. The app-only update preserves the original base. No signed dev17 upgrade, fresh card installation or physical-device test was performed. An older interrupted install may lack the evidence needed by **Check install**. Keep the hold in that case. The eight findings in the dev16 table below are historical. No lost credentials were demonstrated.

[Dev17 test details](../release/README.md#dev17-offline-results) · [Update guide](UPDATING.md)

## CloudStick dev16 audit and five-file test · 2026-12-29T11:18:52Z

[Audit and test results](../release/README.md#dev16-checks-on-29-december-2026) · [Setup guide](START-HERE.md)

| Where | What can go wrong | What needs checking |
| --- | --- | --- |
| Link after an interrupted install | An unresolved install receipt blocks the next update even after recovery. | Match the exact install to fresh recovery evidence. Never retry an uncertain install automatically. |
| Home-only updates | A failed launch can clear the previous rollback choice when Home falls back to the packaged version. | Keep a known-good recovery choice. This concerns Home's own update path, separate from device-package recovery. |
| USB recovery | If a scan holds the drive lock just when recovery starts, the monitor can miss its chance to restore the drive. | Retry only when no restart has occurred, after rechecking ownership. |
| Website and Guardian | A long download can delay other requests on the same port and cause a misleading password warning. | Distinguish a busy site from a wrong response and test simultaneous downloads. |
| Laptop sign-in | Install on Pi requires a terminal app that the package lists as optional. | Check for a terminal before offering Install. |
| Sending without installing | Service readings can remain on screen after a transfer even when Link has marked them stale. | Clear the readings or refresh immediately. |
| Setup after choosing Later | Closing and reopening before the first restart can hide the restart button. | Recognize when the prepared card still needs its first restart. |
| Reopening Accounts | Previously connected services can look unconfigured when Setup opens again. | Read current status first. No evidence that saved credentials were lost. |

The review used the dev16 application source. The proposed stale-result finding for a failed recheck was excluded because the connection handler clears the selected result before starting. These are source findings. The live backup exercise did not reproduce these failures.

## CloudStick dev16 backup sign-in · 2026-12-29T10:59:14Z

[Setup and backup guide](START-HERE.md)

The laptop sign-in is still needed before the Pi can check the queue and the files can be written. No new automatic upload or download has been verified. No SSH login started and no USB write, eject, website sign-in or cloud transfer was performed by this check.

## CloudStick dev16 website and backup checks · 2026-12-29T05:22:17Z

[Setup and backup guide](START-HERE.md) · [Installation record](PROJECT-STATUS.md#cloudstick-dev16-installed-in-place--2026-12-29t023457z)

The laptop needs to detect the paired USB drive before a real automatic backup can be confirmed. Running service status alone cannot verify a file in Filen. No website sign-in, USB writes, real cloud transfers, SSH login, restart or configuration changes in this check.

## CloudStick dev16 installed in place · 2026-12-29T02:34:57Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

No blocking installation issue was observed. The backup monitor was checked while idle. This does not establish that a new file reached cloud storage. No formatting or reboot. No new USB transfer, real cloud upload or download, public website test or rollback on the physical Pi. Automatic refresh during a future upgrade remains a separate test.

## CloudStick dev16 supervised installation · 2026-12-29T02:23:34Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

The protected USB, backup queue and recovery checks require the first sign-in. A successful pre-update connection cannot verify the new version. No SSH session started and no administrator action ran. No SD card change, reboot or cloud test.

## CloudStick dev16 installation readiness · 2026-12-29T01:31:11Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

The current Pi recovery record, idle drive and backup queue still need to pass protected checks. Host identity is checked again on login. A paired read-only check was made. No SSH login, administrator change, installation, USB write, reboot or formatting.

## CloudStick 42.16 dev16 private update prepared · 2026-12-29T00:34:53Z

[Build inventory](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

The verified set requires dev16 Link and the dev16 Pi updater, plus a separately verified public key on both devices. Live compatibility and the supervised sign-in remain untested for dev16. No physical Pi access or change to installed software, verification keys or storage. USB and cloud operation were outside this check.

## CloudStick 42.16 dev16 signed virtual Pi upgrade and rollback · 2026-12-29T00:25:51Z

[Build and results](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Only dev15 apps on the original 42.15 base were tested. Fresh dev15 cards and real Link sign-in are unverified. A running older connection may need one normal desktop sign-in to load dev16. No physical Pi access, live laptop installation, production signing, real USB or cloud transfer. The guest used synthetic data and simulated approval and service inputs. Three older out-of-scope test failures documented in the earlier refresh check were not rerun.

## CloudStick 42.16 dev16 automatic Link refresh · 2026-12-29T00:01:31Z

[Pi connection](../device/cloudstick-os/firstboot/direct_server.py) · [Link](../device/cloudstick-os/laptop/start.py) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

The signed update recipe still covers dev10 to dev15. A signed upgrade and recovery path from dev15 and the standard laptop sign-in still need separate verification. No access to the working Pi or change to the installed laptop app. The tests used synthetic data. A listener already running dev15 needs one initial activation of the new code. Future refreshes can wait for sessions to end or maintenance to be resolved. Three older test methods failed identically on the unchanged starting commit and this candidate. They cover historical file hashes, a maintenance test missing its lock and a permissions check.

## CloudStick 42.16 dev15 private connection refresh · 2026-12-28T23:45:03Z

[Release inventory](../release/SHA256SUMS) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

The original update window stopped before transfer. The approved terminal handoff completed the installation. The update still needs a reliable way to refresh an older private listener. If an open dashboard still shows an earlier reading, choose **Check now**.

## CloudStick 42.16 dev15 in-place update · 2026-12-28T23:38:16Z

[Build and tests](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Link’s standard sign-in window stopped before transfer. A supervised laptop terminal completed the installation. Test the built-in sign-in window separately before wider use. The paired connection could not display recent Guardian results, although the Pi itself reported success. No new file was uploaded or downloaded to check Filen end to end. Physical rollback and startup after a reboot remain untested for this installation. One physical in-place upgrade. No SD card formatting, reboot, new pairing, real cloud transfer, public endpoint check or physical rollback test. No public release.

## CloudStick 42.16 dev15 upgrade and recovery · 2026-12-28T22:56:42Z

[Build and tests](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Local source `f967e9abe971c4be87687734e03faff1242a8415`. Limited to the tested dev10 starting pair on the original 42.15 base. Link dev15 and updater dev15.1 are separate prerequisites. No production signature, public download, distributable card image or physical acceptance. Earlier results below are historical. The lab does not prove device readiness.

## CloudStick Direct release preparation · 2026-12-28T22:29:10Z

[Draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14) · [Build and audit](../release/README.md)

The current signed update path covers an earlier version pair. A dev15 migration, recovery packages, matching boot image and interrupted setup tests are still needed. Selected tests passed. Static scan warnings remain. Filen backup stores credentials unencrypted on the Pi. Keep test cards secure. Reports below describe earlier revisions.

## Link 42.16 dev14 remote installation · 2026-12-28T21:55:13Z

[Remote installation](PROJECT-STATUS.md#link-4216-dev14-remote-installation) · After an uncertain installation or pending recovery, Link has no automatic way to reconcile the result. Check the update history before any further action. Reviewing a delivery cannot clear an installation hold.

## Preview 42.16 dev13 supervised installation · 2026-12-28T21:34:05Z

[Supervised installation](PROJECT-STATUS.md#preview-4216-dev13-supervised-installation) · Link’s standard transfer could not confirm delivery. The laptop Install button was temporary. A synthetic compatibility test showed that older readers can hide newer history entries. Future builds need a separately approved signing arrangement. Never reuse a test key or accept a file just because it came with a public key.

## Preview 42.16 dev13 signing readiness · 2026-12-28T21:04:15Z

[Signing readiness](PROJECT-STATUS.md#preview-4216-dev13-signing-readiness) · The standard procedure needs an independent offline signer. A temporary process on the receiving laptop shares its operating system and requires a separate decision.

## Preview 42.16 dev13 updater setup · 2026-12-28T20:48:41Z

[Updater setup](PROJECT-STATUS.md#preview-4216-dev13-updater-setup) · Neither delivery method has a verified release available. Both require trusted publisher keys and signed packages. The GitHub release list contained previews only at the recorded check.

## Preview 42.16 dev13 readiness prerequisites · 2026-12-28T20:28:44Z

[Readiness](PROJECT-STATUS.md#preview-4216-dev13-readiness-prerequisites) · Private delivery requires a matching installed baseline, trusted public keys, a signed file and working recovery services. Check free space, backup activity, USB state and the last update revision before use.

## Preview 42.16 dev13 update readiness · 2026-12-28T20:19:26Z

[Readiness](PROJECT-STATUS.md#preview-4216-dev13-update-readiness) · Readiness still depends on verified installed files, idle backups, USB disconnection, the last update revision and recovery settings. The private route also requires the matching Link and updater, trusted public keys and an approved signature.

## Preview 42.16 dev13 in-place update preparation · 2026-12-28T20:03:40Z

[Preparation](PROJECT-STATUS.md#preview-4216-dev13-in-place-update-preparation) · A production signature, device verification and first-use provisioning remain necessary. Confirm both recovery services are installed, enabled and loaded even when scheduled updates are off. Preserve the existing update schedule.

## Preview 42.16 dev13 independent review · 2026-12-28T19:52:46Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev13-independent-review) · The older backup service can report that it is running without proving it reopened the backup queue. Verify backup operation after any physical rollback. No data loss was observed in the offline tests.

## Preview 42.16 dev13 private update fixes · 2026-12-28T19:41:09Z

[Private update](PROJECT-STATUS.md#preview-4216-dev13-private-update-fixes) · Before a real transfer, verify both dev13 packages, startup recovery, publisher trust and the paired SSH identity. Generate a new file signed for dev13. This delivery path requires the 42.15 installer and dev4 desktop as its starting point. It delivers the reviewed dev10 installer and desktop with recovery copies. Other starting versions remain unverified.

## Preview 42.16 dev12 independent review · 2026-12-28T19:18:17Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev12-independent-review) · Medium — A successful restore can still show a recovery warning. The Pi can finish recovery and save the result internally, then stop before it updates the history shown on screen. In simulation the warning survived both startup checks and a repeat submission. No additional installation ran. Medium — Link offers to send an update it will block. After the user reviews an interrupted maintenance request on the Pi, Send to Pi can become available while the transfer still refuses to start. Link suggests checking the inbox and login even though it sent nothing. Low — Closing Link can hide the transfer result. An approved transfer can finish after the Link window closes. The user loses sight of the receipt. Installing the file still requires approval on the Pi.

## Preview 42.16 dev12 private update fixes · 2026-12-28T19:11:39Z

[Private update](PROJECT-STATUS.md#preview-4216-dev12-private-update-fixes) · Before a real transfer, verify both dev12 packages, startup recovery, publisher trust and the paired SSH identity. Generate a new file signed for dev12. This delivery path requires the 42.15 installer and dev4 desktop as its starting point. It delivers the reviewed dev10 installer and desktop with recovery copies. Other starting versions remain unverified.

## Preview 42.16 dev11 independent review · 2026-12-28T18:55:42Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev11-independent-review) · Medium — Rollback failure can leave the history on “Installing”. If both installation and restoration fail, the journal retains the restore step and services stay paused. The private window says the result is unconfirmed and points to a stale history. Low — The review window can stop responding. An unexpected file validation error can leave the Pi window waiting with its controls disabled. Installation has not started. Low — The SSH login instructions omit a requirement. A working terminal login may rely on a custom key selected only by SSH configuration. Link ignores that configuration and cannot prompt for a password.

## Preview 42.16 dev11 private update · 2026-12-28T18:47:16Z

[Private update](PROJECT-STATUS.md#preview-4216-dev11-private-update) · A real update still requires a trusted private publisher, a signed file, a verified SSH identity for the pairing, both dev11 packages and enabled startup recovery. The Pi must start with the reviewed 42.15 installer and 42.16 dev4 desktop. Other starting versions and future updates need separate verification.

## Preview 42.16 dev10 update readiness · 2026-12-28T18:08:01Z

[Delivery requirements](PROJECT-STATUS.md#preview-4216-dev10-update-readiness) · No signed dev10 offer on the configured release channel. The local package set alone cannot complete the supported update. Hardware compatibility, rollback on hardware and a real backup after the update remain unverified.

## Preview 42.16 dev10 independent review · 2026-12-28T17:31:31Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev10-independent-review) · Dev10 is ready for a supervised spare-card trial. Keep the working card and original recovery copies. Verify the installed starting versions and the separate updater package before changing anything. Physical USB and real Filen results remain unknown. Use one writer per backup folder. An earlier unresolved upload can need manual checking and can hold up an update.

## Preview 42.16 dev10 installation and diagnostics · 2026-12-28T17:01:08Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev10-installation-and-diagnostics) · Skip dev6 through dev9. Dev10 needs the matching updater first. Full independent review and physical verification are pending. Keep the working card and original files. Manual downgrades can leave older readers unable to display new history entries.

## Preview 42.16 dev9 independent review · 2026-12-28T16:44:24Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev9-independent-review) · The Pi can show a Filen conflict or a wait for safe eject while diagnostic history still shows an older verified transfer. Check Home and confirm the file before relying on the backup. An installation outside the supported order can leave the old card files in place while the two application versions look current. Verify the installation record and the full kit before relying on a version match. Existing custom start rules can block the updater or recovery service even after registration succeeds. Check the effective startup configuration before migration. Preserve administrator settings.

## Preview 42.16 dev9 update verification · 2026-12-28T16:33:46Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev9-update-verification) · Skip dev6 through dev8. Dev9 needs the matching updater installed first. Its full independent review and physical verification are pending. Keep your working card and original files.

## Preview 42.16 dev8 independent review · 2026-12-28T16:15:56Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev8-independent-review) · High priority. A backup worker can exit or start retrying after the first running check. The updater can still report success before that worker has verified its queue. Medium priority. The 42.15 updater can accept a dev8 offer before the separate updater upgrade. After rollback it remembers the attempted revision and skips the same offer.

## Preview 42.16 dev8 backup recovery · 2026-12-28T16:06:46Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev8-backup-recovery) · Older uploads that lost confirmation before dev8 have no new write record and can still need manual recovery. Preserve the source files. Skip dev6 and dev7. Dev8 has only been tested offline using the 42.15 setup and dev4 Pi desktop as the starting point.

## Preview 42.16 dev7 independent review · 2026-12-28T15:49:32Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev7-independent-review) · High priority. If an edit follows an upload that reached Filen without confirmation, Current can stay stale across retries. The new copy remains queued. The worker waits for pending uploads before letting an upgrade proceed. A persistent conflict can also delay the next upgrade. Keep the original files and queue intact.

## Preview 42.16 dev7 compatibility and rollback · 2026-12-28T15:38:51Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev7-compatibility-and-rollback) · The original updater cannot switch the complete kit. The tested path requires a separate updater upgrade before the two application packages. Repeated service recovery failures still require attention. The new recovery path limits restoration attempts to two. Dev6 remains blocked. The dev7 results cover the tested 42.15 and dev4 combination only.

## Preview 42.16 dev6 update and rollback · 2026-12-28T15:15:51Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev6-update-and-rollback) · Preview 42.16 dev6 rejects the original 42.15 installation record after the updater changes the software version. The updater reverted the change. The two packages leave the older USB monitor, setup scripts and card recovery copies in place. The old setup scripts cannot use the new website action. A matching monitor is required for the new backup worker.

## Preview 42.16 dev6 backup protection · 2026-12-28T14:54:44Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev6-backup-protection) · Use one writer per backup folder. Another client can modify data between separate cloud checks and writes. The worker requires the matching USB monitor and a kernel that supplies unique mount IDs. Older kernels can leave capture paused. A host that only unmounts can leave it waiting. Existing queued data retains its original checks.

## Preview 42.16 dev5 review and project audit · 2026-12-28T14:20:07Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev5-review-and-project-audit) · Automatic backup can verify a partial file after a long pause. Transfer verification alone cannot prove the host has finished writing. An untracked same-name cloud file may be replaced without a verified history copy. Actual provider collision behavior is unverified. The package updater omits the separate card scripts and deployed recovery copies. The old card rejects the new website action. Service resume failures can require intervention after a package update. An interrupted restore also stops for help. Laptop Manager has a 900-second limit. Publishing and checking the website can take 920 seconds before overhead. A shared website login cooldown can briefly delay other visitors. This behavior predates dev5. An isolated installer fixture was incomplete. The previous guest checks do not qualify physical deployment.

## Preview 42.16 website setup · 2026-12-28T13:55:34Z

[Verification limits](PROJECT-STATUS.md#preview-4216-website-setup) · The timing fix is in the dev5 candidate. Earlier installations retain the old timing. New Tailscale permissions, internet reachability and signed-in downloads still need a supervised hardware test.

## Preview 42.16 dev4 website startup · 2026-12-28T13:28:54Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev4-website-startup) · The installer can give up before a public address is ready. The first public check failed without a detailed reason. The supervised recovery succeeded. A real signed-in download is still unverified.

## Preview 42.16 dev4 public access · 2026-12-28T12:47:24Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev4-public-access) · The USB controller remained configured. The reason the built-in recovery tool stopped is unknown. The public login and download have not been verified.

## Preview 42.16 dev4 website check · 2026-12-28T11:52:11Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev4-website-check) · The public login and public download remain unverified. The connection exit code does not identify the cause.

## Preview 42.16 dev4 folder backup test · 2026-12-28T05:01:31Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev4-folder-backup-test) · The fresh combined image has only been tested offline. It needs independent review and a supervised spare-card trial. Public website access was not activated or tested from the internet. Two printing warnings in the virtual test are expected because that profile disables printing.

## Preview 42.16 dev4 restart and backup check · 2026-12-28T04:25:43Z

[Verification limits](PROJECT-STATUS.md#preview-4216-dev4-restart-and-backup-check) · The small-file check does not cover large transfers, interrupted uploads, full recovery or access from another network.

## Preview 42.16 dev4 supervised update · 2026-12-28T03:53:16Z

[Supervised update findings](PROJECT-STATUS.md#preview-4216-dev4-supervised-update). A working pairing can coexist with an SSH identity mismatch. Confirm the public fingerprint on the Pi before proceeding. If Link shows no recent report, check the local reporting timer separately from Guardian. Verify the timer on the next approved startup test.

## Preview 42.16 dev4 independent review · 2026-12-28T03:04:56Z

[Read the dev4 review](PROJECT-STATUS.md#preview-4216-dev4-independent-review). After returning to 42.15, use one Link window to prevent overlapping saves. If Link abruptly stops while pairing, a private temporary copy can remain even after local removal. Use **Revoke** on the Pi to end access. Review cleanup of abandoned pairing files before wider use. The three dev3 findings passed their dev4 checks.

## Preview 42.16 dev4 pairing fixes · 2026-12-28T02:57:47Z

[All three dev3 findings passed the new checks](PROJECT-STATUS.md#preview-4216-dev4-pairing-fixes). Close older Link windows before changing versions. The window check covers standard Linux launchers. A sudden stop during a save can leave an empty pairing entry. Check access on the Pi, choose **Revoke** there to end permission and remove the local entry in Link before pairing again. Independent review of dev4, live delivery and a physical trial remain open.

## Preview 42.16 dev3 independent review · 2026-12-28T02:34:30Z

[See the three findings and recovery steps](PROJECT-STATUS.md#preview-4216-dev3-independent-review). An older Link window opened during the final save can replace the new selection. An expired session can retry a pending request to the old Pi during a local pairing change. A complete but unconfirmed save can block a fresh code until Link is reopened and the saved connection removed. Use one version at a time. Revoke on the Pi to end access.

## Pairing update and rollback · 2026-12-28T02:05:29Z

[Both previous findings passed their regression tests](PROJECT-STATUS.md#pairing-update-and-rollback). Close older Link windows before updating. Renamed launchers may escape detection. Old versions still use their original behavior. A disk error can leave removal uncertain, so Link refreshes the screen. Choose **Revoke** on the Pi to end access. The development packages await independent review and a separate hardware trial.

## Final pairing review · 2026-12-28T01:45:54Z

[Review and recovery steps](PROJECT-STATUS.md#final-pairing-review). An older Link window can replace the new saved connection if its pending pairing finishes last. Close older windows before updating. After a disk error during Forget pairing, the dashboard can still show Pairing saved. Close and reopen Link to check. To end Pi access, choose **Revoke** on the Pi. Physical speed, delivery and rollback still need testing.

## Pairing fixes and in-place update test · 2026-12-28T01:33:52Z

[The five fixes passed locally](PROJECT-STATUS.md#pairing-fixes-and-in-place-update-test). The existing 42.15 kit is unchanged. The new packages await independent review. Network delays, physical device performance and recovery after an interrupted update remain unverified.

## Pairing interface review · 2026-12-28T01:07:43Z

[Hold the new pairing screens](PROJECT-STATUS.md#pairing-interface-review). A reopened window can report the wrong status. Overlapping saves can lose a laptop connection. Setup can miss a cancellation warning. A failed save can also leave a private temporary file, and the laptop comparison prompt may wrap to three lines. All five items are open.

## Pairing interface preview · 2026-12-28T00:48:46Z

[The updated screens](PROJECT-STATUS.md#pairing-interface-preview) still need independent review and physical testing. Preview 42.15 still hides the code form when a pairing is saved. See [the current steps](NEXT-STEPS.md). A simulated pairing cannot confirm a real network connection or backup.

## Preview 42.15 card verification · 2026-12-28T00:04:39Z

[Card verification passed](PROJECT-STATUS.md#preview-4215-card-verification). The first boot, storage creation, restart, USB, website, laptop connection and Filen round trip still need physical testing for this build. The ordinary updater keeps the old website. In-place delivery and rollback remain unverified.

## Preview 42.15 spare card preparation · 2026-12-27T23:51:51Z

The [offline checks](PROJECT-STATUS.md#preview-4215-spare-card-preparation) passed. A physical boot, USB file comparison, pairing and Filen restore still need verification. Use the fresh spare image to test the website fixes. The ordinary updater preserves the existing website. Upgrade and rollback on an existing card remain unverified.

## Preview 42.15 independent review · 2026-12-27T23:39:50Z

The two website issues from 42.14 are fixed in the fresh installation. The review found no new confirmed security or data integrity defect in the tested scope. See the [review record](PROJECT-STATUS.md#preview-4215-independent-review).

The standard updater preserves the existing website and maintenance files. Delivery to an existing card and rollback still need separate validation.

No physical Pi, card write, live USB, real power cut, account sign-in, live pairing, Wi-Fi switch or Filen transfer was tested. The review does not approve a production deployment.

## Preview 42.15 · 2026-12-27T23:03:52Z

The two 42.14 website findings passed [offline checks](PROJECT-STATUS.md#preview-4215-test-record). Independent review of Preview 42.15 is pending.

The standard updater preserves the older website and service files. Existing installations need a separately tested upgrade and rollback path to receive these fixes.

These checks used sample data. They do not verify physical USB behavior, power loss, a real Wi-Fi switch, live pairing, an Orca connection or a Filen upload and download. We did not repeat the nine other stress and interruption stages from 42.14.

## Preview 42.14 independent review · 2026-12-27T22:10:23Z

The [review](PROJECT-STATUS.md#preview-4214-independent-review) confirmed two low-severity website issues. The earlier Home and Link cases passed and the new repair record survived simulated interruption.

| Severity | Issue | What the test showed |
|---|---|---|
| Low | Repair buttons return too soon | After a lost reply or 30 unsuccessful status checks, all four buttons became available with no review panel. The service still blocked an unresolved repair. No automatic repeat occurred. |
| Low | Guardian Wi-Fi notice is misleading | The website says these controls leave Wi-Fi alone. When recovery is enabled, Guardian can try another saved network. A simulated third failed check triggered a switch request. |

If the website loses a reply, avoid clicking the repair again. Check diagnostics and lock and unlock Maintenance to retrieve any saved review. A network change can interrupt access.

The ordinary updater preserves the older website and service files. Installing the desktop update alone cannot deliver the full repair fix to an existing card. Upgrade and rollback still need a separate preservation test.

This was an offline review of an unsigned local build. No physical Pi, USB drive, live account or network setting changed. Real power loss, USB writes, privileged repair execution, live pairing, Orca access, Filen transfer and rollback on an existing card remain unverified. Keep real files and unattended use out of this test.

## Preview 42.14 · 2026-12-27T21:49:07Z

The three issues from 42.13 passed [offline regression tests](PROJECT-STATUS.md#preview-4214-test-record). Independent review of the new build is pending.

The ordinary updater keeps the older storage and service files. It cannot deliver all three changes to an existing card. The fresh installation uses the new website and service in fresh11. The legacy Manager still carries the original inactive templates. A full upgrade and rollback that preserve user files and settings remain untested.

The virtual Pi used synthetic files. We tested the packaged Linux laptop app with simulated communication. Physical USB behavior, power loss, live pairing, the Orca connection, real Filen transfers and upgrades on older cards still need separate tests. The backup list covers local recovery copies. Only a separate check in Filen can confirm that an uploaded file is there.

## Preview 42.13 independent review · 2026-12-27T20:11:59Z

The [independent review](PROJECT-STATUS.md#preview-4213-independent-review) identified three medium issues in Preview 42.13. The coordinator reproduced all three offline.

| Severity | Issue | What the test showed |
|---|---|---|
| Medium | Wrong Home version after a failed save | If an updated Home stops and the Pi cannot save that it switched back, a fresh check can say the update is running. Link and history repeat the mistake. |
| Medium | Link forgets an unfinished task when access changes | Pausing and resuming access, or removing and pairing a laptop again, can hide an unfinished task. A new request can replace it before anyone checks what happened. |
| Medium | The local website forgets an unfinished repair | If the repair service stops before saving its result, the website can accept another repair after 30 seconds. A reboot also removes the temporary record. |

No test showed automatic repetition, sign-in bypass or loss of backup files. A new Link request still required approval on the Pi. The risk is that someone could repeat a repair because the first result is missing.

The updater keeps the installed storage software. Older cards still need a tested upgrade and rollback path that preserves files, accounts, the backup destination and the backup setting.

The reviewer inspected the packaged code and test evidence read-only. The coordinator ran separate offline tests with disposable files and simulated services. This review started no new virtual boots and made no changes to the physical Pi. Live pairing, Orca, USB hardware and Filen transfers remain unverified for this build.

## Preview 42.13 · 2026-12-27T19:54:12Z

The two Link issues from 42.12 passed [offline regression tests](PROJECT-STATUS.md#preview-4213-test-record). The new build still needs independent review. Older replies without version information cannot confirm which Home version is running.

The updater keeps the installed storage software. An older card still needs a tested way to receive the new storage changes and roll back safely while preserving files, accounts, the destination and the backup setting.

The virtual Pi used synthetic files. We tested the packaged Linux laptop app with simulated communication. Physical USB behavior, power loss, live pairing, the Orca connection, real Filen transfers and upgrades on older cards still need separate tests. The backup list covers local recovery copies. Only a separate check in Filen can confirm that an uploaded file is there.

## Preview 42.12 independent review · 2026-12-27T18:44:53Z

The [independent review](PROJECT-STATUS.md#preview-4212-independent-review) reproduced two medium issues in Preview 42.12. No automatic repeat or unauthorized action was observed.

| Severity | Issue | What the test showed |
|---|---|---|
| Medium | Update status after failure or rollback | Link says “The Pi is up to date” even when CloudStick Home is still on the older version. |
| Medium | Unfinished work after a restart | After a restart, Link can show the Pi as idle and let someone request another task while the previous outcome is unknown. |

The updater keeps the installed storage software. Older cards still need a tested way to receive the storage fixes and roll back while preserving files, accounts, backup destination and pause settings.

This review used isolated test data, simulated connections and saved virtual Pi results. No new Pi boots, physical card writes, real pairing, USB or power-loss trials, Filen transfers or upgrade and rollback trials on an existing card took place. Current physical device health remains unknown.

## Preview 42.12 · 2026-12-27T18:15:47Z

The five findings from 42.11 have [offline fixes and tests](PROJECT-STATUS.md#preview-4212-test-record). Their independent recheck is pending. Earlier findings below apply to earlier builds.

The updater keeps the installed storage software. An older card still needs a tested way to receive the new storage changes and roll back safely while preserving files, accounts, the destination and the backup setting.

The virtual Pi used synthetic data and simulated external services. Link used the packaged apps with simulated communication. Physical USB behavior, power loss, real laptop pairing, Orca, Filen transfers and existing-card upgrades remain unverified for this version. The backup list covers local recovery copies. Only a separate check in Filen can confirm that an uploaded file is there.

## Preview 42.11 independent review · 2026-12-27T17:13:35Z

The [independent review](PROJECT-STATUS.md#preview-4211-independent-review) found five issues in Preview 42.11. The extra tests used synthetic data. They did not demonstrate lost files or unauthorized actions.

| Severity | Area | What can go wrong |
| --- | --- | --- |
| Medium | Saving setup progress | A card write error can let Guardian start before the Pi confirms that it saved the final setup record. |
| Medium | Backup list after a restart | A recent list from the previous boot can look current before the first successful check on this boot. |
| Low | Backup list on an open page | An open page can keep showing old counts without a warning. A slow storage request can leave Overview waiting. |
| Medium | Update results in Link | With an update source configured, Link rejects four valid replies from the Pi. Its next health check can fail too. |
| Medium | Interrupted maintenance | If the Pi stops recording an approved action partway through, Link can say it is still running and block other requests. |

The existing updater preserves the installed storage software. Installing the general helper alone would leave an older card without the new backup list behavior. Moving this change to an existing card needs a separate migration and rollback test with the drive, accounts, destination and pause setting preserved.

No new virtual boots, physical Pi access, card writes, real account sign-ins, Orca registration, live pairing, signed upgrades, scanner connections or Filen transfers took place. The current health of physical devices is unknown.

## Preview 42.11 · 2026-12-27T16:56:03Z

**Independent review pending.** The [42.11 tests](PROJECT-STATUS.md#preview-4211-test-record) cover the two concerns in 42.10. Both SSH starting states and drive preservation passed in the virtual lab.

The laptop checks used the packaged Pi handlers with simulated communication. No live pairing, Orca registration or remote maintenance took place. The virtual Pi uses a modified board description, offline dependency checks and substitutes for the USB controller and cloud backup. The lab disables printing, which produced CUPS warnings on restart. These checks cannot confirm a real power cut, physical USB behavior, Wi-Fi, external SSH access, large catalogs or Filen uploads. Signed upgrades and rollback on hardware remain unverified.

Link requires a paired, reachable Pi. A scheduled check alone cannot confirm a successful Guardian run. Website restart, Wi-Fi scan and update check require local approval. The earlier findings below remain as historical records.

## Preview 42.10 independent review · 2026-12-27T15:15:10Z

The [independent review](PROJECT-STATUS.md#preview-4210-independent-review) identified two medium concerns. The original SSH interruption cases passed.

| Severity | What can happen | How to verify the fix |
| --- | --- | --- |
| Medium | After setup turns Guardian on, a sudden stop before the final success record can leave it scheduled. Guardian can try to repair Wi-Fi while Accounts are still locked. | On a fresh card, keep Guardian off after incomplete setup and on after recorded success. Recheck both SSH starting states, ordinary errors, abrupt stops and the next boot. Preserve user settings and storage. |
| Medium | When updating the list of local backups times out, the last complete list can still appear available without a warning that the refresh failed. | Find where the initial check spends its time. Show the date of the last successful check and a clear message when a refresh is late or fails. Preserve the previous list until a complete refresh succeeds. Repeat individual and simultaneous starts. |

Both incomplete installations kept Accounts locked. No real Wi-Fi interruption, data loss or cloud upload was demonstrated. All three simultaneous inventory checks recovered after an initial timeout. The cause of the delay is still unknown.

## Preview 42.10 · 2026-12-27T14:57:30Z

**Hold physical testing and upgrades.** The [42.10 results](PROJECT-STATUS.md#preview-4210-test-record) show that the 42.9 remote login failure was fixed in the virtual lab. Independent review is pending.

All three simultaneous starts hit the 45-second limit while gathering the list of local backups. Each recovered on a scheduled retry. Both individual checks finished on the first try in about 23–26 seconds. The delay under load still needs investigation. This job does not transfer files to Filen.

This was an offline software test. The lab used a simulated USB controller, substitutes for network dependencies and a local backup service. Printing was disabled, which produced CUPS warnings. A physical power loss, SD card timing, USB transfers, Wi-Fi, a remote login from a real laptop, live accounts, Filen uploads and downloads, signed upgrades and rollback remain unverified on this build. Keep the working card intact. A fresh installation erases the destination card. The earlier results below are historical.

## Preview 42.9 · 2026-12-27T13:37:56Z

**Hold physical testing and upgrades.** The [42.9 tests](PROJECT-STATUS.md#preview-429-test-record) passed for the four findings and the temporary SSH warning. The 42.8 findings below are historical.

On an isolated copy with SSH already running and automatic startup off, we exercised the installed SSH startup code and recovery command in a test service. We interrupted the process after the change and before the final setup marker. The system reported that it needed to reload the settings. The recovery check refused to rely on them. SSH kept its process and the automatic startup setting stayed on at that point. On the next boot SSH remained inactive at inspection, Accounts stayed locked and the drive and setup records matched. After shutdown, the startup links and temporary SSH files were gone. The test does not establish when cleanup finished.

The first local archive inventory failed during all three simultaneous restarts. The virtual Pi used for the cleanup test reported a timeout at about 46 seconds. The next scheduled run took about nine seconds and succeeded. The normal guest also recovered automatically. The interrupted guest shut down before the next refresh. A separate boot with one guest passed on the first scheduled run in about 17 seconds with no failed CloudStick units. These timings suggest resource contention. They do not establish the cause on a physical Pi. This local list does not confirm an upload to Filen. The tests used emulated ARM hardware, a virtual USB controller and substitutes for online services. The test environment disabled printing and showed related CUPS warnings. The backup test used a local service that marked when it started. No physical Pi, live Filen transfer, signed upgrade, rollback or real power cut was tested.

Keep the working card intact. A spare image is a fresh installation and erases its destination. Signed upgrades and rollback require separate qualification.

## Preview 42.8 independent review · 2026-12-27T12:53:38Z

**Hold upgrades and unattended use. The review found one high and three medium issues. A supervised spare-card trial is conditional and has no approval yet.**

| Priority | Area | What can happen | Required check |
| --- | --- | --- | --- |
| High | Filen pause | Update recovery can request a restart after the user has paused backup. | Keep the latest user choice through an update, its cancellation and a restart. A paused backup must stay stopped. |
| Medium | Guardian | A final cleanup error can disable the Guardian timer even though setup has recorded success. | Keep the timer consistent with the saved result. Repeat cleanup and check Guardian after restart. |
| Medium | Laptop Manager | A failed connection or monitoring check can leave Continue available from an earlier success. | Require a fresh successful installation check after a connection failure. |
| Medium | Pi Home | Home can hide the SSH recovery warning if preferences are unfinished or unreadable. | Show the warning even when preferences cannot load. Check the setup panel and Home together. |

A separate usability check caught a brief false alarm. During successful setup both displays can report that SSH recovery is uncertain while cleanup is still running. Accounts stayed locked. The Pi cleared the warning on the next refresh. Keep a genuine recovery warning visible if cleanup fails.

See the [review evidence](PROJECT-STATUS.md#preview-428-independent-review). The earlier drive readiness delay still has no confirmed cause. The review did not establish physical backup integrity or qualify updates.

## Preview 42.8 · 2026-12-27T12:36:56Z

The three Preview 42.7 findings have local corrections and passed the [virtual checks](PROJECT-STATUS.md#preview-428-test-record). Independent security and data integrity review of 42.8 remains open.

- A first readiness check stopped once. The same check then passed on the same boot. Watch for timing issues when the drive refreshes.
- A previous test image allowed a second SSH listener after an interruption. The corrected image passed new virtual checks. Keep older images out of hardware trials.
- The virtual Pi used substitutes for USB hardware and online dependencies. Real power interruption and external account behavior remain unverified.
- A successful service start does not prove the contents of a Filen backup. Verify important transfers separately.
- Concurrent writes can change files while they are being read. A physical card, signed update and rollback each require their own qualification.

Previous findings below retain their original dates and scope.

<details>
<summary>Earlier records and decisions</summary>

## Current — combined integration accepted; owner merge gate remains

All11CodeRabbit findings are source-checked and addressed in the accepted dependent candidate. Parent PR6 alone remains uncorrected; do not use it as the completed tooling integration. Primary final acceptance is for the combined stack. Prior-SHA bot comments and run checks are not current-head approval; production/device/security-completeness limits persist. Correction passes2/2 exhausted; exact ordered merge approval outstanding.


## Current — parent findings corrected only in dependent candidate

CodeRabbit returned11parent findings. The dependent final candidate addresses five tooling/SSH issues and six reporting issues; exact primary review remains pending. Parent-only code is uncorrected, and PR7 bot results predate these changes. Correction passes2/2 exhausted; a blocking review stops further implementation. No source/hardware/security-completeness claim. See SUPPLEMENTARY-REVIEW.md.


## Current integration limits

No confirmed scoped primary hardening-review blocker remains. Hosted CI is absent; CodeRabbit draft reviews were skipped and manual review is pending. Pullfrog zero-additional-model-cost eligibility is unverified, so it is not dispatched. Merge authorization is outstanding. Dynamic executable wrappers, current device equivalence, writable-USB consistency and the installer desktop-helper dependency remain outside this acceptance. See [integration readiness](INTEGRATION-READINESS.md). Earlier issue entries retain their historical context.


## Ten executable-path call sites — local hardening accepted

Independent review1accepted the candidate; ownerapproved draft codepublication.
Piinstallation/merge remain gated. Ten directcalls avoid inheritedPATH, while otherwrappers/shebangs
and trusted installedbinary requirements remain outside scope. No claim that ten
deployed vulnerabilities were found or that the existing Pi was changed.


## Current — executable-path coverage remains bounded

Updated 2026-12-07T11:56:37.536946Z. Ten previously needs-context calls have a local preventive candidate, not deployed vulnerability proof or hardware acceptance. Independent review/publication is pending; other dynamic wrappers and env shebangs retain PATH dependence and require the future installer launch contract. Dated device coverage/hash observations remain historical. Earlier unresolved-ten wording below describes the pre-candidate assessment. See [focused report](EXECUTABLE-PATH-HARDENING.md).

## Static analysis disposition — not233confirmed bugs

Ten executable-path findings need launch-environment evidence before privileged
qualification; no exploit established. Other diagnostics are contextual/style/test
warnings in the completed assessment; source checks passed, owner approved reporting-only publication after the completed reporting-only blocks; formal verdicts retained. No fixes/device action.
See [report and limits](STATIC-FINDINGS-ASSESSMENT.md).



## DSI coverage limitation — metadata operation completed

The approved metadata-only snapshot tentatively categorizes2of6additional directories
as caches.28regular files/fourdirectories remain unknown; no content or names exported.
The44counterpart public reconstruction and25Python-file Trail graph are mixed-date
partial coverage, with five excluded deployed variants. See COVERAGE-MATRIX.md for
the current local mapping; earlier43/24/six counts are historical. No claim of complete current
deployed-source indexing. Further source access/sanitization is not authorized by the
consumed metadata package; any privileged read remains separately gated.


## Latest — consolidated verified readiness draft

ShellCheck/Bats configuration and SSH readiness are consolidated with the bounded
device baseline and explicit DecisionGate/Fleet/Gitleaks limits. See
[verified readiness](VERIFIED-READINESS.md). No new Pi/application/Gitleaks operation.
Prior dated preparation/blocker entries below are historical where superseded.

## Latest Physical Device Intelligence coverage limits

Successful2026-12-07T02:24:21Z collection supersedes the earlier SSH access blocker.
Six selected files remain protected, and28regular/6directory entries outside the
known list remain opaque and unclassified. No permission changes or further reads
were attempted. Five readable differences from main match retained original/deployed
evidence; none alone proves a fault or outdatedness. Fleet's restricted standalone
Pi integration is unsupported; no settings changed. Measurements are a dated
snapshot, not current live health or complete filesystem/hardware acceptance.

## Physical Device Intelligence — current collection blocker

The accepted unprivileged one-shot collection exited SSH255 without validated
output. Sanitized evidence cannot identify authentication, host-trust or connectivity
cause. Installed source and health were not observed; historical reports do not prove
current state. The receipt is consumed: no replay, privileged fallback, host-key
relaxation or Tailscale change. Existing trusted SSH access is the next dependency.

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
# Known issues and evidence gaps

## 2026-12-06T23:44:23.037228Z — HTTP installation complete

**Cooperative HTTP is installed.** Owner manual checksum-verified installation returned INSTALLED and retained backups. Separate unprivileged read-back at **2026-12-06T23:43:17Z** matched both installed hashes to the receipt, passed syntax, confirmed original folder permissions and website active/running with expected HEAD401/authentication challenge. Only the website restarted; USB, storage image, mounts, network, Funnel and credentials were unchanged. Selected-file verification is not authenticated-download, timing fault-injection or full hardware acceptance. Connected/writable USB residual risk and cooperative HTTP exclusions remain. Earlier failed updater packages/rollback and all counters are preserved; no new application test suite was run for this report. CodeRabbit prior draft skip/Pullfrog non-invocation remain unchanged; fixed source and scoped helper reviews supply the recorded acceptance. No active PR; PR4 merged. Next proposed work is bounded completion of the existing fresh installer for a spare SD card, then separately approved qualification/release. Suggested owner prompt: “Let us scope the existing installer for a spare SD card.”

## 2026-12-06T23:38:35.677091Z — Manual read-only patch validation next

The cooperative HTTP source is merged in PR #4 but **not installed**. The latest updater attempt rolled back before replacement publication and restored metadata. A dated read-only snapshot at 23:11:05 UTC found original source hashes, private permissions and active website/expected HEAD401. Owner-provided checks then identified one mismatched patch containing unnecessary unchanged UI context. The narrowed patch passed fixed review; a diagnostic-only warning containment correction independently passed 31 mocked checks. Two reviewed diagnostic files were privately transferred with checksum verification. Next: owner runs the supplied **read-only in-memory transformation check**, then coordinator assesses installation readiness. No consumed updater replay; no USB, network or credential change. Test/review evidence remains synthetic, and current health after dated observations is unknown. CodeRabbit prior draft skip and Pullfrog non-invocation remain unchanged; no fresh bot approval. Existing owner continuation and all prior counters persist; no new approval requested.

## 2026-12-06T22:23:59.126123Z — Authentication stop and source verification

The file-based attempt uploaded its verified private staging file, then stopped after three sudo prompts with no installation receipt. Owner requested another attempt. Scoped read-only verification at2026-12-06T22:20:04Z found no update process, both original application source hashes unchanged, and website active/running with expected HEAD401 challenge. Exact authentication failure cause is unknown. A newly observed private home-directory permission prerequisite would reject the current helper; a minimal privacy-preserving compatibility correction is being prepared before a fresh reviewed attempt. No blind replay or public permission widening.

Earlier dated readiness records below are historical.


## 2026-12-06T21:47:38.473122Z — R5 installation review accepted

R5 protected installation package independently ACCEPTED FOR ONE BOUNDED INSTALLATION. Independent22selected+five supplemental memory tests passed with zero failures/errors/skips; implementation81passes remain separate. Runtime guards and owner private TTY authentication are still required. No installation has run yet. Accepted source is merged; one coordinated update will preserve private configuration, back up originals, briefly pause only the website, restore metadata and verify health. USB/network/credentials remain outside the update.

Earlier dated blocked-package entries below are historical.


## 2026-12-06T21:36:52.778643Z — Persistent cleanup-state finding

R4 package review remains BLOCKED on one High cleanup/recovery integration defect: an initial lease-release failure can be forgotten by a later empty cleanup, permitting recovery with invalid original-file references. R5 is adding a persistent recovery-blocking latch and actual-main regressions. No Pi/transport/install action occurred; HTTP source is already accepted/merged. Independent11focused passes/three EROFS errors, five selected guards and four memory scenarios are separate from worker75passes. Owner continuation and earlier counters retained.

Earlier dated entries below are historical.


## 2026-12-06T21:24:41.375610Z — Protected update review findings

R3 protected installation review is BLOCKED on three concrete helper defects: missing final abort/deadline check before commit, pending lease-break state mistaken for released ownership, and recovery service calls before lease cleanup. No Pi/transport/installation action occurred. Owner-authorized continuation is correcting only these paths and adding regressions; application source remains accepted/merged. Worker61passes are separate from independent36passes/25 read-only fixture errors/seven supplemental scenarios. Prior preparation/review counts remain recorded.

Earlier dated entries below are historical.


## 2026-12-06T20:48:26.092793Z — Installation preparation stopped

Cooperative HTTP source is merged in PR #4, but NOT installed. Package preparation2/2 stopped without a safe executable candidate: concurrent file/directory mutation cannot be excluded under the current narrow installation scope. R1 remains rejected by independent review. Eight focused reproductions/counterexamples and four retained checks passed; these reproduce limitations, not a corrected installer. No Pi/transport action occurred. Final package review2/2 remains unconsumed, and execution attempts are0. Existing owner installation approval and all prior source/review budgets are preserved; no automatic third package attempt.

Earlier dated readiness/correction entries below are historical.


## 2026-12-06T20:44:36.179975Z — Installation helper review blocked

PR #4 is merged. Installation package R1 was BLOCKED by independent review: a filesystem race can redirect a privileged write or accept a different file descriptor after validation. No Pi/transport action occurred. Final package correction2/2 is preparing; application source remains accepted and unchanged. Reviewer35passes/eight read-only fixture errors and two finding probes remain separate from package worker43passes. Package review1/2 consumed; no old source/review budget reset or automatic third package attempt.

Earlier dated package-readiness records below are historical.


## 2026-12-06T20:33:01.889263Z — HTTP merged; installation preparing

Owner explicitly approved merge and installation. PR #4 merged normally at2026-12-06T20:31:25Z as 4de75fc3fae1d213ab7f8f92969afa8834358267. The accepted cooperative HTTP source is on main; Pi installation has NOT occurred. Minimal private installation package preparation1/2 is underway, followed by separate fixed review and owner TTY authentication. No application correction or old-budget reset; implementation1/1 and review1/1 remain consumed. Prior87 worker passes/one skip and independent46 passes/41blocked methods/57 environment errors/one skip plus29 memory scenarios retain their exact source scope. CodeRabbit skipped draft; no fresh bot approval, Pullfrog not invoked. No Pi action in this merge/reporting step.

Earlier dated records below are historical.


Updated 2026-12-06T20:27:26.518655Z. The cooperative HTTP candidate is independently accepted and published in draft PR #4 to main. Source commit b5296601053fa7821b2b6d3b12e80a12e493f4bd has exact reviewed tree 86d2a4977201c8f2d725ac91f0a11d79f84d61f8. Implementation: 87 passed/one root-only skip. Independent review: 46 passed, 41 methods blocked by temporary-directory restrictions (57 environment-error records), one root-only skip; 29 supplemental memory scenarios passed. No blocking findings. CodeRabbit skipped the draft; Pullfrog was not invoked. This candidate is NOT merged or Pi-installed. The 600-second budget is cooperative, with documented overrun exclusions and no hard temporary-output disk quota. Connected/writable USB residual consistency risk remains accepted. Implementation1/1 and review1/1 consumed; prior HTTP2/2 retained.

## Current source findings

| ID | Severity / status | Source evidence and effect |
|---|---|---|
| INSTALL-01 | Resolved for this update | Owner-approved R3 cleanup exception passed scoped review; update completed with validated receipt and separate verification. Prior blocked packages remain retired. |
| K-01 | Accepted operating limitation; retained risk | Host-writable FAT plus Pi read-only access has no consistent-snapshot guarantee. Owner requires connected/writable operation; installed guards reduce detected failures only. No new small fix or repeated acknowledgement. |
| K-02 | Mitigation merged and installed; timing exclusions retained | Cooperative600s application budget and bounds passed scoped independent review; exact wall-clock closure remains outside contract. Implementation1/1 and review1/1 consumed; prior2/2 retained. See [proposal](HTTP-COOPERATIVE-PROPOSAL.md). |
| A-01 | Merged and installed; PR #3 | [Coordinator](../installer/payload/opt/cloudstick-storage/coordinator.py#L345) and [provisioner](../installer/provision.py#L289) reject redirects and close HTTPError responses. Direct protected-401/local-200 predicates and other gates remain. 38 worker passes/one skip; independent review accepted. Installed and selected-file verified at 2026-12-06T19:14:28.276619Z. |
| A-02 | Merged and installed; PR #3 | [ZIP response](../installer/payload/home/pi/cloudstick-direct-v2/server.py#L238) now marks response started before sending headers, avoiding a second response after caught header/stream errors. 41 worker methods passed; scoped independent review accepted. Installed and selected-file verified at 2026-12-06T19:14:28.276619Z. |
| R-01 | Low; reporting copy corrected | Removed the unconditional “nothing merged” phrase and stale branch/PR wording. Reporting text only, no backend/Pi logic changed. |

## Capabilities and verification gaps

- Current Backup V1 complete physical workflow/catalog state was not inspected. Historical disposable backup/restore and emergency copies remain completed evidence.
- Current reconstruction/activation integration and fresh-device commissioning remain unqualified. Disabled activation reference is separate from historical storage expansion.
- mtools has no installed query row and expected mcopy/mdir are absent. rsync/dosfstools are installed; expected administrative FAT tools exist despite unprivileged PATH omissions. No tool was installed/invoked.
- Full desktop transition imports uncaptured helpers. Fresh installer deliberately leaves privileged browser repair unprovisioned and Guardian/clock timers disabled by default; the reference device's timers are enabled. Actual deployed credentials were not inspected.
- Real captive-portal/failover and power-loss behavior remain specific gaps, not automatic tasks.
- Six protected files were not freshly hashed. Dated source/install receipts remain; no consumed export was reused or denied path retried.

## Closed work remains completed

The original 13 Pi-source fixes and 1 installer-tool correction remain done. Stage09's earlier redirect fix and individual-download response fix cover different branches from A-01/A-02. Partial guards are installed; no full HTTP budget is reset.

[Coverage](BASELINE.md), [current component status](PROJECT-STATUS.md), [test/history evidence](TESTING.md), [chronology](CHANGELOG.md).

<details>
<summary>Earlier dated findings and resolution snapshots</summary>

Pending/candidate descriptions below preserve their original dates. They are not a second current work queue.

# Open issues and missing evidence

## Provisional baseline accepted and merged — 2026-12-06T16:03:36.907218Z

The owner accepted the provisional source baseline with documented limitations and approved merging PR2. GitHub confirms merged commit3a3de898bb0e833a4635b32f47b51fab8bb66bd4 at2026-12-06T16:02:06Z; accepted head8cd1a598, normal merge preserves history. Main now contains the source, README and status. Main14closed/twoopen and separate qualification/capability gaps remain. No current-head checks at precheck; scoped local/independent evidence and historical bot-review limits retained. No Pi action, branch deletion, forcepush, protectionbypass, release or retryreset. This is owner acceptance of a provisional source baseline, not full production/hardware qualification.

Next: Use main and this status as the accepted provisional baseline. Await the owner's next bounded maintenance/development request; no automatic further changes or hardware operations.

## Normal individual and ZIP downloads verified — 2026-12-06T15:16:28.449595Z

Owner-authorized normal website check passed. The existing signed-in browser reloaded and Files/Diagnostics navigation worked without horizontal overflow at the tested desktop viewport. One individual PDF download completed with byte count matching its listing and expected PDF start/end markers. One-file ZIP completed, passed its CRC read, and contained bytes identical to the individual download. Both downloaded local test copies were removed. File names, contents and hashes are not published. No source/config/service/USB/network/auth changes or induced writes; ordinary bulk ZIP temporary staging only. The host did not expose mounted media for synthetic-fixture creation, so no host fixture was written or USB state changed. No original-host byte comparison, PDF semantic rendering, concurrent-write/interruption test or full hardware acceptance. Main14closed2open; installed mitigation reduces risk, no snapshot guarantee. Historical bot reviews retain original SHA scope; PR2 remains provisional, draft and unmerged.

Next: Owner reviews provisional PR2 for baseline disposition with documented remaining limitations. No further automatic code changes, repeat test loops, concurrent-write tests, USB state changes, backup/restoration or merge.

## Observed-change safeguards installed and verified — 2026-12-06T15:00:12.957896Z

Accepted source commitdd17fb4 is installed. Separate read-only verification at 2026-12-06T14:53:13.373751+00:00 confirms exact expected source SHA25682a10da761ae485d529cc70141f1b3223bced223f878c099fbf8d33e1ca88a6f, syntax, active/running website and expected unauthenticated HEAD401/authentication challenge. Deployment terminal exited0; retained output unavailable, mutation not replayed, protected backup not directly rechecked. USB remains connected/writable; no extra image/engine, gadget/refresh/network/auth changes. Individual downloads use one100ms selected-file sample and bounded read/change checks; finalchunk withheld on detectedfailure. Bulk keeps existingchecks and gives503 on detectedchange; no bulk quietwindow. Worker36tests passed; independent22methods+30memoryscenarios passed,4originalcases reproduced,14methodsblocked/28sandboxerrors. No actual USB-file download/live write/timing/hardware test. This reduces risk but gives no hostbusy/completion/snapshot guarantee. Main14closed2open; historicalbots not freshapproval; PR2draft/provisional/unmerged.

Next: Owner reviews completed safeguards and provisional draftPR2. Normal USB stays connected/writable; observe normal use without deliberately changing storage/services or inducing failures. Further implementation, hardware tests and merge need separate bounded decisions.

## Download safeguards accepted; installation awaiting authentication — 2026-12-06T14:51:25.525536Z

Observed-change safeguards passed fixed independent review and are published asdd17fb4 (exacttree1b008c63). Worker36tests passed; independently22methods+30memoryscenarios passed,4originalcases reproduced;14methodsblocked by unavailable temporary fixtures/28environment-error records. Pi installation awaits private sudo authentication in the existing terminal; no deployment success claimed. USB stays connected/writable; no extra image, engine or hostwrite pause. Single files get one100ms observation plus bounded transfer checks; bulk reuses existing checks with retry503. Main14closed2open; no fullsnapshot/wholeHTTP/hardware/merge acceptance or freshbotreview.

Next: Owner enters Pi password privately in Apply reviewed download safeguards terminal only while actual sudo prompt is active, then says Done. Coordinator reads result and verifies installed hash/website/HEAD401 without replaying mutation.

## Observed-change safeguard candidate — 2026-12-06T14:43:49.053852Z

Owner resolved the operating requirement: conventional USB stays connected and writable during normal operation. Local observed-change safeguards candidate (attempt1/2) adds one 100ms selected-file metadata observation and bounded individual reads, withholding the final advertised chunk on detected change. Pre-header failures return503; failures after headers abort without an appended error. Bulk retains existing traversal/ZIP staging/length/growth/size-time/CRC checks, returning503 for detected file changes, with no sampling wait. This is risk reduction only: unseen host buffering and cached/same-size changes remain possible; no quiet/completion/snapshot/integrity guarantee or USB-wide busy detector. Main board remains14 closed/2 open (writable-FAT consistency and whole-request HTTP duration). Candidate only, pending separate fixed independent review and deployment; no Pi/network/service/auth change, commit or push. Existing bot reviews remain prior-SHA evidence; no new CodeRabbit/Pullfrog acceptance.

Next: Coordinator obtains separate fixed independent review of the exact staged tree; no worker publication or deployment. Preserve previous exhausted HTTP2/2 and completed input-only1/1 budgets; this mitigation uses implementation attempt1of2.

## USB consistency requirement decision — 2026-12-06T14:28:21.694021Z

Existing-source assessment completed: Pi-local locks and read-only remounts do not exclude host writes; website/ZIP checks detect some changes but do not create a coherent snapshot. No safe small refresh-only fix under continuously writable/no-eject USB was established. Recommended requirement: host completes and safely releases storage, then a controlled exclusive reading window. Host support is unknown; cable-connected and continuously writable are different. See [architecture assessment](ARCHITECTURE.md#smallest-practical-direction-and-owner-decision). No code/Pi changes or tests this task, no observed-corruption claim. Main board14 closed/2 open; input mitigation remains installed. Existing bot reviews are historical; fixed Astrahigh assessment exited0. PR2 draft/provisional/unmerged.

Next: Owner decides whether trustworthy downloads may require a controlled exclusive reading window after the connected computer finishes saving and safely releases the drive. If continuous writing is mandatory, retain the limitation; no small refresh patch is justified.

## Input protection installed and verified — 2026-12-06T14:18:41.002361Z

The accepted15s header/body input mitigation (source commit3c01c6e) is installed on the Pi. Separate read-only verification at 2026-12-06T14:18:41.002361Z confirms exact expected source hash, syntax, active/running website and expected unauthenticated HEAD401 with authentication challenge. Private configuration preserved; no file-download or live slow-client test. Original rollout terminal output was unavailable after terminal host loss; installation was verified without replaying mutation. Protected code backup was not directly rechecked. Worker26 tests passed; independent reviewer22 passed/4 sandbox fixture errors, optional socket smoke sandbox-denied. Main board remains14 closed/2 open: whole-request HTTP duration and writable-FAT consistency. No fresh CodeRabbit/Pullfrog approval or hardware qualification. PR2 remains provisional, draft and unmerged.

Next: Owner reviews provisional draft PR2 and its two remaining limitations. No automatic further full-request deadline attempt, storage redesign, hardware test or merge.

## Input protection accepted; installation awaiting authentication — 2026-12-06T14:16:04.785345Z

Input-only protection independently accepted and published as 3c01c6eda094cfb782a2df6746a92e23578d2814. Reviewer22 tests passed,4 temporary-fixture environment errors; optional socket smoke denied by sandbox. Worker26 tests and owned socketpair smoke passed separately. The existing guarded website-only update is waiting at the Pi sudo prompt; deployment not yet verified. Public header/body reads each have15s absolute windows; auth, handlers and downloads remain uncapped. Main board stays14 closed/2 open; whole-request HTTP duration and writable-FAT consistency remain unresolved. Historical CodeRabbit/Pullfrog results do not approve this commit. No further source attempt, hardware work or merge authorized.

Next: Owner enters Pi sudo password privately in existing Apply reviewed website input protection terminal only while actual sudo prompt is active; coordinator reads deployment result, verifies website-only restart/hash/HEAD401 receipt and publishes final status. No new code attempt or approval expansion.

## Partial HTTP input mitigation candidate — 2026-12-06T14:05:35.640404Z

Owner-approved partial HTTP input mitigation candidate, attempt1/1: public request-line plus headers share one absolute15s window; public bulk body reads have a separate15s window. Raw socket refills use remaining time beneath one owned buffer. Idle15s and existing ZIP45+180 remain; auth, handlers and download lifetime are uncapped. Main findings remain14 fixed/2 open (HTTP overall and writable-FAT consistency). Original focused14:4 failures/10 passes; candidate14 plus baseline8/diagnostics3/provenance1 pass (26). Synthetic local evidence only; no Pi access/change, commit, push or hardware acceptance. Independent candidate review pending; CodeRabbit/Pullfrog prior-SHA results are historical.

Next: Coordinator obtains the separate fixed independent review of the staged input-only candidate; no second automatic implementation attempt. Publication and website update remain coordinator-owned after acceptance; no merge or hardware work.

## HTTP final implementation stopped safely — 2026-12-06T13:34:06.843255Z

Owner-approved600s/15s policy is **not implemented**. Sourceattempt2/2 produced no safecandidate and no application/test/payload changes. Virtualsubprocesspipe registration/authreader boundaries remain unresolved;12existingtestspass and2virtualdemonstrations are not deadlineacceptance. No newindependentreview, publicationofcode, website/Pi/network/service action. Bothsourceattemptsretainhistory; no automaticthird/reset. Ownerdispositiongate_5e435cbbf98e pending: provisionalbaselinewithknownlimitation orseparatelyscopedalternativeproposal. Main16: **13 Pi-source fixes + 1 localinstaller fix; 2 unresolved**.

## HTTP final source attempt safety stop — 2026-12-06T13:29:44.832057Z

Owner approved CD-HTTP-DEADLINE-SCOPE-20261206-R1 (600s total, 15s headers/body). Final source attempt2/2 stopped without application edits: a complete cancellation-safe implementation was not established. Virtual injection into local stdlib subprocess pipe acquisition before cleanup registration leaves two synthetic endpoints unowned; authentication also delegates to an unrestricted read_bytes read. Whole-call deferral is not a demonstrated bounded solution. These are unresolved implementation boundaries, not proof that the approved design is impossible. Baseline8/diagnostics3/provenance1 pass; payload verifier passes. No fixed candidate, independent review, bot review, Pi access/change or hardware acceptance. Main16 remains13 installed Pi-source fixes +1 local installer +2 open. No automatic third source attempt.

Next: Coordinator records final HTTP attempt2/2 safety stop and presents unresolved implementation boundaries to owner; no automatic third attempt, publication or website update.

## HTTP deadline safety assessment and duration decision — 2026-12-06T13:23:43.893053Z

No HTTP application edits. A wrapper-only asynchronous alarm can doubleclose a raw descriptor during ownership transfer; virtual reuse also demonstrates risk to the local-control thread. FixedAstrahigh/read-onlyassessment confirms broader cancellation-safe cleanup/traversal/child handling plus explicit duration policy is needed. Existing12tests pass; no fixedcandidate/hardwareclaim. [Bounded proposal](HTTP-DEADLINE-PROPOSAL.md): 600s total public request,15s headers/bodyread, existingidle15/ZIP45+180 preserved. Downloads >10minutes would abort cleanly. Owner gate_b8f3e85e9218 pending; finalsourceattempt2 remains unconsumed, no reset. Main16: **13 Pi-source fixes + 1 local installer fix; 2 open**.

## Guardian timing source installed — 2026-12-06T13:11:10.515922Z

Reviewed code `c08fd72` /5d770177 installed68a9controller, hash/syntaxPASS/ownermode preserved/protectedoriginal.140total/80trial/60reserve; full30activationwindow checkedafterstateI/O andatcommandadmission. Worker30passes; owner-authorizedfinalfixedreview22passes, no blockers. Earlierinterrupted1/BLOCKED2 and source2/2 retained, exceptionreview3consumed. No nmcli/curl/profile/settings/service/timertrigger/failover; nextnaturalinvocation source only. CooperativeOS/SD/NMlimits remainunqualified. Main16: **13 Pi-source fixes + 1 local installer fix; 2 open**.

## Guardian final correction — 2026-12-06T12:52:34.476973Z

Final Guardian budget correction, implementation2/2: target activation requires the full existing30s command allowance after state I/O and again at the command boundary. Five-second/millisecond/below30s windows defer with no activation or rollback command; helper cap cannot truncate target activation. Focused17 + selector4 + provenance1 + baseline8 =30 passes; verifier PASS. Expanded tests failed on first candidate (17 methods, five failures). Controller140/trial80/reserve60, Guardian150 and service240 unchanged. Candidate only, no Pi access/change or installation; main board remains13 fixed/3 open. Independent review2/2 (including interrupted1) exhausted; completed review blocked first candidate tree7bb513e97e968e80cbebc27ef4b7b69d667107f1. Correction needs independent review but no automatic third implementation or new review task bypass. No current-head bot, runtime or hardware acceptance.

Next: Coordinator presents the exact staged final correction and requests an explicit owner review-budget decision; stop automatic work, publication and installation pending that decision.


## Guardian rollback-budget candidate — 2026-12-06T12:41:05.677080Z

Guardian rollback-budget local candidate, attempt1/2: cooperative total140s, trial80s, rollback reserve60s (30s activation +20s active-identity verification +10s margin), under unchanged Guardian150s. Every trial subprocess uses remaining time; expired discovery stops without mutation. Failed/timeout/partially successful or exceptional target attempts restore previous identity with bounded commands and explicit rollback failure. Focused14 + selector4 + provenance1 + baseline8 =27 passes; verifier passes. Original focused14:4 pass,8 failures,2 errors; modeled slow path begins restoration at160s and completes at210s, crossing parent150s. No Pi access/change, network/service/config/endpoints, commit or push; candidate NOT installed or independently reviewed. Main16 remains12 Pi-source fixes +1 local tool fix +3 open. Scheduler/process termination/blocked filesystem I/O are not hard real-time guarantees; actual failover/hardware proof remains unqualified.

Next: Coordinator obtains separate fixed independent review of the exact staged candidate, then evaluates separately authorized publication/source update; no live failover or hardware qualification.

## Legacy recovery shared-lock source installed — 2026-12-06T12:36:05.920557Z

Reviewed code `c288ab0` /36c5f604 installedStage091f1f/coordinatorf9fa/backuppin1dfa/actualrestorepinf0b0. Fullcodepin/syntaxPASS, protectedoriginal4files, livepinformat/unrelatedentriesretained. Sharedlock/foreigntransaction/private-mount admission nowguardslegacy prepare/recover through finalverification. Worker40pass1skip; independent7pass/25temp-envrecords distinct. No actualprepare/recover/backuprestore/journal/image/service oractivation. Main16: **12 Pi-source fixes + 1 local installer fix; 3 open**.

## Maintenance responsiveness source installed — 2026-12-06T12:23:56.621255Z

Reviewed code `1760877` /b4099221 installedsourcec2998824, hash/syntaxPASS, originalownermode preserved/protectedbackup. Worker23passes, independent19passes/4baseline-temp-errors. One bounded job keeps requestloopavailable and prohibits overlap. No restart/socketactivation/livejob; sourceappliesnextnaturalstart, existingprocessversionunknown. Main16: **11 Pi-source fixes + 1 local installer fix; 4 open**.

## Maintenance responsiveness candidate — 2026-12-06T12:17:34.893990Z

Local maintenance responsiveness candidate, attempt1/2: one non-daemon repair thread, busy admission until thread completion, serialized state I/O and joined exit. Event-driven synthetic focused5 plus accepted-job6, baseline8, diagnostics3 and provenance1 pass (23 total); verifier passes. Original focused5 fails (3 failures, 2 errors). No Pi access/change, restart, installation, commit or push; runtime maintenance version remains unverified. Separate fixed independent review pending; main16 remains ten Pi-source fixes plus one local installer fix and five open.

Next: fixed independent review of the exact staged tree by coordinator. Focused command: `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_maintenance_responsiveness.py`; shared fixture isolates actual auth load, fd3, sockets/select, commands, sleeps and memory state. Prior installed accepted-job source remains dated evidence; this candidate is not installed.

## Backup receipt ordering fix installed — 2026-12-06T12:12:54.805211Z

Reviewed code `b234775` /447eeb8f installedexecutor5ab79e99 and actualrestorepin4cda7c1c (reviewedJSONvalues, originalformat/otherentries retained). Code-pin hashes/syntaxPASS; protectedoriginalpair. Journalrecordsverificationbefore exposing receipt; recoverreportsarchiveverification and explicitly doesnotcheckpublication. Worker40passes, independentfocused7/provenance1passed with10tempfixtureerrors separately. No realbackup/restore/journal/image/service actions. Main16: **10 Pi-source fixes + 1 local installer fix; 5 open**.

## Backup receipt ordering final correction — 2026-12-06T12:06:23.716420Z

Final logical attempt2/2 retains journal-before-receipt ordering. Explicit recover retains RECOVERY_COMPLETE for service recovery, labels backup_verified as archive verification recorded, and states receipt publication not checked. Catalog/restore still require the actual receipt; no new journal fields or republishing. Seven focused memory tests cover true/false explicit recovery with no receipt inspection and a receipt visible before directory-sync failure: durable verification precedes visibility, outer main raises, owned recovery runs and no BACKUP_COMPLETE prints. Fresh selected suites: focused7, ownership6, backup8, restore6, provenance1, catalog4, baseline8 (40 passes); verifier/status/diff pass. Prior38 and original three ordering failures are historical attempt1 evidence. Candidate NOT installed; nine Pi-source fixes + one local installer fix + six open unchanged. No Pi/network/service/hardware, commit/push or external review in this task. Separate fixed independent review pending; no automatic third implementation attempt.

Next: coordinator obtains separate fixed independent review of the exact staged candidate, then evaluates separately authorized publication/source update; no merge or live backup/restore. Earlier entries below retain their original evidence limits.

## Backup receipt ordering candidate — 2026-12-06T12:03:01.282061Z

Backup receipt ordering candidate only, attempt1/2: durable BACKUP_VERIFIED archive-verification journal now precedes success receipt publication. Original focused5: three failures; candidate focused5, ownership6, backup8, restore6, provenance1, catalog4 and baseline8 all pass (38 total). Installer verifier/status/diff pass. Memory fixtures intercept device effects and model durable state independently. Receipt absence does not mean completed backup; no republishing workflow added. Separate fixed independent review pending; no Pi access/change, commit/push or real backup/restore. Main16 remains nine Pi-source fixes plus one local installer fix and six open; current candidate is not installed or qualified.

Next: coordinator obtains independent review of the exact staged tree. Earlier reviews retain their reviewed SHA limits; no new CodeRabbit/Pullfrog approval.

## Maintenance accepted-job source installed — 2026-12-06T11:59:57.066002Z

Reviewed code `7f3123b`, exacttree9e41685a, installed source9b4b6416 with hash/syntaxPASS, original owner/mode preserved and protected original backup. Worker18passes; independent14passes/4tempfixtureerrors, original six assertions reproduced. No restart/socketactivation/livejob; correction applies on next natural process start, existing process version unverified. Main16: **9 Pi-source fixes + 1 local installer fix, 6 open**. Blocking accept-loop still open.

## Maintenance accepted-job candidate — 2026-12-06T11:51:55.673241+00:00

Local attempt1/2: accepted jobs survive response send/connection-close errors and run once through the existing repair path. Focused6, baseline8, diagnostics3 and provenance1 pass (18 total); verifier PASS. Original send/close cases remain pending with zero repair commands; original suite has six failing assertions/subcases across three methods. Auth, sessions, rate limit and allowlists unchanged. No Pi/network/real maintenance, commit/push or hardware acceptance; eight Pi-installed plus one published local installer-tool fix and seven open remain unchanged. Independent review pending; older CodeRabbit/Pullfrog results retain their SHA limits. Base ccae8268bec6f26ec6d9978c81e74115bc4bb5ea on existing PR2 branch.

Next: coordinator evaluates exact staged tree and obtains separate fixed review before publication or separately authorized deployment. Separate blocking accept-loop issue remains open.


## Installer staged guidance accepted and published — 2026-12-06T11:48:49.189598Z

Code `1ef95e9` accepted at exact tree b8c4d3c. Staged package instructions now use included verifier/manifest and pinned public guidance; source README and payload/pins remain unchanged. Worker11passes/1rootskip; independent6passes/5tempfixtureerrors/1skip, integrity/status/provenance/diff PASS. **8 fixes installed on Pi + 1 local installer-tool fix; 7 open.** No Pi update, real installation or hardware qualification.

## Installer staged guidance candidate — 2026-12-06T11:44:57.838955Z

Stage now writes a dedicated package README with local verifier/manifest links and pinned public installation/testing guidance. Source installer README and payload/manifest/pins remain unchanged. Original regression: two escaping link subtest failures; candidate staging3, provisioner7 and provenance1 pass, one root-only fixture skipped. Payload verifier/status/diff checks pass. Local temporary-home fixtures only; no Pi, network, installation or publication. Main16 remains eight Pi-installed/eight open; one local installer-tool fix is separate. Independent review pending; prior reviews retain their SHA limits. Base 1d1eab92440736730c8897eeb10bbde81159e579, existing PR2 branch.

## Rollback durability fix installed — 2026-12-06T11:40:19.261257Z

Reviewed code `4e1ea08` installed with matching core/coordinator and backup/restore code pins. Source/pin hashes and syntax PASS; protected original code backup retained. Replay now repeats both necessary directory-sync barriers before success. Worker38passes/1rootskip; independent provenance1/checks passed, filesystem fixtures temp-blocked. No module execution, service actions or backup/restoration/image operations. Main list: **8 installed, 8 open**; hardware qualification remains separate.

## Rollback parent-sync durability candidate — 2026-12-06T11:34:23.911222Z

Local candidate only, attempt1/2 on verified base `bcd643a81fa188df4e1093c5260858cabb3d72b1`, existing PR2 branch. AFTER layout verification now precedes a directory durability barrier for candidate and rollback parents (one sync if shared), before final checkpoint. Sync failures propagate; replay reattempts the barrier. Identity/layout, atomic exchange and rollback protection remain in place. Original focused suite: four methods, eight failing subtests; candidate4 pass. Activation6, backup8, restore6, ownership6, provenance1, installer7 pass/1 root-only skip: **38 passes, 1 skip** total. Initial installer verification exposed the restore pin's nested backup-pin hash; corrected locally, dependent restore/provenance/installer checks rerun successfully.

No Pi access/change, real storage operations, network, commit/push or current-head CodeRabbit/Pullfrog claim. Independent review pending; seven installed/nine open remains unchanged. Original/export/deployed inventories and installed seven fixes retained. These synthetic namespace/failure tests do not establish power-loss or hardware acceptance. Next: coordinator evaluates exact staged candidate, then separate fixed review; any later installation requires a minimal coherent source/hash delta, never whole candidate pin files.


## Wi-Fi selector fix installed — 2026-12-06T11:31:04.385943Z

Independent review accepted code commit c2c31a8 / tree c8f77cfd. Installed source SHA256 `c2cba97b814cc94b3b81b5478d8fc23c22939d16b7ee3ed8098998bec24aa923`, syntax PASS, ownership/mode retained and protected original code backup. Four synthetic selector tests plus provenance1 independently pass; original has two expected failures. No scans, profile changes, module execution or service restart. Main tracked list: **7 installed, 9 open**. No hardware or failover qualification.

## Mode admission and HTTP-check fixes installed — 2026-12-06T11:08:05.412910+00:00

Reviewed1279bbe/843 mode guard and prior47dc HTTP fix installed with coherent five-file source/pin delta. SourceStage07=1248e6f0, Stage09=268c7d77, coordinator=6945bb27, backup pins=caaca89f; actual restore pins=9a90e745 (same reviewed JSON values, existing formatting retained). Pre/post all code-pin hashes and syntax PASS; protected originals retained. Zero service/import/journal/USB/network/backup/restore actions; restoration NOT activated. Worker34passes/1rootskip+9disposables; independent memory6groups+9virtual cases and provenance1/checks passed, focused filesystemfixtures temp-blocked. Main16:6installed,10open; next observation-only Wi-Fi candidate eligibility.


## Stage07 mode admission candidate — 2026-12-06T10:18:52.019183Z

Stage07 snapshot and load now share exactly the existing 0600/0644/0640/0444 whitelist. Original disposable fixtures accepted 0400/0440/0500 snapshots then refused load; candidate refuses before journaling or later service operations. Six focused tests cover all modes, unit metadata on refusal, symlink/type/groupwrite/owner/hardlink guards and zero later rehearsal/backup mutation callbacks. Ownership6, backup8, restore6, provenance1 and installer7 pass; one root-only installer fixture skipped (34 total passes). Stage07 disposable self-test passes9 partial-mask recovery cases; installer verify passes. Two initial focused fixture failures (owner mismatch rejected at workspace and hard-coded root owner) were corrected locally; final6pass. No application retry or prior budget reset.

Required candidate-only hash cascade: Stage07 → Stage09 dependency constant → coordinator constants → backup pins → restore pins, plus manifest/inventory candidate hashes. Stage09 HTTP body unchanged; original/export/deployed49 records unchanged. No full candidate manifest may be copied to the live system: installed legacy HTTP dependencies differ. Independent review pending; no current-head CodeRabbit/Pullfrog approval claimed. Last verified project SHA `9058840460ee18d845e85698e7cdb64311346f47`, existing PR2 branch; no network recheck/publication. Stage07 attempt1/2. No Pi access/change, systemd, network, real backup/restore or hardware qualification in this task. Live website398d/catalog6ad/executor6d/livepins3861 remain dated observations; current health unknown. Main16 remains4installed/1reviewed-candidate/11open pending review of this additional candidate.

Next: coordinator independently reviews the exact staged tree and then handles authorized publication and separately scoped coherent minimal code/pin update; no merge or recovery activation.


## Backup ownership guard installed — 2026-12-06T10:13:23.909904+00:00

Reviewed3c977a2/tree329cc989 installed as executorSHA256 `6d56d94eed3044ddea928a29002c425a67a2bb430cc64fcf2499a3ae30d937a8`; actual live pin manifest `3861e5c39b66ef2c121111365201434afcb44acce640c084ce7d2461d50c93c0` changes only matching executor entry, preserving other live dependencies. Protected original pair retained; syntax/JSON/hash verified. Zero service actions/imports/backup/restore/journal or image operations.36selected local passes; independent acceptance with memory-fixture6 and supplemental4 plusdiagnostics3/provenance1 passes, normalownership fixtures temp-blocked. Diagnostics auth fixture now intercepts actualread_bytes, runtimewebsiteunchanged. Main16:4installed,1candidate-only,11open; nextsourceissue Stage07 mode admission.


## Backup ownership candidate — 2026-12-06T10:04:30.999628Z

Backup automatic recovery now requires this invocation to have durably written PREPARING and the journal kind, operation ID and image identity to match. Synthetic original run: 6 tests, 5 failures (including identity subcases); candidate: ownership6, diagnostics3, baseline8, catalog4, provenance1, backup8 and restore6 all pass (36 total); installer verify passes. Diagnostics auth fixture now mocks read_bytes and asserts interception; website source unchanged. Local candidate only, independent fixed review pending; no new Pi access/change, publication or hardware acceptance. Backup attempt1/2 and diagnostics fixture attempt2/2; prior budgets unchanged.

Next: coordinator obtains independent fixed review of the exact staged tree, then handles authorized publication and separately scoped source update; never copy full candidate pin manifests onto Pi because recovery47dc and coordinator candidates may be uninstalled. No merge or actual backup/restore is authorized.

## Diagnostics fix applied to running website — 2026-12-06T10:00:55.286123+00:00

Reviewed1eebc00/f504tree installed as websiteSHA256 `398d9ec64c490822873a48c5694cf66ac835c9f1b5cf9b3b9f5179a85a635db7`; private settings/downloadfix retained, originalcodebackedup. Website-only restart verifiedactive/running and expectedunauthenticatedHEAD401; no rollback.16selectedlocaltests and4independentpasses; original3outagefailures reproduced synthetically. NoactualUSBoutage/full diagnosticssuite/filedownload orhardwaretest. Three main fixes installed; onecandidate-only and12open of16mainitems. Nonblockingtestauth read_bytes isolation cleanup queued with next scopedbackuptransactionownership fix.


## Diagnostics mount-gate candidate — 2026-12-06T09:52:02.263864Z

Root diagnostics now dispatches before the unchanged USB mount/shared-folder gate in the local candidate. Original source returns503 in three synthetic cases (missing mount, permission failure, mounted root with missing shared folder); candidate returns200 with17 JSON results and zero USB descriptor opens. Focused3, baseline8 (including8 download subcases), catalog4 and provenance1 pass:16 tests; payload verifier passes. Diagnostic commands and status/staleness logic unchanged; subprocess, HTTP and system reads mocked. Attempt1/2; prior budgets unchanged. No Pi access/change, commit, push or deployment in this task. Candidate has no independent approval yet; historical CodeRabbit/Pullfrog reviews retain their original SHA limits. Last verified local SHA3cd1538e154f556b8f4caccf36fb6db858e5d02a on rtariq2015/milestone-0-baseline, draft PR2; no remote recheck. Website download fix remains deployed a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da; catalog remains deployed6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24 from65b21f8; recovery47dc20f remains candidate-only. Dated49 original inventories remain historical; current device health unknown after snapshots. Next: coordinator obtains fixed independent review of the staged tree, then handles authorized publication and safe website update after acceptance; no merge or hardware qualification.


## Catalog atime fix installed — 2026-12-06T09:47:57.087595+00:00

Reviewed code commit65b21f8 (exact tree501e425) is installed on Pi as catalogSHA256 `6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24`.27selected local tests passed; fixed reviewer accepted with no blockers, independently mocked core behavior (5tests passed/22temp-environment errors in readonlysandbox). Original code backed up; syntax/hash and owner/mode verified. Zero service actions, module import or real backup/restoration; original/deployed inventory remains dated history. Access-time changes no longer falsely reject unchanged archives; real identity/content-metadata checks retained. Continue next recorded diagnostics mount-gate issue using synthetic tests.


## Catalog atime candidate — 2026-12-06T09:40:04.179183Z

Catalog atime defect reproduced deterministically (original focused suite: 3 passed, 1 failed) and fixed locally. Four focused tests pass, including atime-only verification, nine metadata mutations, wrong checksum and guards; baseline8/provenance1/backup8/restore6 also pass (27 total). Installer integrity verification passes. Candidate only, separate independent review/publication pending; no Pi access, real backup, restore or hardware tests. Website download deployment and its receipt remain unchanged; recovery HTTP remains candidate-only. Last verified local SHA64279e8; current candidate has no independent approval. Attempt1/2, prior budgets unchanged.

Next: coordinator obtains fixed independent review, then handles scoped publication; no merge or live catalog operation in this task.


## Download fix applied to running website — 2026-12-06T09:37:04.750818+00:00

Applied independently reviewed083be6d individual-download block to Pi. Installed file SHA256 `a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da`; private settings/all other bytes preserved, original code backup protected on device. Website service alone restarted: active/running and expected unauthenticated loopback HEAD401 verified, no rollback. No real USB file download, image/network/auth/Guardian/recovery change or hardware qualification. Download response-corruption issue closed live; concurrent FAT consistency remains. Owner requests continued confirmed software fixes.


## Directory blocker fixed directly — 2026-12-06T09:29:39.393878+00:00

Owner-authorized check-and-fix identified website directory mode0775 and server mode0664. Removed only group-write bits and verified0755/0644 in the same trusted SSH command; owners retained. Pi modified only for these two permission bits. No source changes, service restart, deployment, USB/network/auth change or custom-helper work. Direct task completed; no application tests needed for a permission-only change. Earlier no-Pi-change entries are historical. Application fixes remain undeployed; baseline provisional.


## Fresh preflight: authenticated, directory refusal — 2026-12-06T09:22:49.575117+00:00

The approved read-only check reached its effective-root parent-directory stage, confirming authentication succeeded. It stopped with `remote-error:parents:unsafe-parent:unknown`; exact ancestor/condition is not exported. No successful metadata result or deployment readiness. One invocation consumed; no retry/reset. No file replacement, permission change or service restart. Next is a separately bounded read-only ancestor metadata assessment, not password re-entry or automatic permission repair.


## Result-format repair accepted — 2026-12-06T04:18:24.369505+00:00

Format R2 helper passed24 offline tests and final fixed review:22independent passes/2read-only temporary-fixture errors. Digest `e9d76df9649c13931df09d6f74b7db86934ba7fa23cfec8e04b05fcfa092707d`. No scoped blockers to ONE fresh read-only preflight after exact owner approval. Success uses stdout only after snapshot; malformed reserved controls reject and safe fixed error stages replace masking. No new Pi connection, deployment or restart. Previous receipts/counters remain; format implementation/review2/2 complete. Task task_93f9ee99c54f is gated by gate_f5f30c1706bc; proposed limit600seconds/16KiB,zero retries.


## Corrected replacement preflight failed — 2026-12-06T04:01:29.834156+00:00

The approved one-shot read-only replacement displayed its fixed password marker, then returned `malformed-result:preflight` and no metadata result. The terminal returned to the shell. This does not establish an incorrect password or authentication rejection. Underlying cause is unknown. No file replacement, service restart or deployment occurred. Preserve both consumed invocation receipts; no retry or automatic further repair within exhausted preparation/review budgets. Next: separately bounded reassessment of result/error framing before another proposed invocation.


## Corrected password handoff accepted — 2026-12-06T03:58:13.282474+00:00

The separate owner-approved handoff repair completed within implementation2/2 and review2/2.15 offline fake tests passed. Final fixed reviewer accepted corrected R2 for ONE replacement read-only check; its run had13passes/2read-only-temp fixture errors, with both bodies inspected. Digest: `8c8d58a24fc597f4fb9df435371ea94b2627164ecfac42d7f75e89f0cd6a5091`. Remote program, delta and trusted transport are byte-identical to handoff R1; only local prompt timing changed in the correction. Exact successor approval is pending; prior conditional R1 approval was for rejected pins and no invocation occurred. No replacement Pi access, file changes or restart. No deployment/hardware acceptance.


## Read-only deployment preflight failed — 2026-12-06T03:41:12.679149+00:00

The owner-approved R2 invocation returned a generic failure and no allowlisted metadata result. The exact cause is unknown because detailed output was suppressed. The one-shot authorization is consumed; no retry or counter reset. Reopening the existing terminal did not rerun it. No website file replacement or service restart occurred; neither fix is deployed. Next: bounded reassessment of authentication/prompt handoff and failure reporting before any proposed successor. Preparation/review budgets remain2/2.


## Website deployment preparation — 2026-12-06T03:16:26.887079+00:00

Website-only R2 package passed14 offline fake tests. Final fixed read-only reviewer accepted its exact pinned transport for ONE READ-ONLY PREFLIGHT, independently reran3 correction tests, and found no blockers to requesting that approval. Package digest: `05363e1cd5eafdde9aab425491293eda733bdc462bfcb23cecd3201f89d4ab7d`. No Pi access, file replacement or service restart occurred. Live prerequisites remain unknown. Recovery-related deployment is excluded. Exact preflight approval is pending; this is not deployment readiness. Preparation/review2/2; no prior budget reset.


## 2026-12-06T02:49:43Z — Recovery HTTP review accepted; candidate only

The fixed independent reviewer accepted commit 47dc20f3ef147dfdf3e3ce7a1227a03f5ba2c690 (tree 6d367b471db8d293d375354f65c20116947f15f0) with no scoped blockers. Exact protected401/local200 behavior, closed error responses, redirect rejection, unchanged recovery guards and transitive hashes were verified. Selected local tests:27passes;no live recovery/hardware claim. Earlier download fix retained. Final coordinator receipt is factual reporting after the reviewed code tree; no extra review cycle. Candidate NOT deployed. Current bounded task ends at draftPR publication/owner review; earlier pending-review notes below are historical.

## 2026-12-06T02:41:41Z — Bounded legacy recovery HTTP candidate

Local Stage09 requires exactly 8091/401 and 8092/200, closes HTTPError responses and refuses redirects. Focused 4 tests (21 endpoint/transport subcases plus journal-failure test), baseline 8, provenance 1, backup 8, restore 6: 27 passed; installer verify PASS. Original focused run: 18 failures/1 error across 4 methods, valid401 rejected and error responses unclosed; missing-handler assertion caused the error. Initial pin refresh used wrong file_backup variant; verifier caught it, corrected to release-local mapping and dependent checks rerun. No live/privileged tests. Original export/deployed hashes and website fix unchanged. Attempt 1/2; independent review/publication pending with coordinator. Candidate NOT deployed; no hardware acceptance. Next: coordinator obtains fixed read-only review, then publishes only after acceptance.

## 2026-12-06T02:25:35Z — Bounded download fix: local candidate only

Post-header individual-download error corruption is addressed locally under the owner-approved bounded task, attempt 1/2; independent review accepted exact fix commit 083be6d with no blocking findings. Pre-header source preparation can return 503; once headers may start, failure closes the connection without appending an error response. Concurrent writable-FAT/snapshot and all unrelated inherited findings remain unresolved. Historical review findings below describe the recovered baseline, not acceptance of this candidate.

Updated: **2026-12-06T01:54:58Z (UTC)**. Milestone0; source access blocker closed, overall baseline provisional.
All49 inventoried original source hashes are confirmed across two dated collections;
new6alsoequalpubliccandidate. See [source evidence](DEPLOYED-BASELINE.md),
[current status](PROJECT-STATUS.md) and [next owner decision](NEXT-STEPS.md).
No new source fixes, hardware acceptance or merge is implied. Private read exception
was consumed once; no further protected access is authorized.

1. **Integrity:** host-writable FAT + Pi read-only view has no snapshot guarantee.
   Pi locks cannot serialize host writes. Safe Eject/exclusive acquisition remains
   necessary; uninterrupted acquisition is not qualified.
2. **Provenance access gap CLOSED:**49 inventoried selected-original hashes now
   confirmed across two dated collections;five rollback references retained.
   No whole-host/atomic snapshot or installed-release guarantee. Historical/helper
   gaps remain below; raw variants remain private.
3. **Hardware:** fresh install, physical 16 GiB backup/restoration, interrupted live
   activation, full desktop transition and captive portal recovery remain pending.
4. **Resources:** single-threaded HTTP, PBKDF2, ZIP staging and diagnostics contend
   on a 512 MiB class device. Historical memory/disk figures are not current budgets.
5. **Coverage:** root-only installer fixture skipped; maintenance socket/polkit,
   authenticated file downloads and complete probe freshness rendering unqualified.
   Bounded safe-page observation and one operational17/17 suite are separately dated,
   not full file/accessibility/performance/hardware qualification.
6. **Inventory:** implemented backup catalog is not actual production backup or
   independent verification. A dated browser observation displayed zero published inventory records;
   no independent integrity scan or successful current production backup was verified.
7. **Retry:** GET waits at most two seconds for mount visibility; bulk historically
   has no retry. This behavior is preserved, not represented as a universal fix.
8. **Source completeness:** original handoff/start/import script absent; nested
   historical development archive retained privately and not recursively imported.
   Third-party versions are not locked by first-party checksum manifests.

No automatic fixes of these broader issues are authorized by baseline recovery.

## Confirmed inherited deployment blockers

Paths below are relative to `installer/payload/`. These behaviors are retained;
attempt 2 changes documentation and provenance, not the legacy execution paths.

| Severity | Source evidence | Effect and future disposition |
|---|---|---|
| High: integrity | `usr/local/sbin/cloudstick-direct-refresh:20` mounts the host-writable image; `home/pi/cloudstick-direct-v2/server.py:814` streams a single download without the bulk path's size/change checks | Stale/incomplete data may appear successfully downloaded; neither bulk checks nor Pi locks create a consistent FAT snapshot. Retain Safe Eject/exclusive acquisition and deployment prohibition; future integrity design needs separate scope. |
| Medium: legacy recovery | `opt/cloudstick-storage/CloudStick_Storage_Stage09.py:76` opens both listeners and requires 200 | Protected 8091 correctly returns unauthenticated 401, causing completion verification to fail after restoration; newer `coordinator.py` handles 401. Reviewed HTTP source fix47dc20f now installed in Stage09=268c7d77 with coherent hashes; no restoration activation or physical qualification. |
| Medium: catalog verification | `opt/cloudstick-storage/backup_catalog.py:104` compares entire before/after `os.stat_result` values | Reproduced with deterministic synthetic fstat; local fix excludes atime and checks identity, mode, links, ownership, size and nanosecond mtime/ctime. Fixed, independently accepted and installed as65b21f8/6ad95d95; no real backup qualification. |
| Medium: availability | `home/pi/cloudstick-direct-v2/server.py:24` uses a socket timeout; `server.py:1043` constructs a single-threaded public HTTPServer | No absolute request deadline: slow clients, ZIP work and diagnostics can monopolize service. Record resource limits and qualify separately; no redesign in consolidation. |

Known capability gaps: `opt/cloudstick/desktop_mode.py:146` imports uncaptured
legacy installer helpers, although the startup guard is independent. Browser
repair authorization is deliberately unprovisioned. Default commissioning leaves
Guardian/clock timers off while backup readiness requires them and Tailscale;
`opt/cloudstick-storage/storage_core.py:298` requires rsync. See
[precise prerequisite warnings](INSTALLATION.md) and [review disposition](REVIEW.md).
These are installer/default-source caveats: deployed Guardian/clock timers are
enabled, and deployed maintenance authorization has not been inspected. Package
metadata found no installed `mtools` package; optional command availability and
fresh-device dependency qualification remain separate from source presence.

## Subsequent external review

CodeRabbit and Pullfrog both completed reviews of baseline commit `a4ff665`.
CodeRabbit reported eight Major, 21 Minor and one nitpick; Pullfrog confirmed
many overlaps and reported reproducing 35 passes/one skip. Its run succeeded,
but its separate approval check failed for outstanding feedback. Do not interpret
run success as code approval. Findings include backup transaction ownership and
locking, recovery durability, Guardian rollback budgets, maintenance queue/session
handling, and post-header download errors. They remain unmodified and need a new
bounded fix package with focused regressions. Severity depends on consequences and
reachability; opt-in or rare paths are not automatically low impact. See [reviews](REVIEW.md).

## Website presentation proposals retained

W1–W7 in the [external observation report](EXTERNAL-WEBSITE-REVIEW.md) concern
remote action restrictions, freshness/not-loaded states, browser-only read access,
full diagnostic-suite cost, UI/component version labels and local-context help.
No implementation is authorized by the report. Prior ChatGPT/Pullfrog advice remains
bound to its evidence; mobile storage/menu observation is limited to the tested viewport.

## Wi-Fi ambiguous profile eligibility (local candidate)

Selector membership previously ranked ambiguous stronger SSIDs ahead of valid weaker ones despite controller refusal. Local candidate requires exactly one enabled Wi-Fi profile; focused synthetic tests reproduce two original failures and pass four cases after correction. Independent review/deployment pending; this remains one of ten open items with six installed fixes. No live network or switching qualification.


## Legacy shared-operation guard candidate — 2026-12-06T12:28:37.174503Z

Legacy shared-operation guard candidate (attempt 1/2): Stage09 prepare/recover now reuse protected coordinator operation_lock and require_idle, reject foreign unfinished/unknown journals and private backup mounts, and hold shared lock through internal restoration/final verification. Six focused synthetic tests pass, plus HTTP4/backup8/restore6/baseline8/provenance1/installer7; 40 passed, one root-only installer skip. Payload verifier passes. Candidate only; separate independent review pending. No Pi access/change, activation, hardware acceptance, commit or push. Main16 remains11 installed source fixes +1 local installer fix +4 open pending acceptance.

Next: coordinator obtains separate fixed independent review of the staged tree; publication/live changes remain outside this worker task.


## HTTP deadline safety assessment — 2026-12-06T13:14:17.620083+00:00

Attempt1/2 stopped without application edits. The actual public wrapper accepted a modeled320-second request with10-second progress gaps; this is synthetic control flow, not a real socket timing result. Injecting a BaseException at the existing root ownership handoff registers the same FD for two closes. Other acquisition/cleanup windows need cancellation-safe design before an asynchronous alarm is suitable. No candidate, deployment, new bot review or hardware acceptance. Main16 remains13 installed source fixes +1 local installer +2 open. Baseline8/diagnostics3/provenance1 pass; payload verifier/status/diff pass. Verified base4f58209757d501304927409f6dc2350224dc8820, existing PR2 branch; no remote recheck. No Pi access/change in this task.

Next: coordinator reassesses the smallest cancellation-safe ownership change before attempt2/2; no naive alarm wrapper publication.

</details>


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

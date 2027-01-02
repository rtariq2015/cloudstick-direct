# Project changelog

## CloudStick dev24 and Link dev20.17 offline kit · 2027-01-02T12:28:06Z

A fresh dev24 installation reached Accounts and restarted successfully. The virtual Pi recovered dev23 after an interrupted update, then installed dev24 and retained it after a restart. Link installed, upgraded and restored its earlier files in temporary laptop folders. All 720 automated test executions passed in the final runs. Disposable ARM64 guests and an isolated laptop package database only. USB, provider access and release delivery were simulated. The working Pi, its card, the installed Link application and the public releases were unchanged. See [the kit checks](SERVICE-RECOVERY.md).

## Shared Guardian reporting and consolidation review · 2027-01-02T11:40:47Z

The local candidate distinguishes a completed check from a healthy result. Website diagnostics keep 17 useful rows and make eight commands per request, down from 16 in the fixture. All 542 automated tests passed. Only local templates, a sandboxed Link dev20.17 package and disposable ARM guests were tested. No live Pi login, change to the installed laptop app, physical media operation or publication. See [tests and measurements](SERVICE-RECOVERY.md).

## Guardian reporting and service recovery review · 2027-01-02T05:13:34Z

Guardian reporting was restored and Link showed Passed after four scheduled readings. The follow-up review found 17 website checks, including two queries for the same service. An offline prototype preserved all 17 results using fewer commands. The prototype is separate from the installed software. The approved repair changed only the reporting timer. The later assessment used local source, saved package templates and synthetic inputs. No further login or change to the Pi. The [service review](SERVICE-RECOVERY.md) records 176 passing offline tests and 256 matching simulated comparisons.

## Guardian reporting restored · 2027-01-02T05:04:12Z

The Pi was running Guardian, but its reporting timer was off. The supervised repair enabled the timer at startup and started it. The Pi recorded four scheduled readings. Guardian completed another run successfully and Link reported Passed. Only the existing reporting timer changed. The Pi stayed on. No USB settings, backup settings or automatic update settings changed.

## Guardian verification · 2027-01-02T02:18:49Z

The replacement was approved and the supervised terminal opened. The existing Link pairing was checked before sign-in.

## Guardian status reporting · 2027-01-02T00:21:39Z

Fresh setup now schedules the existing local status collector after installation. The automatic update timer stays off. Repeating completed setup preserves later choices. Guardian passed on the Pi. The separate reporting timer was disabled and inactive. The first check restored its previous setting when Link sampled a run in progress. See [fresh-card checks](../device/cloudstick-os/image/virtual-pi/README.md#guardian-reporting-on-new-cards).

## CloudStick Link dev20.16 · laptop and Check Pi · 2027-01-01T23:49:58Z

Installed Link dev20.16 and verified all 65 package files, the menu launcher and saved pairing. All 192 isolated tests passed with the installed app. The standard Link sign-in completed on the paired Pi. Check Pi reported dev23 for the desktop and setup software. No compatible GitHub update was offered. See [sign-in details](../release/link-updates/README.md#signing-in).

## Link dev20.16 · manual sign-in · 2027-01-01T23:15:52Z

Reproduced an early terminal close on an isolated ARM virtual Pi. With six unrelated keys, the older Link reached the server limit before showing a password prompt. The updated Link prompted once on the same setup and also passed a key-only check. The Updates window explains sign-in failures, missing card identity and absent offers separately. See [sign-in and test details](../release/link-updates/README.md#signing-in).

## Link Updates · verified version check · 2027-01-01T23:03:18Z

CloudStick Link dev20.15 recognized a fresh card after adding its independently verified SSH identity alongside the previous entry. The first terminal ended before Check Pi could run. A separate supervised check using direct password entry reported dev23 for both the Pi desktop and setup packages. GitHub release r10 covers dev18 to dev19 only, so the updater correctly offered no installation. See [release r10](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10).

## Link Updates · fresh card identity · 2027-01-01T22:55:31Z

A fresh pairing can show Connected while Check Pi stops before sign-in. Link needs a separate verified SSH identity for each pairing. The stored entry covered a previous pairing. The installed Link dev20.15 files matched the tested package (65 of 65). The public identity matched the on-device display.

## Dev23 with Link Updates · verified spare and laptop · 2027-01-01T22:04:52Z

A fresh dev23 installation with Pi updater dev20.8 passed setup and restart on an offline ARM virtual Pi. The new updater read the dev23 desktop and setup versions. Both automatic recovery timers worked and scheduled software installs remained off. Installed Link dev20.15 and verified all 65 files, its launcher, saved profile metadata and 186 offline checks. The 64 GB spare passed full direct readback of the new image. The installed Link checker verified the older public dev20.11 offer and did not downgrade. See the [Updates instructions](../release/link-updates/README.md).

## CloudStick Link Updates · phases 1 and 2 · 2027-01-01T20:48:54Z

Link dev20.15 shows the paired Pi and laptop versions separately. With updater dev20.8 the Pi can fetch a confirmed CloudStick release from GitHub itself. The offline ARM upgrade, interrupted trial, rollback and reboot passed. The laptop package passed upgrade and restore in isolation. The individual checks totaled 655 passes including the separately run optional native control. Independent read-only review of the updater and client found no material issue. A separate UI review found stale dashboard controls after a short update. The correction clears the readings and refreshes services after confirmation. Success and lost-reply tests passed. These were working-tree reviews over the recorded base, before the final correction. No PR, GitHub Actions, CodeRabbit or Pullfrog run for these changes. See the [Updates guide and test record](../release/link-updates/README.md).

## Link dev20.14 installed and verified · 2027-01-01T19:24:57Z

The laptop now runs Link dev20.14. All 62 files matched and all 171 offline checks passed again on the installed files. The menu launcher passed and saved pairing metadata was unchanged. See the [package test record](../release/dev23/README.md).

## Dev23 spare card verified · 2027-01-01T19:04:22Z

The owner approved replacing the installation on the 64 GB spare with dev23. The compressed and expanded image checksums matched the tested package. The partition sizes fit and both old filesystems were safely unmounted. The first disk permission prompt timed out before writing. After local authentication, the laptop wrote the image once and flushed the card. A direct read of all 5,821,693,952 bytes matched the tested image’s SHA-256 checksum. The writer closed and the card was unmounted and idle. See [the dev23 package tests](../release/dev23/README.md).

## Dev23 fresh installation preparation · 2027-01-01T18:24:18Z

Rechecked the full compressed and decompressed dev23 image against the offline build. Prepared manual use in Imager and added a first-boot checklist to the local download.

[Dev23 image and test results](../release/dev23/README.md)

## CloudStick OS dev23 and Link dev20.14 package tests · 2027-01-01T17:51:30Z

Built the dev23 Pi desktop and helper with Link dev20.14. Added an update recovery check before website renaming. Tested fresh installation, automatic trial recovery and the subsequent upgrade in offline ARM guests. Verified the laptop upgrade and explicit rollback in a temporary installation.

[Build and test results](../release/dev23/README.md)

## Website name and shared address preview · 2027-01-01T15:39:27Z

Implemented a website name preview and explicit confirmation. Home and paired Link share the verified public address. Rollback checks file contents after ambiguous write failures. The offline virtual Pi passed 42 cases. Both previous six-package builds still match their recorded digests.

[Website name guide](WEBSITE-NAME.md)

## CloudStick OS dev22.1 fresh installer · 2027-01-01T14:38:58Z

Built the dev22.1 image with the new progress screen and the five unchanged companion packages. All three setup steps reached Accounts on an offline virtual Pi. Restarting skipped repeat installation. Two builds matched and full image readback passed. All 266 automated checks and 10 compact-screen repeats passed after correcting a test import.

[dev22.1 test report](../release/dev22.1/README.md)

## CloudStick installation progress after restart · 2027-01-01T13:54:12Z

The installer keeps the bar and elapsed time visible while it waits for another reading. The timer updates every second without extra service checks. A real error replaces the bar immediately. The same simulated sequence dropped from four resets to zero. All 202 distinct automated tests passed along with ten small-screen repeats. The virtual Pi showed all three steps and opened Accounts, then booted again without repeating setup. The original dev22 files are unchanged.

[Progress tests](../device/cloudstick-os/image/card/test_setup_gtk.py) · [Test record](PROJECT-STATUS.json)

## Spare card verified for dev22 · 2027-01-01T13:11:55Z

The owner approved erasing the identified 64 GB spare. The writer verified the source and partition sizes, safely unmounted both volumes, wrote the image once and flushed the card. A direct read of all 5,821,693,952 image bytes matched the tested SHA-256. The writer closed with no partitions mounted or pending I/O. See [the tested package set](../release/dev22/README.md).

## CloudStick dev22 and Link dev20.13 combined virtual Pi test · 2027-01-01T13:01:49Z

Fresh setup, interrupted upgrade recovery and a dev21 AutoTimers to dev22 upgrade passed on isolated virtual Pis. The candidate remains private. Rebuilt six packages twice, compared their contents and checked the compressed image by reading it back. A same-version updater reinstall passed after a packaging fix. 814 automated checks passed. Both clock and Wi-Fi checks ran after setup. A failed upgrade restored dev21 and the next offer reached dev22. Both queued test files were intact after another boot. The laptop app and the working card were left unchanged.

[Combined virtual Pi report](../release/dev22/README.md).

## CloudStick To Go and Link reliability and speed review · 2027-01-01T12:18:27Z

Local checks passed for the publishing timer, Home, Link, setup, backup status and website file list. The timer stops when the protected page responds. Sharing still waits for final verification. See the [refinement report](SYSTEM-REFINEMENT.md) for test counts, measurements and limitations.

## Automatic Wi-Fi recovery and clock checks after setup · 2027-01-01T11:48:28Z

The local dev21 AutoTimers image enabled both timers on the virtual Pi without a manual start. Both produced fresh readings. Scheduled software installation stayed off. The installer waited for the next normal startup to verify the services. Both timers stayed off until that check passed. The first backup listing, storage identity, setup records, SSH continuity and the local website challenge passed. Turning off both timers in the guest and replaying the completed step kept them off. See the [virtual checks](../device/cloudstick-os/image/virtual-pi/README.md) and [image and test evidence](PROJECT-STATUS.json).

## Wi-Fi restart readiness and clock diagnostics · 2027-01-01T11:23:58Z

The installed Wi-Fi monitor reached its ready state. Startup registration and a fresh synchronized clock report passed. A second diagnostic export confirmed both warnings cleared. The installation was preserved. No physical outage was induced.

## CloudStick Link dev20.12 laptop verification · 2027-01-01T11:11:13Z

Link dev20.12 installed on the laptop. All 62 files matched, the menu launcher passed validation and all 168 offline checks passed on the installed app. Verified the menu entry, unchanged pairing metadata and separate USB permission package. Tested Recovery history and Restart Pi confirmation with simulated responses. See [package evidence](PROJECT-STATUS.json) for the checked build and test suites.

## Automatic Wi-Fi recovery after setup · 2027-01-01T10:54:23Z

The revised dev21 WiFiAuto test image enabled recovery on its own on the virtual Pi. The previously written spare still has recovery off by default. Recovery stayed off during preparation and while verification was pending. On the next normal boot the installer verified the card, started the Wi-Fi timer and recorded a fresh check. It left scheduled software installs off. The drive, installed packages, setup receipt and website check passed. The installer applies the default once so an owner can turn recovery off later.

## Spare card verified · 2027-01-01T10:22:40Z

The compressed image and the full expanded image match the tested build. The partition layout fits the identified spare card. The complete image was written once, flushed and verified by direct readback. The card was left unmounted.

## Spare-card image verification · 2027-01-01T10:04:03Z

Prepared the dev21 test image with its matching setup files, dev20.6 updater and optional Wi-Fi recovery. Fixed the dev19 version check. Verified Link dev20.12 separately. The 7 installer checks, 34 shell tests, 18 isolated shell cases and all three virtual boots passed. [Build details and checksums](PROJECT-STATUS.json) are under wifi_recovery_image.

## Wi-Fi recovery and Link corrections · 2027-01-01T01:44:11Z

Addressed the [three review findings](WIFI-RECOVERY-RECHECK.md). The queue can finish slow checks across retries and rescans. Recovery clears requests known to have failed before launch. Link warns when history cannot be read. Added a first-boot default that keeps the optional timer off. All 400 focused tests, 288 decision cases and three virtual boots passed. See the [restart and backup guidance](../device/cloudstick-os/recovery/README.md#wi-fi-disconnects-and-restart-pi-in-link).

## Corrected Wi-Fi recovery and Link review · 2026-12-31T23:59:35Z

Two independent reviewers examined the corrected candidate. All 34 focused regression tests and 288 decision cases passed. Separate tests reproduced two recovery failures and an incorrect history message. The simulated backup was recovered intact. See the [corrected package review](WIFI-RECOVERY-RECHECK.md). No application, device or release changes.

## Wi-Fi recovery and Link fixes · 2026-12-31T23:49:23Z

Fixed the [original five findings](WIFI-RECOVERY-REVIEW.md). The Pi requires a confirmed USB eject, distinguishes failed launch from an uncertain restart, and resumes long file checks safely. Link checks restart support separately from history and expires old results. All 395 targeted tests passed. Two guest restarts and a matching offline backup were verified. No physical device or release changed.

## Wi-Fi recovery and Link review · 2026-12-31T23:30:11Z

Two independent read-only reviews and local checks reproduced five findings. All 22 selected packaged files matched the source with the expected ownership and write permissions. Installation remains on hold. No software or deployed devices changed. See the [Independent Wi-Fi recovery review](WIFI-RECOVERY-REVIEW.md).

## Wi-Fi recovery and Restart Pi · 2026-12-31T23:24:16Z

Added the local recovery timer, durable restart limit, backup checkpoint and recovery history for Link. A confirmed Restart Pi action uses the same safety checks. All 382 targeted tests passed. The isolated ARM guest completed two restart paths across three boots and verified a synthetic queued file. No installed devices or published downloads changed.

## Wi-Fi recovery and event history review · 2026-12-31T22:49:47Z

Reviewed Guardian, Wi-Fi recovery and bounded diagnostics on main at `0e3c8c75f2155a0dfd2b378922542d499df7e12e`. All 14 event history and 36 recovery tests passed offline. In a separate synthetic 20-minute outage the controller requested two scans. The paired history showed disconnection and a simulated backup retry without individual scan reports.

## Setup draft installer · 2026-12-31T22:05:02Z

Replaced Link dev20.10 in the unpublished setup draft with the exact dev20.11 installer. Updated the installer instructions and checksum and verified the draft download. The OS image is unchanged.

## Release draft cleanup · 2026-12-31T21:58:29Z

Removed 12 superseded release drafts after preserving the files and release records. Verified both public downloads and their associated assets remain unchanged.

## Download guide published · 2026-12-31T21:50:00Z

Merged PR #19 at 0e3c8c75f2155a0dfd2b378922542d499df7e12e. Verified the public page, three links into the Imager guide and the Linux installer. The OS image remains in draft.

## Download guide and Raspberry Pi Imager · 2026-12-31T21:43:50Z

Separated [CloudStick OS and CloudStick Link](../README.md#downloads) and explained the files listed in Releases. The [Imager instructions](START-HERE.md#write-the-card-with-raspberry-pi-imager) cover the spare card, custom image, verification and first startup. Checked 138 links and four local page layouts. The Linux installer matched its public release. No software or release assets changed.

## Link dev20.11 main page verified · 2026-12-31T20:23:48Z

Merged [PR #18](https://github.com/rtariq2015/cloudstick-direct/pull/18) into main at f24313e485d57ee36c55afc55fc3d1d8b45b01fe. The Linux download on the public page matched the tested installer byte for byte. GitHub still serves revision 10 to the Pi updater. The SD card image remains in draft.

## Link dev20.11 published · 2026-12-31T20:13:28Z

Published [CloudStick Link dev20.11 for Linux](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-link-20.11) from commit 708f0d0323e0e0f69c56fdc10b726b5563c9f491. The rebuilt package, draft read-back, public download and installed file checks all matched the [pinned package](../release/SHA256SUMS). GitHub's release verifier and Link both accepted the release proof.

The installed **Update Link** screen reported **No update needed**. A second test used the real public release with the local version simulated as older. It offered **Install update**. No second installation ran. The Pi's public plan stayed on revision 10 and the existing reader verified all four referenced downloads. The setup draft and the previous releases were unchanged.

## Link dev20.11 installation · 2026-12-31T20:02:02Z

Installed the reviewed dev20.11 Linux package over dev20.10 once with administrator approval. Retained the previous installer. All 60 files matched, the package audit was clean, the separate USB permission package stayed at 1.1 and the saved pairing was unchanged.

All 162 tests passed against the installed copy under Xvfb with isolated test inputs. The installed window worked before and after pairing and verified GitHub’s older dev20.2 release without offering a downgrade. An initial menu launch used an expired desktop registration. Launching with the current session registration opened a visible Link window. No persistent display settings, Pi software or release assets changed.

## Link dev20.11 · 2026-12-31T19:53:56Z

Added [Update Link](UPDATING.md#update-link) to the pairing and dashboard screens. A user can check GitHub, see the current and public versions, and choose whether to install a verified newer version. The Pi can be offline.

At local application commit `12c527c327d5d31f35ef4912ecf1ea385278159e`, 162 packaged tests passed under Xvfb. The five groups were test_link_upgrade, test_link_app, test_usb_reconnect, test_usb_eject and test_pi_login. The packaged window verified the public dev20.2 installer and declined a downgrade. A changed proof stopped before download. APT planned one upgrade and no additional packages or removals. The dpkg no-action run and separate package-state check passed. A simulated activation checked 60 files, preserved a sample pairing and detected a changed installed file. No administrator installation ran.

The first test fixture lacked a folder. An early build changed a shared theme. The corrected build confines the layout change to the laptop. All five package hashes matched with only the Link pin updated. The four Pi packages and first-boot tree were unchanged. The independent follow-up found the package policy, pre-install status check, recovery guidance and availability without a Pi login addressed. Ruff passed. Bandit reported 15 low-level subprocess notices, reviewed for fixed commands and bounded inputs. The property suite had 15 passes and one skip. Both offline browser sizes passed.

## Spare-card and Link checks · 2026-12-31T18:10:38Z

Verified the draft image after decompression and checked the boot and Linux partitions. Link dev20.10 matched all 54 installed files. Its desktop launcher opened. Isolated checks passed for setup, fingerprint comparison, cancellation, a saved pairing from the previous public app, simulated service reports and connection loss.

## Setup guide published · 2026-12-31T17:53:02Z

[PR #17](https://github.com/rtariq2015/cloudstick-direct/pull/17) merged into main at `1865d6be73f5088424e49641af5a1b015c175661`. Verified the rendered home page and six public files. All 129 local links checked. Existing release assets stayed unchanged. No new release or device changes.

## CloudStick 42.16 · Two setup downloads · 2026-12-31T17:21:22Z

Prepared a Pi Zero 2 W image with dev19 apps and updater dev20.6, plus Link dev20.10 for Debian-based Linux. The dev19 desktop builder now verifies and applies the exact packaging difference for the original Pi version so the laptop protections can ship separately. Updated the illustrated guide. Archived ten old previews after verifying 51 assets. Simplified the current release description and confirmed all eight files are unchanged. Both new draft downloads matched the staged SHA-256 values.

Rebuilt five packages using `python3 -IB tools/build_candidate.py` from a clean export of `c1371546`. Checked the fresh overlay and decompressed image. An offline ARM64 guest with a virtual 64 GiB card passed first start, setup and normal restart. Setup did not repeat. Checked the local website, inventory, service failures and installed files. No live devices, personal files or cloud services were used.

Offline component tests passed 511 with one skip. The original Link harness omitted isolated mode. Running the packaged tests with `python3 -IB` passed all 138. Other checks included 15 property tests with one skip, 34 Bats tests, targeted ShellCheck, two browser sizes, local documentation links and all 14 PDF pages. Static checks are separate. Ruff reported 29 findings and Bandit reported 58 low and one medium. The medium item is an invalid test path in a synthetic fixture. CodeRabbit skipped the draft and Pullfrog was not requested. The independent review covered source and draft readiness. Physical distribution needs separate verification.

## CloudStick Link dev20.10 · Automatic USB mounting · 2026-12-31T16:55:49Z

Reconnect USB now checks the returning volume, requests a single mount if needed and verifies the account can use it. Check drive remains read-only. The existing password manager and backup safeguards are unchanged. The same drive returned mounted and writable on the laptop after one Reconnect USB action. The saved Pi login worked. Both cables stayed connected. 138 tests passed. Tests cover delayed mount reports, wrong identity, a replaced disk, a failed guard, a read-only mount and the desktop mounting first. The first independent pass identified a drive replacement race. The second cleared the change after a read-only helper was added to hold the verified device open through the mount request. This assumes the supported Linux SCSI disk lifetime. No new GitHub, CodeRabbit or Pullfrog review.

## CloudStick Link dev20.9 · Saved Pi login verified for USB · 2026-12-31T16:35:24Z

One optional Pi login covers reconnect, transfer, installation and result checks. The password stays in the laptop password manager. Users can update or forget it, and the app still asks before installing an update. Link dev20.9 was installed and the optional login was saved. The mounted drive ejected safely. The first login worked but the Pi withheld the drive because backup readiness was unconfirmed. After waiting, the second saved login reconnected it without a password prompt or Pi reboot. 123 tests passed under Xvfb. A temporary password manager and three isolated OpenSSH cases passed. The builds matched and all five kit files verified. No live credentials or device interaction in these tests. The original Forget button now blocks removal until the stored login is cleared. Recheck confirmed deletion. A concern about SSH prompts was checked with the local SSH client, which used the verified alias. The final build also accepts the exact validated address. No later independent review or new CodeRabbit or Pullfrog result.

## CloudStick Link dev20.8 · USB reconnect verified · 2026-12-31T16:02:57Z

The installed Reconnect USB button brought the same ejected drive back without rebooting the Pi. Both cables stayed connected. Verified the laptop install against all 53 files. The operator clicked Reconnect USB after a separately approved replacement sign-in was offered. The same enrolled drive returned, visible and unmounted, with no cable change or Pi reboot.

## Mounted USB eject verified · 2026-12-31T15:28:32Z

One press of Safely eject in the installed app unmounted the idle drive and released it without a password. The laptop verified both steps with the USB cable still attached. The enrolled drive was mounted read/write with no open files detected. Link reported Ejected. Filen, USB monitoring, the local website and Tailscale were running. Guardian passed.

## Link USB check completed · 2026-12-31T15:15:27Z

The Pi restarted once after its safety checks passed. Link safely ejected the returning drive without a password. The USB cable stayed connected. The laptop had detected the drive without mounting it. The installed USB drive page reported Ejected with interaction disabled. The laptop independently confirmed no media and no mounts. Filen, USB monitoring, the local website and Tailscale were running. Guardian reported Passed.

## Link USB check · 2026-12-31T14:30:01Z

The installed app correctly disabled Safely eject with no media loaded. The loaded-drive test is waiting for authorization to reconnect the drive with a supervised Pi restart.

## Link dev20.7 · 2026-12-31T14:20:32Z

Link now has a USB drive page. The laptop accepted a one-time permission for the enrolled volume and account. The installed app recognized an already ejected drive. A live eject with a loaded drive is still untested. All 95 tests passed. The package and permission were verified on the laptop. The Pi stayed unchanged.

## Five-file check complete · 2026-12-31T14:01:39Z

All five test files matched the originals in both the public website and Filen downloads. The backup queue emptied. Guardian passed and CloudStick reported no failed services at the end of the check. The five files totaled 65,755 bytes. No second batch was written.

## Post-update service checks · 2026-12-31T13:16:20Z

The Pi restarted and the same drive returned. Five samples passed local readback. Ejection was not confirmed before the test timed out, so both download comparisons remain open.

## Existing Pi updater · 2026-12-31T12:31:47Z

Updater dev20.6 was installed in place and verified the live GitHub release on the working Pi. Three local installation and recovery simulations passed. One supervised session verified USB and backup readiness, saved recovery files, upgraded the updater, reloaded service definitions and checked GitHub. The original application and data stayed in place. The updater procedure excluded formatting, rebooting, application replacement and test uploads.

## Public existing-card release · 2026-12-30T22:09:37Z

Published cloudstick-r10 from the merged PR #16 source. The guide, Linux Link installer, public plan, two app packages, two recovery packages and checksum file matched after download. GitHub CLI and the packaged dev20.6 verifier accepted the signed release. A signed-out check followed Latest to the release page and found all eight links.

On an isolated virtual Pi, the scheduled service installed dev19 over dev18. The host collected the actual GitHub responses. The guest used those responses with a shorter timer and its packaged trust settings. The second check reported current. The new apps, website login prompt, sample files, queue and recovery copies passed the restart checks. An interrupted setup was resumed from the prepared virtual card.

[CloudStick revision 10](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10) · [GitHub verification](../release/README.md#github-release-verification) · [Published checksums](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-r10/SHA256SUMS)

## GitHub release protection and revision 10 · 2026-12-30T18:11:20Z

Enabled immutable releases on GitHub and read the setting back twice. The ten earlier previews and two drafts retained their metadata and files. The three downloads from the newest draft matched local copies. The update reader found no eligible public release.

Checked the exact revision 10 plan and all four files against [dev18](https://github.com/rtariq2015/cloudstick-direct/blob/360d33228726b5813f89426b6037138e3bcc873d/release/SHA256SUMS) and [dev19](https://github.com/rtariq2015/cloudstick-direct/blob/76306fe768e8668f2152ea38b49ad3a718ea1680/release/SHA256SUMS). Four altered copies were rejected. A disposable ARM64 guest restored dev18 after an interruption, refused a replay and accepted the revision 10 package set. Dev19 survived restart. The test used a temporary lab identity and simulated release responses. No release was published and no physical Pi was changed.

[Release files](https://github.com/rtariq2015/cloudstick-direct/releases) · [How verification works](../release/README.md#github-release-verification) · [Update instructions](UPDATING.md)

## GitHub verification for public Pi updates · 2026-12-30T17:29:04Z

Pi updater dev20.6 checks GitHub’s release signature for public updates. New installations include its verification certificate. A changed file, untrusted signer or wrong repository stops the update. Private Link transfers keep their existing signature checks.

Two local builds matched. Python passed 454 tests with one privileged case skipped. All 34 shell tests passed. On an isolated ARM64 card, an interrupted trial restored dev19, the failed update was refused, and a later simulated version survived restart. A separate fresh card passed its normal startup without personal publisher keys. The virtual trial continued after the original host wrapper ended. The guest results and a separate restart were checked directly.

A real GitHub CLI release was verified and rejected for CloudStick. CloudStick delivery used test responses. No public release or live Pi change was made. Work is local over PR #16’s source tree.

[Update guide](UPDATING.md) · [Test procedure](../device/cloudstick-os/image/virtual-pi/README.md#github-verification-with-dev206) · [Release checks](../release/README.md#github-release-verification)

## Earlier checks

The previous two-key public release steps below are historical.

## Release backup identity check · 2026-12-30T16:01:19Z

The December 11 backup receipt matches the retired publisher key by fingerprint and normalized public file checksum. The current publisher key was generated on December 29. Its creation record shows no completed backup. The old receipt cannot verify the current publisher or the independent approval key. No software or release files changed. The prior virtual test results still apply to the same working copy.

[Release checklist](../release/CHECKLIST.md#physical-test-preparation) · [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680`

## Preview 42.16 release check before physical testing · 2026-12-30T15:23:50Z

All five local packages matched a clean rebuild. The three draft files matched after download. The archived base passed compressed and raw checksum checks. The four replacement and recovery packages for the unsigned dev18 to dev19 plan matched the previous trial. The local checklist separates fresh installation from an upgrade on an older spare card.

The publisher public key matched the release record and verified the signature on historical revision 8. The available secondary keys belonged to private testing or the virtual lab. Neither qualifies for public releases. No trusted production approval key, independently verified fingerprint or successful recovery check was found.

A bounded, read-only release review of the uncommitted work found no eligible second key. There was no new GitHub review, Actions run, CodeRabbit approval or Pullfrog review for the local changes.

[Release checklist](../release/CHECKLIST.md) · [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680`

## Updater dev20.5 on new and existing virtual cards · 2026-12-30T15:06:24Z

The fresh dev19 card installed the updater automatically. On the older dev18 card, installing the new updater separately retained the original publisher key and added the missing approval key. Both cards rejected an offer without the second key before downloading any packages. With both keys the same offer passed.

On each card the lab interrupted the update before confirmation. Recovery restored the old apps. A replay was refused. A higher revision succeeded and persisted after restart. The older card reached dev19. The dev19 card advanced to a simulated dev20. Checks covered the drive, local website password prompt, services, backup queue and retained settings.

The original dev18.1 tool timed out on its first automatic backup listing before the upgrade. The new timer waits two minutes from activation. The fresh listing then took 5.95 seconds. With 128 sample archives on each card, the first run after restart took 3.04 seconds on the new card and 7.68 seconds on the upgraded one. On each card a separate forced timeout kept the last list intact, a refresh succeeded and all 128 checksums matched.

Local checks passed 472 Python tests and 34 shell tests. One root-only test was skipped. Both package builds reproduced their own checksums. ShellCheck reported no issues. Ruff repeated three existing style findings. Bandit reported 19 low-severity findings and none above low. A bounded source review of the local fixes found no material issue. The changes remain uncommitted. No new GitHub Actions, Pullfrog or CodeRabbit review ran for this diff.

One concurrent setup run timed out during USB monitor registration before updater activation. One isolated retry from the saved setup point passed with unchanged packages and the original 30-second limit. The cause under load is unconfirmed.

Local changes on the tree of [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Base `76306fe768e8668f2152ea38b49ad3a718ea1680` · [Virtual test procedure](../device/cloudstick-os/image/virtual-pi/README.md#public-key-setup-and-backup-listing-with-dev205)

## Fresh setup and public update rehearsal on two virtual Pis · 2026-12-30T13:56:48Z

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) merged into main with owner approval. Fresh setup, recovery and restart checks passed offline. Public downloads stay in draft until both update verification keys can be installed and checked on supported devices.

The new card installed dev19 with updater dev20.4. On a second card the lab upgraded the older updater from dev18.1 to dev20.4 before updating the dev18 apps to dev19. The new card accepted a test-only successor. Both paths used temporary test signatures and a local copy of the update files. On each card an interruption before confirmation triggered a tested recovery. The original versions returned, the failed offer was refused and a higher revision installed. After restart neither update ran again. The partition layout, 16 GiB test drive, settings, two queued test files and queue database were intact. Both local sites requested sign-in. All 38 host checks passed. On both normal boots the first local backup listing timed out after 90 seconds. Each timer recovered automatically. The successful runs took 3.30 seconds on the new card and 5.91 seconds on the older one. The cause is unconfirmed. This measures the local listing only.

The offline ARM64 tests used simulated USB hardware, generated data, a local feed and temporary keys. The newer test version is a fixture. These runs do not verify live GitHub delivery, public signatures, physical power loss, real USB activity, Filen transfers or a clean laptop install.

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Main `76306fe768e8668f2152ea38b49ad3a718ea1680` · [Virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md)

## First release candidate and illustrated user guide · 2026-12-30T12:43:22Z

The proposed GitHub page and reviewed source are in [PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16). The guide and Linux Link package are prepared for a draft. Public downloads remain on hold. Two offline builds matched all five package hashes. Of 439 offline checks, 438 passed and one root-only test was skipped. The first Link run omitted Python isolated mode. All 81 Link checks passed with the packaged launch mode. The illustrated guide has 14 pages. All 114 internal guide references resolved. The public update plan has the tested dev18 recovery pair and dev19 replacements. The plan remains unsigned. The new card archive matched the bytes assembled from the local build when decompressed.

[PR #16](https://github.com/rtariq2015/cloudstick-direct/pull/16) · Source `7927cf60523de867d547bd8ec377336149f9fa7e` · [Build details](../release/README.md)

## Automatic backup and public website test after revision 9 · 2026-12-30T12:27:18Z

Five files in five folders totaled 65,755 bytes, including two identically named files with different contents. The laptop verified the writes and safely ejected the drive with the cable connected. Automatic verification took about 670 seconds from the source check. Both download paths matched the expected size and SHA-256 digest for every file. See the [five-file checks](KNOWN-ISSUES.md#revision-9-backup-and-website). All five automatic Filen copies and all five downloads from the signed-in public website matched the originals. The queue cleared. One paired device and one batch of synthetic files. Both source and cloud samples remain in place. No physical rollback, restart, settings change, publication, personal file download or deletion.

## Supervised in-place test of private revision 9 · 2026-12-30T11:57:43Z

Rechecked the signed private application update and four matching packages for the tools and recovery. Verified Link dev20.2 against all 48 installed files. Confirmed Pi updater dev20.4 and both dev19 applications. The service snapshot caught a running status collection. Two seconds later, the history recorded a passing Guardian result that Link displayed. See the [installation checks](KNOWN-ISSUES.md#revision-9-installation). Private revision 9 installed in place. The drive returned, the backup queue was empty and Link showed Guardian passed after the first check caught a status refresh in progress. No formatting, reboot, new signing, cloud backup test, public route change or publication. A service check cannot verify a new cloud upload or public download.

## Read-only readiness for the private revision 9 test · 2026-12-30T11:37:25Z

Checked the signed package, existing laptop installation and paired diagnostics. See the [readiness checks](KNOWN-ISSUES.md#revision-9-device-readiness). The existing dev18 installation passed the readiness check. Link dev20.2, Pi updater dev20.4 and both verification keys still need setup. No installation, formatting, restart, upload, change to trust or access to personal files. No release or hardware acceptance.

## Private in-place test preparation for Preview 42.16 dev20.4 · 2026-12-30T11:26:43Z

Checked eight packages during [private test preparation](KNOWN-ISSUES.md#dev204-private-preparation) and prepared an in-place test checklist. Both packaged readers verified the private file and rejected 12 invalid signed-file cases each. The separate inventory signature and five file hashes passed. Two temporary keys were used under a one-time single-laptop exception. This trial does not qualify production key custody. The physical Pi still needs a separate check of its identity, starting files, revision history, available space, idle drive, backups and recovery services. Neither device received new software or verification keys. No formatting or publication.

## Independent review of Preview 42.16 dev20.4 · 2026-12-30T11:07:56Z

The independent security and data integrity reviewers found no confirmed blocker in the dev20.4 updater and Link dev20.2. The [dev20.4 review](KNOWN-ISSUES.md#dev204-independent-review) confirmed R203-1 was addressed. All 394 standard and compatibility checks passed. We verified the five packages and records of nine previous virtual boots. No application, installed device or download changed.

## Preview 42.16 dev20.4 · Recovery after an interrupted installation · 2026-12-30T06:35:09Z

Fixed [R203-1](KNOWN-ISSUES.md#dev204-recovery-retries). Retrying an interrupted updater installation now preserves the original recovery file. Only the Pi updater changed in the [package inventory](../release/SHA256SUMS). Both [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#recovery-retries-with-dev204) passed, including rollback and reboot. The laptop ran 499 main checks successfully and skipped one root-only test. No publication or live installation.

## Independent review of Preview 42.16 dev20.3 · 2026-12-30T05:36:56Z

Completed separate security and data integrity reviews of the dev20.3 Pi updater and unchanged Link dev20.2. Verified the [packages](../release/SHA256SUMS) and earlier virtual results. All 380 regression and compatibility checks passed. Additional tests reproduced [R203-1](KNOWN-ISSUES.md#dev203-independent-review) after an interrupted updater replacement. No code fix, hardware change or publication was made.

## Preview 42.16 dev20.3 · Pi updater · 2026-12-30T03:17:58Z

Resolved both [dev20.2 findings](KNOWN-ISSUES.md#dev202-independent-review) in the Pi updater. Selecting a file after it rolled back can no longer create a second result while the original is retained. Interrupted cleanup now verifies the previous installation and history before clearing the saved record. The [five-package list](../release/SHA256SUMS) changes only the updater. The [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#rollback-and-cleanup-with-dev203) passed on fresh and upgraded histories. The main host tests passed 497 checks with one root-only test skipped. No deployment or publication.

## Independent review of Preview 42.16 dev20.2 · 2026-12-30T01:04:44Z

Verified the [reviewed package list](../release/SHA256SUMS), prior virtual Pi records and all three original corrections. The 305 rerun checks and 22 additional compatibility checks passed. Separate offline simulations confirmed [two review findings](KNOWN-ISSUES.md#dev202-independent-review) involving a previously rolled-back file and interrupted cleanup. No code, installed software or published downloads changed.

## Preview 42.16 dev20.2 · Link and Pi updater · 2026-12-30T00:49:10Z

Fixed all three [dev20.1 findings](KNOWN-ISSUES.md#dev201-installation-results). Link distinguishes a low-space stop from a paused update and keeps a verified step available after delayed recovery. Updated the [update guide](UPDATING.md#if-the-connection-drops-during-installation). Verified two matching package builds, 494 host checks with one deliberate skip, 33 shell tests, 16 tooling tests, eight signed scenarios and the three package reproductions. Both offline ARM cards passed rollback, upgrade and reboot checks. No installed software or public release changed.

## Independent review of Preview 42.16 dev20.1 · 2026-12-29T23:37:15Z

Reviewed the [five packages](../release/SHA256SUMS) and both virtual Pi test histories. The previous fixes held. All 296 existing checks passed on rerun. Additional simulations confirmed three [review findings](KNOWN-ISSUES.md#dev201-installation-results) involving low space and interrupted progress between steps. No application files or installed software changed.

## Updater and Link fixes · Preview 42.16 dev20.1 · 2026-12-29T23:30:23Z

Protected the updater during recovery, preserved the result when an early step rolls back and restored Link’s ability to check an older installation. The [virtual Pi checks](../device/cloudstick-os/image/virtual-pi/README.md#recovery-and-result-checks-for-dev201) passed on a fresh and an upgraded card. Both recovered from a package conflict. On the host, 542 checks passed with one intentional skip. The [three fixes and test limits](KNOWN-ISSUES.md#recovery-and-link-results) apply to the local build only.

## Independent review of the universal updater and Link · 2026-12-29T22:29:33Z

Matched five packages and rechecked the previous ARM evidence. All 247 repeated offline tests passed. Separate checks confirmed [three review findings](KNOWN-ISSUES.md#universal-updater-and-link-review) involving removal during recovery, early rollback reporting and older result readers. Review only. No program, installation or GitHub changes.

## Reusable updater · 2026-12-29T22:22:07Z

Added a shared format for independently approved update plans, exact recovery files and recent install results. Kept earlier signed-file checks. Tested two successive app updates, rollback to dev18 and dev19, recovery after a failed updater replacement and restart on both simulated cards. [ARM test procedure](../device/cloudstick-os/image/virtual-pi/README.md#reusable-tool-trials). The test successor, lab keys and virtual disks are excluded from the release.

## Reusable updater research · 2026-12-29T21:32:31Z

Documented [One updater for many releases](ARCHITECTURE.md#one-updater-for-many-releases) after reviewing Debian, The Update Framework, Mender and GitHub release guidance. Compared six package list decisions and modeled 14 route choices offline. No updater or installed application changed. These results do not qualify a release.

## dev19 independent review

2026-12-29T20:44:25Z UTC

Two independent read-only reviews of the local dev19 build found [one recovery issue](KNOWN-ISSUES.md#dev19-interrupted-updater-replacement) and no confirmed security flaw in the inspected files. All 21 existing package-hook and upgrade-history tests passed. A separate simulation reproduced the missed interruption in four states. The review matched 814 files in five packages, all 14 updater inventory entries and nine earlier virtual boot records. No app code, device, signed release or GitHub content changed.

The [structured report](PROJECT-STATUS.json) records the local inventory on the branch `rtariq2015/cloudstick-remote-update` and the merged base from PR #15. No new GitHub Actions, CodeRabbit or Pullfrog results apply. [Release qualification](../release/CHECKLIST.md) remains open.

## dev19 upgrade and rollback · 2026-12-29T20:36:08Z

The dev19 updater checks the actual setup history. A fresh dev18 card keeps its fresh14 identity. A card updated from dev16 keeps its confirmed earlier upgrade and recovery files. Each restored dev18 after a deliberately interrupted trial, rejected the failed revision, then installed a higher revision and passed the restart check on the same virtual disk. The tests used isolated signatures and synthetic data. A new preflight checks the updater, replacement and recovery packages, Link reader and test disk reader before starting the full virtual trial. The reader avoids unnecessary read-ahead across empty drive space.

[Both starting cards](../device/cloudstick-os/image/virtual-pi/README.md#upgrade-and-rollback-from-both-dev18-histories) · [Release checklist](../release/CHECKLIST.md)

## Fresh card and update compatibility · 2026-12-29T19:37:18Z

One clean virtual card passed the final installer, commissioning and two normal boots without swapping any setup files. The existing offer was blocked before any package download or installation. The following restart preserved the updater, key, status and drive. Both packaged readers passed eight local checks each. The final scoped review identified no data-integrity blocker in the new startup handoff.

[Virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Next update](../release/README.md#preparing-the-next-update-from-dev18)

## Automatic updater setup on fresh cards · 2026-12-29T18:54:17Z

Fresh setup now adds the dev18.1 updater after card setup succeeds. The first attempt caught an ordering problem. Testing later caught a service reload that affected SSH. The correction kept SSH active and completed service verification automatically on the next startup. The virtual test used a clean prepared card snapshot. All 266 local checks passed. The virtual Pi checked the public signature and recovery files, rejected altered metadata and kept the 16 GiB drive. Scheduled installation stayed off.

[Virtual procedure](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Release checklist](../release/CHECKLIST.md)

## Public update preparation and fresh virtual install · 2026-12-29T17:56:11Z

PR #15 was merged. Rebuilt the dev16 and dev18 package sets, verified the local revision 8 signature and four packages, and completed a clean three-boot ARM64 test. All 136 distinct updater tests passed, including the separate display rerun. No public download was added.

[Status and scope](PROJECT-STATUS.md) · [Release checklist](../release/CHECKLIST.md)

## First public release preparation · 2026-12-29T17:26:43Z

Reorganized the [front page](../README.md) around new and existing devices. Added the [website download example](FILES.md), clarified which passwords and update tools to use and prepared the matching Link installer with a 12-page illustrated guide. All five rebuilt packages matched the earlier build. Independent text and patch review found no blocker for the draft. The existing Pi was unchanged during this work.

## Preview 42.16 dev18 · live website downloads verified · 2026-12-29T17:11:08Z

After one supervised restart with the USB cable connected, the same 32 GiB drive returned in about 46 seconds. The public website listed the test folder after sign-in. All five downloads matched the original file names, sizes and SHA-256 checksums.

Five samples totaling 65,755 bytes were saved in five folders inside the configured website folder. Two separate files had the same name. The drive was safely ejected, and the samples were retained. All eight final Link readings were as expected, including a passing Guardian check.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · remote website download preparation · 2026-12-29T17:02:56Z

Verified five downloads again using the planned browser window with a local simulated website. Sample creation, read-back and refusal to overwrite an existing test folder passed in temporary storage.

[Website setup](START-HERE.md#optional-public-website)

## Preview 42.16 dev18 · signed-in website check · 2026-12-29T16:55:36Z

Public sign-in succeeded. The file page loaded with zero files, folders or download links. The five earlier Filen samples were outside the website folder.

In an offline browser test, all five downloads across five folders matched the original names, sizes and SHA-256 checksums (65,755 bytes total). Moving the sample folder outside the shared area reproduced the empty listing. Ten local download regression tests passed.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · website sign-in and release status · 2026-12-29T16:49:05Z

GitHub main matches merged PR #14. It includes the dev18 source and guides. The tested dev18.1 update tools and their guide are two local commits ahead. GitHub lists older previews only.

The website displayed its sign-in prompt over public HTTPS. Signed-in browsing and downloads are still unverified.

[Website setup](START-HERE.md#optional-public-website) · [USB update steps](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 · verified automatic Filen backup and public login · 2026-12-29T16:34:12Z

Five files totaling 65,755 bytes in five folders backed up automatically after safe eject. All five Filen downloads matched the original file sizes and SHA-256 checksums, including different files with the same name in separate folders. The queue was empty afterward and the backup worker stayed running.

The Pi confirmed the public Funnel route. HTTPS checks before, during and after the backup required a password for the home, diagnostics and maintenance paths.

[Setup and backup guide](START-HERE.md)

## Preview 42.16 dev18 · backup and public website checks · 2026-12-29T16:20:32Z

The public HTTPS address presented the CloudStick password challenge on all three checked paths. The automatic Filen transfer test is awaiting permission. The installed Link files matched. The paired check showed the backup service running and Guardian passed. The matching 32 GiB drive was mounted and idle. Offline checks covered five distinct files, folder separation, content mismatches and queue safety.

[Setup and backup guide](START-HERE.md)

## Preview 42.16 dev18 · physical update with USB connected · 2026-12-29T15:56:36Z

The Pi confirmed signed revision 7. The main Pi apps are dev18. Link and the Pi updater are dev18.1. The ejected 32 GiB drive returned with the original label and capacity. The cable remained connected.

Verified the signed installation, all 47 Link files, three Pi packages, seven active services, recovery settings and an empty backup queue. The private connection showed all eight expected readings in the installed Link window. Saved the previous and current recovery kits.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · supervised physical update · 2026-12-29T15:45:27Z

The supervised installer verified the eject with the cable connected, checked the idle backup queue and installed the Pi updater. It preserved the previous tools and verified the new update key. Both package readers verified signed revision 7 and rejected altered inputs. The Pi updater is verified. The laptop administrator prompt is waiting. Link and the Pi applications were still on dev16 at this checkpoint.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · physical update preparation · 2026-12-29T15:25:26Z

Verified the 47 installed Link files and the previous recovery kit. The prepared installer now handles interrupted tool installations for the two expected versions. All 17 readiness checks and 54 simulated recovery decisions passed. Signing and installation are pending.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18.1 · update after USB eject · 2026-12-29T15:02:13Z

The updater checks that the connected computer has ejected CLOUDSTICK, the scan belongs to this eject and the backup worker can pause. It keeps the USB drive offline during replacement and brings it back after either outcome. The signed dev18 apps and recovery pair remain unchanged. The virtual Pi passed rollback, upgrade and restart checks.

[Update with the cable connected](UPDATING.md#update-without-unplugging-usb)

## Preview 42.16 dev18 in-place update check · 2026-12-29T14:36:15Z

Verified the previous recovery kit and all five package checksums. Both readers accepted the signed private update and refused altered copies. An independent static check of the installation steps found no blocker on the supported path. The first physical check stopped before changes. Ejecting a drive can leave the USB data connection active. The updater requires a disconnected drive.

[Update from a laptop](UPDATING.md)

## Preview 42.16 dev18 website and Guardian update · 2026-12-29T14:10:25Z

The updater checks both programs against the signed package and saves their original files and setup record. The test kept the website address, sign-in settings, shared folder, test files and two pending backups. Recovery worked after interruptions while pausing and resuming services. The dev18 signed update now replaces the installed website and Guardian on the supported virtual Pi. The test restored both old programs after a deliberate failure and verified the new versions after a successful update and reboot.

[Test details](../release/README.md#dev18-virtual-update) · [Update guide](UPDATING.md)

## Preview 42.16 dev17 virtual installation tests · 2026-12-29T13:07:15Z

Fresh Setup had kept the dev16 installer checksum and rejected dev17. Setup and the image builder now share the expected filename and checksum. The build also compares the bundled installer with the updater. The upgrade kept the original virtual card, test files and two pending backup versions. The corrected dev17 build passed the signed upgrade, automatic rollback and fresh installation on an offline virtual Pi. Each installation path was checked after reboot.

[Test details](../release/README.md#dev17-virtual-installation-tests) · [Update guide](UPDATING.md)

## Preview 42.16 dev17 offline checks · 2026-12-29T11:40:49Z

Link checks uncertain installs without resending and hides old readings. Home keeps a valid rollback choice. Setup restores restart and account status. USB recovery rechecks the lock. The new website handles simultaneous requests and Guardian distinguishes a slow response from a password warning. The current tests also use the intended setup packages, simulated boot records and private website status. Earlier results are preserved below.

[Dev17 test details](../release/README.md#dev17-offline-results) · [Update guide](UPDATING.md)

## CloudStick dev16 audit and five-file test · 2026-12-29T11:18:52Z

[Audit and test results](../release/README.md#dev16-checks-on-29-december-2026) · [Setup guide](START-HERE.md)

All five Filen downloads matched. The public site required sign-in. The wider audit found eight issues to address before a first release. One upgraded device passed the five-file check, the queue emptied and Guardian passed. All 70 packaged Link tests passed. Three independent source reviews covered Link, Pi setup and updates, and backup, USB and website services.

## CloudStick dev16 backup sign-in · 2026-12-29T10:59:14Z

[Setup and backup guide](START-HERE.md)

The authorized drive is connected and idle. The owner approved the five-file test. The terminal is waiting for the first sign-in. The drive identity and safe eject capability matched. Link reported Filen running. The website required a password on all three paths again with USB attached.

## CloudStick dev16 website and backup checks · 2026-12-29T05:22:17Z

[Setup and backup guide](START-HERE.md) · [Installation record](PROJECT-STATUS.md#cloudstick-dev16-installed-in-place--2026-12-29t023457z)

The public website required the CloudStick password on all three tested paths in two rounds. Filen reported running. The laptop did not detect the USB drive for a new automatic backup. The public certificate and six unauthenticated responses passed. Both paired readings showed a successful Guardian result. The offline five-file comparison rejected incorrect data.

## CloudStick dev16 installed in place · 2026-12-29T02:34:57Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

Private Preview 42.16 dev16 revision 5 was confirmed on the Pi. The laptop app and Pi updater also passed verification. The original SD card stayed in place. Link kept its pairing and displayed eight matching readings, including a successful Guardian check. The Pi reported seven active services or timers, an empty backup queue and both recovery services enabled. The older idle private connection was refreshed once.

## CloudStick dev16 supervised installation · 2026-12-29T02:23:34Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

The owner approved installation on both devices. The first terminal is waiting for sign-in. Both devices are unchanged. Both signatures and the signed revision 5 files passed local checks again. The existing pairing worked before installation.

## CloudStick dev16 installation readiness · 2026-12-29T01:31:11Z

[Update instructions](UPDATING.md) · [Build inventory](../release/README.md)

Both signatures and the complete private kit were verified again. Installation is pending separate approval. The installed laptop app matched all 47 expected dev15 files. Recovery copies and the recorded publisher identity matched. USB and queue safeguards passed 19 synthetic cases.

## CloudStick 42.16 dev16 private update prepared · 2026-12-29T00:34:53Z

[Build inventory](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Prepared and verified the signed Pi app update and a signed inventory of the matching laptop, updater and recovery packages. Installation has not started. Verified both signatures after extracting the final archive. Both packaged readers checked the exact app payloads, including recovery copies. They rejected changes and different verification keys.

## CloudStick 42.16 dev16 signed virtual Pi upgrade and rollback · 2026-12-29T00:25:51Z

[Build and results](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

On the same virtual card, a forced failure restored dev15 automatically. A newer signed revision installed dev16 and passed a cold boot. The temporary signature is for the lab only. Matched all five build checksums twice. Verified the dev15 recovery packages, both pending versions, original setup record, partition identity, previous recovery copy and paused pairing. Tested both signed file readers. All 489 focused tests, 23 shell checks and 16 property and tooling tests passed. One optional ShellCheck control was skipped initially and passed in the full rerun. The first diagnostics run exposed a missing version constant in a test fixture. The corrected fixture left both builds identical.

## CloudStick 42.16 dev16 automatic Link refresh · 2026-12-29T00:01:31Z

[Pi connection](../device/cloudstick-os/firstboot/direct_server.py) · [Link](../device/cloudstick-os/laptop/start.py) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

The virtual Pi reproduced the missing Guardian report. After the update finished and the active session closed, Link showed Passed with the original pairing. The fix is in local test builds only. The Pi reloads its private connection after a completed update or rollback when idle. Link clears old readings and asks for a new report after a verified install. If the port briefly refuses the connection, only the status read can repeat once. The 321 focused tests passed. Three older test methods failed identically on the unchanged starting commit and this candidate. They cover historical file hashes, a maintenance test missing its lock and a permissions check.

## CloudStick 42.16 dev15 private connection refresh · 2026-12-28T23:45:03Z

[Release inventory](../release/SHA256SUMS) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Guardian’s last result is visible again in Link. The private connection was still running software from before the in-place update. Matched all three Pi package versions to the release files and verified 26 installed Python files. Refreshed only the idle private listener. Both readings showed Guardian passed. All eight readings matched the installed Link dashboard in a separate display test.

## CloudStick 42.16 dev15 in-place update · 2026-12-28T23:38:16Z

[Build and tests](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

The working Pi upgraded from dev10 to dev15. The laptop runs Link dev15 and the Pi updater is dev15.1. The signed update was confirmed on both devices. Verified all 47 Link files, preserved pairing and rollback copies, and checked the Pi services after installation. Guardian and its status collector passed. The backup queue was empty at the time of the check. Four outdated laptop shortcuts were removed from the menu with recovery copies kept. After an incorrect desktop version comparison, each expected version was read separately from the verified packages. The signed installation verified the desktop package. The auxiliary desktop comparison used a wrong prefix and was inconclusive.

## CloudStick 42.16 dev15 upgrade and recovery · 2026-12-28T22:56:42Z

[Build and tests](../release/README.md) · [Update guide](UPDATING.md) · [Earlier draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14)

Local source `f967e9abe971c4be87687734e03faff1242a8415`. Updated the Pi updater and Link to check the same software and recovery files. Kept the original installation record valid across upgrades. Added a build check and a backup queue check before recovery can report success. The local dev10 to dev15 upgrade, recovery to dev10 and fresh dev15 installation passed on disposable virtual Pis. Both installations survived a guest restart. No physical Pi was changed. All five packages rebuilt byte for byte. 685 selected tests passed.

## CloudStick Direct release preparation · 2026-12-28T22:29:10Z

[Draft #14](https://github.com/rtariq2015/cloudstick-direct/pull/14) · [Build and audit](../release/README.md)

Aligned desktop and first-boot inputs, kept backup warnings visible, distinguished name conflicts, reduced repeated directory checks and checked local metadata before updates. Added clearer account consent and an illustrated setup and update guide. Five local outputs matched their hashes. 650 selected tests passed. No deployment.

## Link 42.16 dev14 remote installation · 2026-12-28T21:55:13Z

[Remote installation](PROJECT-STATUS.md#link-4216-dev14-remote-installation) · CloudStick Link now includes Install on Pi. The local Linux package passed laptop checks and the update command passed virtual Pi tests. Testing used synthetic files, an offline SSH peer and a separate isolated ARM guest with simulated administrator approval, USB state and services. No live remote installation, off-site connection or cloud upload was tested in this milestone.

## Preview 42.16 dev13 supervised installation · 2026-12-28T21:34:05Z

[Supervised installation](PROJECT-STATUS.md#preview-4216-dev13-supervised-installation) · One supervised hardware test of the signed update passed. Link’s standard Send action could not confirm delivery. The supervised test covered a signed application update in place. Off-site installation, physical rollback and new cloud uploads remain untested.

## Preview 42.16 dev13 signing readiness · 2026-12-28T21:04:15Z

[Signing readiness](PROJECT-STATUS.md#preview-4216-dev13-signing-readiness) · The four package checks and the isolated signing preflight passed. A signed update and a real installation test are still pending. No device changes during signing preparation. No release key created or update sent.

## Preview 42.16 dev13 updater setup · 2026-12-28T20:48:41Z

[Updater setup](PROJECT-STATUS.md#preview-4216-dev13-updater-setup) · Local tests passed for the setup procedure and update screens. Neither update method has a verified signed release available. The owner authorized tool setup only. The change record is private. No application release was installed or published.

## Preview 42.16 dev13 readiness prerequisites · 2026-12-28T20:28:44Z

[Readiness](PROJECT-STATUS.md#preview-4216-dev13-readiness-prerequisites) · The read-only readiness check is complete. The update remains on hold until the private updater and recovery requirements are met. The one approved read-only check finished. The execution receipt records no installation, restart, configuration change, formatting or cloud test. Device findings remain private.

## Preview 42.16 dev13 update readiness · 2026-12-28T20:19:26Z

[Readiness](PROJECT-STATUS.md#preview-4216-dev13-update-readiness) · Local update and recovery files passed integrity checks. Installation remains on hold. Readiness checks only. No installation, restart, formatting, configuration changes or cloud tests.

## Preview 42.16 dev13 in-place update preparation · 2026-12-28T20:03:40Z

[Preparation](PROJECT-STATUS.md#preview-4216-dev13-in-place-update-preparation) · The in-place update materials and recovery copies are ready for a supervised check. No production update has been signed, installed or released. Local preparation only. No physical Pi connection, software installation, reboot, format, public sharing change or live cloud test.

## Preview 42.16 dev13 independent review · 2026-12-28T19:52:46Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev13-independent-review) · Two independent reviewers found no blocking security or data integrity issue in the supported dev13 private update. All 153 regression tests passed again. The three issues from dev12 stayed fixed in the scenarios tested. No physical Pi access, installed application changes, live backups, software release or SD card formatting.

## Preview 42.16 dev13 private update fixes · 2026-12-28T19:41:09Z

[Private update](PROJECT-STATUS.md#preview-4216-dev13-private-update-fixes) · The local dev13 build fixes all three issues from the dev12 review. All 153 regression tests passed. The virtual Pi restored the previous version, repaired the interrupted history message and kept a later update after restarting on the same virtual card. Local test builds and isolated virtual Pi only. No live device access, change to the installed laptop app, SD card formatting or software release.

## Preview 42.16 dev12 independent review · 2026-12-28T19:18:17Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev12-independent-review) · Two independent reviewers identified two medium issues and one low issue. All three were reproduced offline. No test data loss or installation without approval was observed. Resolve the two medium issues before a physical trial. Offline review only. No hardware login, application change, real signing setup, live backup or release.

## Preview 42.16 dev12 private update fixes · 2026-12-28T19:11:39Z

[Private update](PROJECT-STATUS.md#preview-4216-dev12-private-update-fixes) · All three dev11 findings were corrected in the local build. The virtual Pi recovered from a failed update and a failed first restore, then kept a fresh signed update after restarting on the same card. Local and virtual testing only. No physical Pi access, replacement of the installed laptop app, formatting or software release.

## Preview 42.16 dev11 independent review · 2026-12-28T18:55:42Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev11-independent-review) · Two independent reviewers found one medium and two low issues. The offline checks with synthetic data showed no unauthorized installation or loss of test data. Resolve the recovery warning before a physical trial. Offline review only. No hardware login, application change, real signing setup, live backup or release.

## Preview 42.16 dev11 private update · 2026-12-28T18:47:16Z

[Private update](PROJECT-STATUS.md#preview-4216-dev11-private-update) · The virtual Pi restored the earlier version after a forced failure, then accepted the next signed update and kept it after a restart. The same virtual card retained its data. Virtual Pi only. No login to a physical device, installation on hardware, SD card formatting or software release.

## Preview 42.16 dev10 update readiness · 2026-12-28T18:08:01Z

[Update readiness](PROJECT-STATUS.md#preview-4216-dev10-update-readiness) · The in-place update is on hold. The six local packages match the independent review. The configured GitHub channel has no signed dev10 update. Read-only diagnostics only. No SSH session, software change, restart, card formatting or cloud backup test.

## Preview 42.16 dev10 independent review · 2026-12-28T17:31:31Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev10-independent-review) · The independent offline review found no blocking issue in Preview 42.16 dev10 for the tested upgrade path. All five checks that failed on dev9 now pass. Hardware testing is still pending. No physical Pi access, installation on hardware, live account access, cloud upload, reboot or software release.

## Preview 42.16 dev10 installation and diagnostics · 2026-12-28T17:01:08Z

[Installation and diagnostics](PROJECT-STATUS.md#preview-4216-dev10-installation-and-diagnostics) · Preview 42.16 dev10 passed the virtual Pi upgrade, rollback and restart tests without formatting. Diagnostics now show backup conflicts and safe-eject waits. Setup detected incomplete installations and conflicting startup rules. All device testing used a virtual Pi. No physical Pi, real USB drive, public website or cloud account was accessed.

## Preview 42.16 dev9 independent review · 2026-12-28T16:44:24Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev9-independent-review) · Both dev8 fixes passed the dev9 review. The new backup messages can be missing from diagnostic history. Two installation checks also need attention outside the standard update path. Keep dev9 in testing. No physical Pi access, installation, account access, upload, reboot or software release.

## Preview 42.16 dev9 update verification · 2026-12-28T16:33:46Z

[Update verification](PROJECT-STATUS.md#preview-4216-dev9-update-verification) · Preview 42.16 dev9 passed the virtual Pi update, rollback and restart checks without formatting. The older updater declined the new package. A backup restart during the final check correctly prevented a false success message. All device testing ran on a virtual Pi. No physical Pi, real USB drive, public website or cloud account was accessed.

## Preview 42.16 dev8 independent review · 2026-12-28T16:15:56Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev8-independent-review) · Hold Preview 42.16 dev8. The backup repair passed review. Two update problems remain, one with confirming backup startup and one with installing the updater in the right order. No physical Pi access, installation, account access, upload, reboot or software release.

## Preview 42.16 dev8 backup recovery · 2026-12-28T16:06:46Z

[Backup recovery](PROJECT-STATUS.md#preview-4216-dev8-backup-recovery) · Preview 42.16 dev8 recovered a missed upload confirmation and saved the newest edit after a virtual Pi restart. Both earlier versions survived in History. All device testing ran offline on a virtual Pi. No physical device, real USB drive, website or cloud account was accessed.

## Preview 42.16 dev7 independent review · 2026-12-28T15:49:32Z

[Independent review](PROJECT-STATUS.md#preview-4216-dev7-independent-review) · Hold Preview 42.16 dev7. A new edit can stay stuck in the backup queue after an earlier upload loses confirmation. No changes to any device or account. No installation, reboot, live upload or public release.

## Preview 42.16 dev7 compatibility and rollback · 2026-12-28T15:38:51Z

[Update and rollback](PROJECT-STATUS.md#preview-4216-dev7-compatibility-and-rollback) · Preview 42.16 dev7 passed the in-place upgrade and automatic rollback tests on one virtual Pi card. Neither step required formatting. Offline testing only. No physical Pi, real USB drive, web service or cloud account was accessed or modified.

## Preview 42.16 dev6 update and rollback · 2026-12-28T15:15:51Z

[Update and rollback](PROJECT-STATUS.md#preview-4216-dev6-update-and-rollback) · The upgrade to 42.16 dev6 failed its final check on the virtual Pi. Automatic rollback passed, including a restart on the same card. Keep the existing installation. The physical Pi, SD card, USB equipment, Filen and public website were untouched.

## Preview 42.16 dev6 backup protection · 2026-12-28T14:54:44Z

[Backup checks](PROJECT-STATUS.md#preview-4216-dev6-backup-protection) · Both backup fixes passed the offline virtual Pi tests. The physical Pi is unchanged. No physical Pi, USB drive, live website or cloud account was accessed or changed.

## Preview 42.16 dev5 review and project audit · 2026-12-28T14:20:07Z

[Review and audit](PROJECT-STATUS.md#preview-4216-dev5-review-and-project-audit) · Four independent reviews completed. Hold the dev5 rollout until backup completion and the upgrade path are reliable. No physical Pi, USB drive, live website, credential or cloud account was accessed or changed.

## Preview 42.16 website setup · 2026-12-28T13:55:34Z

[Website setup tests](PROJECT-STATUS.md#preview-4216-website-setup) · Preview 42.16 dev5 adds optional public website setup on the Pi and waits for a slow address to become available. Only the offline virtual machine received the test packages. No physical Pi, USB drive, cloud account or public website was changed.

## Preview 42.16 dev4 website startup · 2026-12-28T13:28:54Z

[Public access check](PROJECT-STATUS.md#preview-4216-dev4-website-startup) · The public test website required a password on both devices and again after the setup connection closed. The Pi restarted once. The website address and the matching Guardian setting were saved after backup. The website restarted and the temporary delay was removed. No formatting or file transfer was requested. The owner enabled persistent public access to the password-protected test website.

## Preview 42.16 dev4 public access · 2026-12-28T12:47:24Z

[Public access check](PROJECT-STATUS.md#preview-4216-dev4-public-access) · The website remains private. A suspended USB connection blocked the public setup checks. The USB recovery tool ran. A USB service restart was not confirmed. The Pi did not reboot and the website was unchanged.

## Preview 42.16 dev4 website check · 2026-12-28T11:52:11Z

[Website check](PROJECT-STATUS.md#preview-4216-dev4-website-check) · Public website setup remains incomplete. The last connection closed before the first remote check returned. No public address was verified. No website change was observed. Both earlier checks stopped before administrator access. The final connection returned no activation result.

## Preview 42.16 dev4 folder backup test · 2026-12-28T05:01:31Z

[Five-file backup test](PROJECT-STATUS.md#preview-4216-dev4-folder-backup-test) · All five sample files reached Filen automatically. Separate downloads matched the originals byte for byte, including two files with the same name in different folders. The backup queue cleared. One supervised connection checked the existing setup. Five new samples were retained on USB and in Filen. No settings change, reboot of the physical device or software deployment.

## Preview 42.16 dev4 restart and backup check · 2026-12-28T04:25:43Z

[Supervised restart check](PROJECT-STATUS.md#preview-4216-dev4-restart-and-backup-check) · The Pi restarted once, the saved laptop pairing worked again, and a new USB file reached Filen automatically. A separate download matched the original byte for byte. Both test copies were retained. No formatting, configuration change or new pairing.

## Preview 42.16 dev4 supervised update · 2026-12-28T03:53:16Z

[Completed a supervised dev4 update](PROJECT-STATUS.md#preview-4216-dev4-supervised-update). Checked 113 installed files, reopened Link without a new pairing code and confirmed two scheduled status readings. The trial preserved the existing card and verified both recovery packages.

## Preview 42.16 dev4 independent review · 2026-12-28T03:04:56Z

[Reviewed dev4 independently](PROJECT-STATUS.md#preview-4216-dev4-independent-review). Verified the two packages, the previous test evidence and the three fixes. Confirmed a limitation when running two copies of 42.15 and a private temporary file that can remain after a sudden exit. The reviewer supports supervised testing. No application or hardware changes.

## Preview 42.16 dev4 pairing fixes · 2026-12-28T02:57:47Z

[Fixed three pairing issues](PROJECT-STATUS.md#preview-4216-dev4-pairing-fixes). An older window can no longer take over the tested save. Orca stops retrying after a change of Pi. Link offers **Review saved pairing** after a save error. All 178 laptop tests passed and the 85 Pi tests passed again on ARM. Tested updates in both directions and automatic recovery from a failed final check on the virtual Pi. No physical changes.

## Preview 42.16 dev3 independent review · 2026-12-28T02:34:30Z

[Reviewed the exact dev3 packages](PROJECT-STATUS.md#preview-4216-dev3-independent-review). Verified the archive checksums and earlier test records. Confirmed the removal screen fix and reproduced a narrow overlap with older versions, a pending connector retry and unclear interrupted-save guidance. No software or hardware change.

## Pairing update and rollback · 2026-12-28T02:05:29Z

[Fixed both pairing issues and tested recovery](PROJECT-STATUS.md#pairing-update-and-rollback). Link now checks for other windows and refreshes the saved connection after an uncertain removal. All 172 laptop tests passed and 80 Pi tests passed again on ARM. Verified both upgrade directions and automatic Pi recovery after a simulated failure. No physical changes.

## Final pairing review · 2026-12-28T01:45:54Z

[Reviewed the final pairing fixes](PROJECT-STATUS.md#final-pairing-review). The five original checks passed. Separate tests confirmed an upgrade risk if an older client is still pairing and a misleading message after a disk error. The installed apps were unchanged.

## Pairing fixes and in-place update test · 2026-12-28T01:33:52Z

[Corrected all five pairing findings](PROJECT-STATUS.md#pairing-fixes-and-in-place-update-test) and reduced delays when opening panels. Both apps passed isolated laptop checks. The virtual Pi kept the sample data during an in-place update and passed the repeated checks.

## Pairing interface review · 2026-12-28T01:07:43Z

[Completed the independent review](PROJECT-STATUS.md#pairing-interface-review) of the development pairing screens and verified the two findings. Additional checks found a cancellation warning missing from Setup, incomplete cleanup after a failed save and a line wrapping issue. No product files were changed.

## Pairing interface preview · 2026-12-28T00:48:46Z

[Updated the pairing screens locally](PROJECT-STATUS.md#pairing-interface-preview). The Pi shows a countdown and instructions for expired codes. Link offers an explicit way to enter a new code from Overview. All 106 focused tests passed.

## Preview 42.15 card verification · 2026-12-28T00:04:39Z

Completed one approved write and [direct verification](PROJECT-STATUS.md#preview-4215-card-verification) of the reviewed Preview 42.15 image. All 5,821,693,952 image bytes matched by SHA-256. No Pi boot or software release occurred.

## Preview 42.15 spare card preparation · 2026-12-27T23:51:51Z

Prepared the [local spare card kit](PROJECT-STATUS.md#preview-4215-spare-card-preparation) with an offline checklist, a copy checker and four sample files. All 258 original kit entries and the five included packages matched the independent review record. The compressed image, all 5,821,693,952 expanded bytes and both partition boundaries matched. All 11 files listed for the spare kit passed their checks. No software release, card write or hardware trial occurred.

## Preview 42.15 independent review · 2026-12-27T23:39:50Z

The [independent review](PROJECT-STATUS.md#preview-4215-independent-review) confirmed the two 42.14 website fixes. All 362 focused tests passed on the first run, with no skips. They cover setup (92), backup (82), updater (50), laptop Link (34), maintenance and Home (73), and virtual Pi helpers (31). They overlap the original build tests. The kit, image and retained drive checks matched. No physical device or software was changed.

## Preview 42.15 · 2026-12-27T23:03:52Z

[Preview 42.15](PROJECT-STATUS.md#preview-4215-test-record) adds **Check result** for uncertain repairs and explains when Guardian can change Wi-Fi networks. 543 application tests passed in eight suites. One administrator-only SD test was skipped. All 34 Linux laptop tests and the three selected virtual Pi stages passed. The test drive matched after reboot. No changes to the physical Pi, real USB storage, laptop installation or accounts. No software release, card write or merge.

## Preview 42.14 independent review · 2026-12-27T22:10:23Z

The [independent review](PROJECT-STATUS.md#preview-4214-independent-review) confirmed the recovery changes on the fresh candidate. Dropped replies exposed misleading repair buttons. A simulated network switch contradicted the website’s Wi-Fi notice. Both findings are low severity.

All 358 focused tests passed, including 34 laptop tests. All 258 kit files matched. The coordinator separately verified the five packages, the compressed and expanded SD image, 247 product files and 302 image entries and permissions. All 114 saved evidence checksums matched. The 12 recorded virtual Pi stages included three simultaneous starts. All seven pairs of full 16 GiB test-drive checksums matched. No virtual Pi was booted again during this review.

Keep the working card intact. The reviewer recommends only a separately approved, supervised trial on a spare card with sample files. No software or physical device changed.

## Preview 42.14 · 2026-12-27T21:49:07Z

[Preview 42.14](PROJECT-STATUS.md#preview-4214-test-record) checks which copy of Home is running and remembers interrupted work on the Pi. Link and the website require review before another task can start.

543 application tests passed across eight suites. One administrator-only SD test was skipped. All 34 packaged laptop tests and 12 virtual Pi stages passed. All seven drive comparisons matched. No connection to a physical Pi, account sign-in, change to real USB storage, application installation, software publication or merge.

## Preview 42.13 independent review · 2026-12-27T20:11:59Z

The [independent review](PROJECT-STATUS.md#preview-4213-independent-review) found three medium issues. Additional tests reproduced a wrong Home version after a failed save, a missing task after Link access changed and a missing repair result after the local website service restarted. All 342 focused tests passed. The coordinator rechecked saved evidence from 12 virtual stages. No product or physical device changed.

## Preview 42.13 · 2026-12-27T19:54:12Z

[Preview 42.13](PROJECT-STATUS.md#preview-4213-test-record) shows the last verified Home version and the outcome of an update. An interrupted Link request remains visible after a restart until someone reviews it on the Pi.

538 application tests passed across eight suites. One administrator-only SD test was skipped. All 32 packaged laptop tests and 12 virtual Pi stages passed. All seven drive comparisons matched. No connection to a physical Pi, account sign-in, change to real USB storage, application installation, software publication or merge.

## Preview 42.12 independent review · 2026-12-27T18:44:53Z

The [independent review](PROJECT-STATUS.md#preview-4212-independent-review) confirmed the setup and backup list fixes in the tested paths. SSH recovery held. Additional tests reproduced incorrect Home update status and loss of an unfinished task after a simulated restart. All 295 focused tests passed and the saved results from 12 virtual stages were rechecked. No application or physical device changed.

## Preview 42.12 · 2026-12-27T18:15:47Z

[Preview 42.12](PROJECT-STATUS.md#preview-4212-test-record) addresses the five issues reported in the 42.11 review. Setup waits for a confirmed write, the backup list checks when the data was collected, and Link handles all update replies and interrupted requests.

529 application tests passed across eight suites. One administrator-only SD test was skipped. All 28 packaged laptop tests and 12 virtual Pi stages passed. All seven drive comparisons matched. No connection to a physical Pi, account sign-in, change to real USB storage, application installation, software publication or merge.

## Preview 42.11 independent review · 2026-12-27T17:13:35Z

The [independent review](PROJECT-STATUS.md#preview-4211-independent-review) found four medium issues and one low issue. The SSH and early Guardian fixes held. Additional checks exposed gaps in saving setup, the freshness of the backup list and two laptop controls. The coordinator ran 264 focused tests and checked the saved evidence from all 12 virtual stages. No application files or devices changed.

## Preview 42.11 · 2026-12-27T16:56:03Z

[Preview 42.11](PROJECT-STATUS.md#preview-4211-test-record) delayed Guardian and the first automatic drive refresh until their respective checks passed. It preserved the SSH startup preference after interruption and added a warning for an overdue or failed local backup list refresh.

CloudStick Link is a separate Linux laptop app with Windows-style navigation. It uses the same private pairing as its local MCP connector. The overview separates a scheduled Guardian check from its last reported result. If a check fails or expires, the app clears the old readings and disables the maintenance controls. The laptop can ask to restart the local website, look for saved Wi-Fi networks or check for an update. Each request needs Review on the Pi within two minutes. Link checks the reply against the request it sent. It does not install updates, accept arbitrary commands or start a new SSH server.

All 12 virtual Pi stages passed. Guardian stayed off through both interrupted installations. The local backup list now warns about late or failed checks. CloudStick Link passed 25 separate laptop tests with a simulated connection. 525 application tests passed across eight suites. One administrator-only case was skipped. Separate results include 25 laptop app tests, 16 virtual lab tests, 23 shell tests and 15 tooling tests with one skip. The inventory panel displayed nine sample states at each of two screen sizes. No software was installed on the physical Pi or laptop.

## Preview 42.10 independent review · 2026-12-27T15:15:10Z

The [independent review](PROJECT-STATUS.md#preview-4210-independent-review) found two medium concerns involving Guardian after an interrupted setup and the freshness of the local backup list. All 214 focused tests passed. The coordinator verified the saved results for both SSH starting states and seven full drive comparisons. No application files or devices changed. Upgrades and unattended use remain on hold.

## Preview 42.10 · 2026-12-27T14:57:30Z

[Preview 42.10](PROJECT-STATUS.md#preview-4210-test-record) corrected SSH recovery when remote login was already running. The lab now checks the kernel, startup archive, launch settings and guest hardware profile. It checks both SSH starting states and compares the full drive across restarts. 516 application tests passed. One administrator-only case was skipped. Separate checks passed for all 10 virtual Pi helper tests, 23 shell tests and 15 tooling tests. One optional tooling test was skipped. All three simultaneous starts hit the 45-second limit while gathering the list of local backups. Each recovered on a scheduled retry. Both individual checks finished on the first try in about 23–26 seconds. The delay under load still needs investigation. This job does not transfer files to Filen. No physical Pi or live account changed.

## Preview 42.9 · 2026-12-27T13:37:56Z

[Preview 42.9](PROJECT-STATUS.md#preview-429-test-record) keeps an accepted pause, protects Guardian after completion, clears stale laptop checks and corrects SSH warnings. The application suites passed 505 tests. One administrator-only case was skipped. The count includes the new regression tests and excludes separate tooling and virtual checks. The seven core virtual stages covered a fresh installation, two injected failures and three restarts. The extra interruption test found another SSH recovery problem. No physical Pi or live account changed.

## Preview 42.8 independent review · 2026-12-27T12:53:38Z

[Independent review](PROJECT-STATUS.md#preview-428-independent-review) completed. All four findings were reproduced with simulated services. The review covered 227 standard cases. 226 passed, including the corrected test fixture, and one administrator-only case was skipped. Additional failure simulations reproduced the findings. The earlier 496 application passes and seven virtual stages are separate build evidence. Do not add these counts together.

Hold upgrades and unattended use. The review found one high and three medium issues. A supervised spare-card trial is conditional and has no approval yet. No application, physical device or cloud account changed during this review.

## Preview 42.8 · 2026-12-27T12:36:56Z

The fresh image preserves both SSH settings at first boot. The local installer now records unfinished SSH changes for recovery. Manager and the Pi check the current installation records before allowing Accounts. The desktop loads that check while the setup files are still available.

[Verification](PROJECT-STATUS.md#preview-428-test-record) covered a clean setup, interruption and restarts. The application suites passed 496 tests and skipped one privileged case. The 42.8 build is local and unsigned. No physical Pi or cloud account changed.

<details>
<summary>Earlier records and decisions</summary>

## 2026-12-07 — final combined integration accepted

Fixed independent Codex Sol high accepted tree `f24a9db463598ec386cce9d3435a9b2c6847b354` with no scoped blockers. Independent53memory scenarios and two actual inventory checks with subprocess mocked passed; worker27distinct Python methods/Bats9/persistence retained. All11original hardening hashes unchanged. No merge or Pi operation; exact-head owner merge decision next.


## 2026-12-07 — supplementary findings addressed in combined candidate

CodeRabbit parent review produced11findings; Pullfrog DeepSeek prior-head review found no confirmed hardening defect. Dependent candidate corrects five tooling/SSH issues plus six reporting issues, retains original eleven hardening hashes, and passes27distinct affected Python methods, Bats9 and fresh-process native persistence. Independent exact-candidate review is pending; no merge/Pi changes.


## 2026-12-07 — integration source verification and deferred proposals

Verified PR6→PR7 ancestry, reviewed component/source/test/pin identity and current draft/CI/review limits without repeating application tests. Documented nine deferred features and a proposed owner merge package; no merges, installer implementation or Pi operations. See [integration readiness](INTEGRATION-READINESS.md) and [future proposals](FUTURE-FEATURES.md).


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


## 2026-12-07 — focused local executable-path hardening candidate

Updated 2026-12-07T11:56:37.536946Z. Replaced ten direct basename calls with declared Debian13 paths and refreshed only dependent candidate pins/inventory. 54distinct synthetic/relevant tests passed; scans retain40Ruff/51Bandit warnings, no B607 on affected files. Independent review pending; no publication or Pi change. Prior reporting-only records below are historical. See [focused report](EXECUTABLE-PATH-HARDENING.md).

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


## Static triage reporting correction

Review1 confirmed classifications/privacy but blocked stale summary facts. Updated
verified source to a31d20a and current remaining/blocker fields to completed triage.
No finding/source changes, rescans, tests or Pi operations; confirmation2pending.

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


## 2026-12-07 04:15 UTC — DSI final review accepted

Independent review2/2 accepted corrected tree5ba586d3 for sanitized draft publication
and R3package for requesting one owner-approved metadata-only collection. Fresh
three collector methods/ten deadline phases and guarded offline check passed;
prior adapter/snapshot/index evidence retained. Correction/review budgets exhausted;
no new Pi operation, protected read, source export, publication, merge or deployment.

## 2026-12-07 — Consolidated readiness draft published

Published [draft PR #6](https://github.com/rtariq2015/cloudstick-direct/pull/6),
source candidate95d6a6754e66be13c351f9802c49c6fd9ec10c4a, after independent
provenance/privacy acceptance of26paths and12unchanged reviewed component copies.
One meaningful tooling/report commit; this subsequent update records actual PR and
check metadata, not its own SHA. CodeRabbit draft not reviewed; no Actions/check
runs observed, Pullfrog not invoked. No application/Pi change, merge or release.

## Latest — consolidated verified readiness draft

ShellCheck/Bats configuration and SSH readiness are consolidated with the bounded
device baseline and explicit DecisionGate/Fleet/Gitleaks limits. See
[verified readiness](VERIFIED-READINESS.md). No new Pi/application/Gitleaks operation.
Prior dated preparation/blocker entries below are historical where superseded.

## 2026-12-07 02:24 UTC — Read-only device baseline collected

Owner-approved guard-r1 invocation succeeded once in2.18seconds. Hashed43of49known
files:38match exact GitHub main,5match retained original/deployed receipts,6protected
not read,0missing. Selected12units nonfailed; sanitized resource/service snapshot
saved in DEVICE-BASELINE.json. Unknown shallow entries remain unclassified. Prior
failed attempt, guard review history and counters retained. No source export,
privilege elevation, production change, Gitleaks action or publication. Installer
scope preparation is next, subject to existing hardware/deployment boundaries.

## 2026-12-07 — Tooling accepted; device collection blocked

Independent review accepted ShellCheck0.12.0/Bats1.14.0 and the bounded unprivileged
collector/transport. Verified49 source references against exact GitHub main
d5923fce98144333bfbabea52fdefd039aaac335. One-shot SSH returned255 without a validated
report; device inventory/comparison/health remain unobserved. Preserved receipts,
old counters and sanitized evidence; no replay, production changes or publication.
Gitleaks inactive; Fleet restricted standalone Pi integration unsupported. Partial
progress is not device/hardware acceptance.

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
# Project changelog

## 2026-12-06T23:44:23.037228Z — HTTP installation complete

**Cooperative HTTP is installed.** Owner manual checksum-verified installation returned INSTALLED and retained backups. Separate unprivileged read-back at **2026-12-06T23:43:17Z** matched both installed hashes to the receipt, passed syntax, confirmed original folder permissions and website active/running with expected HEAD401/authentication challenge. Only the website restarted; USB, storage image, mounts, network, Funnel and credentials were unchanged. Selected-file verification is not authenticated-download, timing fault-injection or full hardware acceptance. Connected/writable USB residual risk and cooperative HTTP exclusions remain. Earlier failed updater packages/rollback and all counters are preserved; no new application test suite was run for this report. CodeRabbit prior draft skip/Pullfrog non-invocation remain unchanged; fixed source and scoped helper reviews supply the recorded acceptance. No active PR; PR4 merged. Next proposed work is bounded completion of the existing fresh installer for a spare SD card, then separately approved qualification/release. Suggested owner prompt: “Let us scope the existing installer for a spare SD card.”

## 2026-12-06T23:38:35.677091Z — Manual read-only patch validation next

The cooperative HTTP source is merged in PR #4 but **not installed**. The latest updater attempt rolled back before replacement publication and restored metadata. A dated read-only snapshot at 23:11:05 UTC found original source hashes, private permissions and active website/expected HEAD401. Owner-provided checks then identified one mismatched patch containing unnecessary unchanged UI context. The narrowed patch passed fixed review; a diagnostic-only warning containment correction independently passed 31 mocked checks. Two reviewed diagnostic files were privately transferred with checksum verification. Next: owner runs the supplied **read-only in-memory transformation check**, then coordinator assesses installation readiness. No consumed updater replay; no USB, network or credential change. Test/review evidence remains synthetic, and current health after dated observations is unknown. CodeRabbit prior draft skip and Pullfrog non-invocation remain unchanged; no fresh bot approval. Existing owner continuation and all prior counters persist; no new approval requested.

## 2026-12-06T22:59:28.333467Z — Repaired private-home bundle accepted

R11 repaired bundle independently ACCEPTED FOR ONE BOUNDED PRIVATE-HOME FILE INSTALLATION. Exact manifest/pins/checksums and247priorfiles match; actual run--check and shipped12receiptchecks pass. Private-home ACL cleanup corrections, restored unchanged receipt metadata and original review-document pins are verified. Fresh private upload/password retry is ready under existing owner instruction. No application installation confirmed yet; dated22:20originalsource/website verification remains latest. No publicsharing/USB/network/credential changes.


## 2026-12-06T22:55:20.879507Z — Coordinator checksum mistake corrected

Coordinator packaging mistake changed two review-instruction files after checksums were recorded; independent review correctly rejected that bundle. Restored the exact original pinned copies from immutable R10, without changing manifest/runtime code/payload/commands. Complete manifest/checksums/prior247artifacts now match; shipped12receipt/verification checks and actual run--check pass. Independent confirmation of this exact repair is pending. Application remains uninstalled; no new Pi/upload action. Earlier missing receipt metadata and ACL corrections remain fixed.


## 2026-12-06T22:48:58.512164Z — Success-receipt metadata restored

R10 independent review passed both ACL cleanup corrections(26checks) but found a missing local success-receipt metadata file. R11 restores the unchanged accepted metadata file and pins it; all runtime Python, maintenance payload and upload/root commands are byte-identical to R10.12coordinator checks passed, including the original missing-file reproduction, actual shipped clean/capture with harmless synthetic success, malformed receipt rejection and dependency verification. Targeted metadata-only review pending. No upload or Pi action; source remains unchanged per dated22:20 verification.


## 2026-12-06T22:41:22.276464Z — Private-home cleanup fixes tested

R10 corrects both R9 ACL cleanup findings: all private-home validation/restoration failures latch recovery closed, and complete state-specific original-group/ownership/mode checks precede ACL removal.47helper tests and11selected transfer tests passed; two original defects reproduced against R9. Application transformations remain unchanged; fresh file-transfer binding is pinned to the corrected maintenance payload. Independent review pending. No upload/new Pi action; dated22:20 source/website observation remains the latest.


## 2026-12-06T22:36:20.555241Z — ACL cleanup review findings

R9 private-home review is BLOCKED on two Medium cleanup findings: identity/attribute read failures bypass the persistent recovery latch, and cleanup omits original-group validation. R10 is correcting only those paths with regressions. Independent26passes/25 read-only fixture errors remain separate from worker35helper+11transport passes. ACL permission bounds and file-transfer payload binding were verified. No new Pi/upload/application changes; original application remains unchanged per dated22:20 verification. Owner continuation/retry and all counters retained.


## 2026-12-06T22:30:12.703964Z — Private-home compatibility candidate tested

R9 updater compatibility candidate passed35helper/ACL regressions and11selected transport checks. It preserves the existing private home folder, temporarily allowing only the original owner necessary traversal while root protection is active, then removes that exact temporary ACL and restores original metadata. Real owned-directory ACL roundtrip passed; root ownership/services mocked. Application server/authentication transformations are unchanged. Independent ACL/payload-binding review pending; no new Pi/upload action. Dated22:20 verification still shows original source and healthy website.


## 2026-12-06T22:23:59.126123Z — Authentication stop and source verification

The file-based attempt uploaded its verified private staging file, then stopped after three sudo prompts with no installation receipt. Owner requested another attempt. Scoped read-only verification at2026-12-06T22:20:04Z found no update process, both original application source hashes unchanged, and website active/running with expected HEAD401 challenge. Exact authentication failure cause is unknown. A newly observed private home-directory permission prerequisite would reject the current helper; a minimal privacy-preserving compatibility correction is being prepared before a fresh reviewed attempt. No blind replay or public permission widening.

Earlier dated readiness records below are historical.


## 2026-12-06T22:11:21.856900Z — File-transfer review accepted

R8 private file-transfer/loader package is independently ACCEPTED FOR ONE BOUNDED FILE-BASED INSTALLATION, with no blocking findings. Independent53memory tests passed; the existing27fixture tests could not run assertions because of read-only setup restrictions. Worker27focused passes remain separate; accepted R5 maintenance code is byte-identical. One fresh coordinated private upload and owner-TTY installation is next. No upload or Pi action yet; old E2BIG pre-exec attempt/guard preserved, no public/cloud sharing.


## 2026-12-06T22:04:30.901031Z — Private file-transfer candidate tested

R8 private file-transfer candidate passed27focused tests and local pin verification. Small commands(max2442root/1696upload bytes) transfer the exact independently accepted update as a private file, verify its checksum and execute verified in-memory bytes through owner TTY. Accepted R5 maintenance payload is byte-identical; no maintenance suite rerun needed. Independent transport/loader review pending, no upload/Pi action. No GoogleDrive/public link. Prior E2BIG attempt never started SSH; old guard/counters retained.


## 2026-12-06T21:59:16.746245Z — Private file-transfer approach selected

Owner proposed uploading the update as a file. Coordinator is preparing private direct SSH staging and a small checksum-verifying execution command; no Google Drive or public link is needed. Exact independently accepted R5 maintenance payload remains unchanged. R7 compact route completed37focused tests and harmless launch checks, but is preserved unused in favor of file transfer. No Pi/upload/installation action yet. Prior E2BIG attempt did not start SSH; consumed guard and all counters retained.


## 2026-12-06T21:54:23.077140Z — Compact command bound corrected

The accepted update remains unchanged and not installed. R6 compact representation is54057bytes but its build hit a coordinator-imposed32768byte guard; that guard was overly conservative, not the operating-system limit. R7 uses a strict65536byte argument bound plus total argv/environment checks and harmless local launch tests. The earlier176793byte invocation failed E2BIG before SSH could spawn; no Pi action or password failure occurred. Packaging tests/review remain before fresh owner terminal.


## 2026-12-06T21:51:15.222666Z — Pre-exec argument-size failure

R5 remains independently accepted, but its first local invocation stopped before SSH could spawn: one command argument was176793bytes and the same-kernel harmless probe reproduced E2BIG. This was not a password failure and no Pi operation occurred. R6 will compact the transport representation while preserving the reviewed update payload byte-for-byte, then verify/review that packaging change before a fresh one-shot invocation. Consumed R5 guard is retained; no blind replay or source changes.


## 2026-12-06T21:47:38.473122Z — R5 installation review accepted

R5 protected installation package independently ACCEPTED FOR ONE BOUNDED INSTALLATION. Independent22selected+five supplemental memory tests passed with zero failures/errors/skips; implementation81passes remain separate. Runtime guards and owner private TTY authentication are still required. No installation has run yet. Accepted source is merged; one coordinated update will preserve private configuration, back up originals, briefly pause only the website, restore metadata and verify health. USB/network/credentials remain outside the update.

Earlier dated blocked-package entries below are historical.


## 2026-12-06T21:41:36.896935Z — R5 persistent cleanup latch tested

R5 maintenance candidate adds a persistent transaction recovery-blocking latch before lease-cleanup descriptor invalidation, retained across repeat cleanup and journal failures. Final81local methods passed, zero skips/errors/failures, including six new actual cleanup/main regressions and retained kernel fixtures. Independent package review pending. No Pi/transport/installation action; accepted HTTP application source remains merged. All prior counters preserved under owner continuation.


## 2026-12-06T21:36:52.778643Z — Persistent cleanup-state finding

R4 package review remains BLOCKED on one High cleanup/recovery integration defect: an initial lease-release failure can be forgotten by a later empty cleanup, permitting recovery with invalid original-file references. R5 is adding a persistent recovery-blocking latch and actual-main regressions. No Pi/transport/install action occurred; HTTP source is already accepted/merged. Independent11focused passes/three EROFS errors, five selected guards and four memory scenarios are separate from worker75passes. Owner continuation and earlier counters retained.

Earlier dated entries below are historical.


## 2026-12-06T21:30:46.687820Z — R4 maintenance correction tested

R4 installation-helper candidate corrects the three R3 review findings: final abort/deadline boundary, explicit pending-break lease release, and cleanup before recovery service calls. All75 local methods passed, zero skips/errors/failures, including real owned-kernel pending-break cleanup and descriptor-reuse checks. Separate fixed review is pending; no Pi/transport/install action. Accepted application source remains merged and unchanged. Owner-authorized continuation and all earlier counters retained.


## 2026-12-06T21:24:41.375610Z — Protected update review findings

R3 protected installation review is BLOCKED on three concrete helper defects: missing final abort/deadline check before commit, pending lease-break state mistaken for released ownership, and recovery service calls before lease cleanup. No Pi/transport/installation action occurred. Owner-authorized continuation is correcting only these paths and adding regressions; application source remains accepted/merged. Worker61passes are separate from independent36passes/25 read-only fixture errors/seven supplemental scenarios. Prior preparation/review counts remain recorded.

Earlier dated entries below are historical.


## 2026-12-06T21:15:52.938852Z — Protected maintenance candidate ready

Protected R3 maintenance candidate is implemented locally:61 tests passed, zero skips/failures/errors, including nine real local kernel lease/FD/inode methods and eight historical vulnerability reproductions. Root ownership/service effects remain simulated. Separate fixed independent package review is pending. No Pi/transport/install action occurred. Source remains accepted/merged; owner continuation applies to this two-file installation only, all earlier counters retained.


## 2026-12-06T21:05:36.358196Z — Bounded maintenance route identified

Fixed read-only architecture assessment found a bounded route for the already-approved two-file installation: temporary descriptor-bound namespace protection, website-only pause, exclusive original-file leases, durable backups/journal and retained originals, guarded publication/rollback, then health checks and restored metadata. Local implementation and real disposable lease/mapping tests are next. This is a static proposal, not a tested package or Pi readiness. No Pi action occurred. Owner continuation permits installation preparation beyond prior2/2; all counters remain recorded.


## 2026-12-06T20:57:45.438486Z — Owner continuation approved

Owner explicitly directed continued work until the current two-file HTTP update can be installed in one coordinated operation, overriding the prior package2/2 stop for this installation only. Earlier counters remain recorded. Source is merged and independently accepted; no installation has run. One targeted fixed read-only architecture reassessment is selecting the smallest robust file-publication/exclusion route. R1 remains rejected, R2 produced evidence only; no unsafe package is being executed. USB/network/credentials unchanged.


## 2026-12-06T20:48:26.092793Z — Installation preparation stopped

Cooperative HTTP source is merged in PR #4, but NOT installed. Package preparation2/2 stopped without a safe executable candidate: concurrent file/directory mutation cannot be excluded under the current narrow installation scope. R1 remains rejected by independent review. Eight focused reproductions/counterexamples and four retained checks passed; these reproduce limitations, not a corrected installer. No Pi/transport action occurred. Final package review2/2 remains unconsumed, and execution attempts are0. Existing owner installation approval and all prior source/review budgets are preserved; no automatic third package attempt.

Earlier dated readiness/correction entries below are historical.


## 2026-12-06T20:44:36.179975Z — Installation helper review blocked

PR #4 is merged. Installation package R1 was BLOCKED by independent review: a filesystem race can redirect a privileged write or accept a different file descriptor after validation. No Pi/transport action occurred. Final package correction2/2 is preparing; application source remains accepted and unchanged. Reviewer35passes/eight read-only fixture errors and two finding probes remain separate from package worker43passes. Package review1/2 consumed; no old source/review budget reset or automatic third package attempt.

Earlier dated package-readiness records below are historical.


## 2026-12-06T20:38:41.728801Z — HTTP installation package ready

Private R1 package prepared using existing transport/backup/rollback,43 synthetic tests passed. Two source targets only; fixed package review1/2 pending under retained install approval. No Pi/transport, source edits or budget reset. Runtime preimages/readiness unknown.


## 2026-12-06T20:33:01.889263Z — HTTP merged; installation preparing

Owner explicitly approved merge and installation. PR #4 merged normally at2026-12-06T20:31:25Z as 4de75fc3fae1d213ab7f8f92969afa8834358267. The accepted cooperative HTTP source is on main; Pi installation has NOT occurred. Minimal private installation package preparation1/2 is underway, followed by separate fixed review and owner TTY authentication. No application correction or old-budget reset; implementation1/1 and review1/1 remain consumed. Prior87 worker passes/one skip and independent46 passes/41blocked methods/57 environment errors/one skip plus29 memory scenarios retain their exact source scope. CodeRabbit skipped draft; no fresh bot approval, Pullfrog not invoked. No Pi action in this merge/reporting step.

Earlier dated records below are historical.


## 2026-12-06T20:27:26.518655Z — Cooperative HTTP independent acceptance and draft PR #4

The cooperative HTTP candidate is independently accepted and published in draft PR #4 to main. Source commit b5296601053fa7821b2b6d3b12e80a12e493f4bd has exact reviewed tree 86d2a4977201c8f2d725ac91f0a11d79f84d61f8. Implementation: 87 passed/one root-only skip. Independent review: 46 passed, 41 methods blocked by temporary-directory restrictions (57 environment-error records), one root-only skip; 29 supplemental memory scenarios passed. No blocking findings. CodeRabbit skipped the draft; Pullfrog was not invoked. This candidate is NOT merged or Pi-installed. The 600-second budget is cooperative, with documented overrun exclusions and no hard temporary-output disk quota. Connected/writable USB residual consistency risk remains accepted. Implementation1/1 and review1/1 consumed; prior HTTP2/2 retained. [Draft PR #4](https://github.com/rtariq2015/cloudstick-direct/pull/4).

Earlier dated entries below retain their original scope. No application tests were rerun for this factual reporting update.


## 2026-12-06T20:10:07Z — Cooperative HTTP local candidate

Owner-approved CD-HTTP-COOPERATIVE-ALTERNATIVE-20261206-R1 implementation1/1 produced a staged local candidate on `rtariq2015/http-cooperative-deadline`, clean base`562736808516fb6ee52df96af9d6d26372564211`. Worker validation:87 passed/one root-only skip. Fixed independent review0/1 pending; candidate NOT accepted, published or deployed. Old full-HTTP2/2 remains exhausted; no automatic second implementation or review-fix cycle. No Pi access/change, fresh bot review, merge or hardware acceptance.

Shared admission budget covers public parsing/auth/handlers/transfers with bounded traversal, credential/status/command processing and output. Local controls and path/change/CRC guards retained. [Validation and disclosed corrections](TESTING.md); original/deployed provenance remains unchanged. Earlier dated records below are historical.

## 2026-12-06T19:54:42.281818Z — USB disposition and bounded HTTP alternative proposed

One fixed read-only architecture assessment of source7b3079d completed at 2026-12-06T19:50:26.235396Z, actual gpt-6-astra/high, exit0. No code edits, tests, source execution, Pi or network actions. It proposes a cooperative 600-second public-request budget with bounded authentication/traversal/status/output and ordinary cleanup; no asynchronous alarm or exact wall-clock guarantee. Proposal CD-HTTP-COOPERATIVE-ALTERNATIVE-20261206-R1 requests ONE local implementation and ONE fixed review, preserving old HTTP2/2 exhaustion; gate gate_2077d32aaa08 pending. USB connected/writable normal operation and previously accepted residual risk remain, with installed change guards and no claimed snapshot guarantee. Installer work follows this disposition; no automatic redesign, repeated audit or Pi action.

## 2026-12-06T19:16:00.905458Z — Audit fixes installed and verified

Both audit fixes are merged and installed on the working Pi. Separate read-only verification at 2026-12-06T19:14:28.276619Z matched all four installed hashes to the validated success receipt; website/coordinator syntax and both dependency pin mappings passed. Website active/running with expected unauthenticated HEAD 401 and authentication challenge. Private website configuration and restore-pin formatting were preserved by anchored transformations; protected originals were backed up before replacement. Only the website service restarted. No USB/image/mount/network/authentication changes or backup/restoration operation. No new authenticated download, fault injection or full hardware qualification.

Worker/reviewer results remain separate: A-02 worker41 passes; A-01 worker38 passes/one root skip; R3 launcher worker36 passes and independent28 passes/eight read-only fixture errors. Earlier failed package reviews and consumed attempts remain historical; owner explicitly approved one cleanup exception and one replacement authentication attempt. No additional application tests were rerun for this factual report.

Earlier dated pending/draft/blocked/not-installed statements below are historical records.

## 2026-12-06T18:36:26.698340Z — Merge complete; Pi installation blocked

PR #3 merged normally at 2026-12-06T18:16:23Z as 76e7e77bd4502b253eaae29f827b739ec8ae663c under explicit owner approval for both merge and installation. A-01/A-02 source fixes are complete on main, not installed. Installation package R2 final review is **BLOCKED (High)**: local runner cleanup can leave a transport descendant alive after its parent exits. Independent fake-child reproduction confirmed it; no real transport ran. Worker 34 offline passes remain separate from reviewer 28 passes/six read-only fixture errors and five supplemental passes. Preparation **2/2** and review **2/2** are exhausted, live invocation **0**. Native gate gate_7fa76e73132c asks for one bounded local cleanup repair/regression and one fixed review; all counters and existing installation approval remain. No Pi change or automatic third attempt.

Earlier dated candidate and draft-PR descriptions below are historical snapshots.

## 2026-12-06T18:12:13.246724Z — Both new audit source fixes accepted in draft PR #3

A-01 is independently accepted for source publication in [draft PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3), alongside accepted A-02. A-01 source commit 131a652c430294f4368443f55a10b83e918ec857 has exact reviewed tree 2bf9a73d9ba2bb36e5325da618a66f67d415a81a. Worker results: **38 passed, one root-only skip**; independent results: **nine test methods and 16 supplemental full-coordinator memory scenarios passed**, plus payload/status/diff verification. The worker's initial fixture-permission and stale-checksum failures, and the reviewer's corrected audit-script/tool limitations, remain disclosed separately. Neither correction is merged or Pi-installed. Each uses implementation 1/2 and review 1/2; old exhausted budgets remain unchanged.

## A-01 local candidate — 2026-12-06T18:04:34.699107Z

A-01 local candidate rejects redirects in coordinator/provisioner and deterministically closes HTTPError responses. Four focused methods cover 20 redirect cases, direct statuses, network errors and retained error cleanup. Original run: 4 methods, 26 subtest failures; candidate bounded suite: **38 passed, one root-only skip, zero final failures/errors**, plus installer verification PASS. Initial backup fixture run under inherited umask0002 had 3 failures/2 errors; documented invocation-local umask077 rerun passed all8. Initial provenance stale candidate hash failed, then passed after authorized hash-only maintenance. Candidate only; separate independent acceptance pending. A-02 source3a75fe9/exact tree1b2efa6d and tests unchanged, accepted in draft PR3. Historical135/1skip and A02 41pass are separate evidence. Original board14closed/2open unchanged. No Pi access/change, commit, push, deployment or merge; CodeRabbit PR3 skipped draft, Pullfrog not invoked, no new bot approval. Base181a420; implementation1/2, review0/2; prior counters retained, whole-request HTTP2/2 exhausted.

Next: coordinator obtains independent review of the staged tree, then handles authorized publication to the same draft PR #3 after acceptance.

## 2026-12-06T17:25:32.067675Z — A-02 independent review accepted; draft PR #3

A-02 is accepted for scoped source publication in [draft PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3). Source commit 3a75fe9810623345ad12d325fe9576d9bec89307 contains exact reviewed tree 1b2efa6d7b0d55d6b4730cfa0e4c1b5cf855211b. Worker validation: **41 passed, zero skips/failures/errors**. Fixed independent review accepted with no scoped findings: **15 existing methods and nine memory scenarios passed**, three original failures reproduced; five ZIP methods were blocked before assertions by six temporary-directory environment errors. These results are separate. Historical 135 passed/one skip remains attributed to its earlier source. Implementation 1/2, review 1/2. No Pi access/change, deployment, hardware acceptance or merge. A-01 and original limitations/budgets remain unchanged.

## A-02 local candidate — 2026-12-06T17:18:48.411860Z

Implementation 1/2 is complete locally on branch `rtariq2015/zip-response-boundary`, based on `5d26c991cde5f27b27c801769d078bcabd7211dd`. Response-start state now precedes any ZIP response emission. Original synthetic reproduction attempted a second 503 after partial headers; candidate focused tests: **41 passed, 0 skipped, 0 failures/errors**, plus payload verification PASS. Historical 135 passed/1 root-only skip remains attributed to its earlier source. Separate independent review is pending (0/2); historical CodeRabbit/Pullfrog are not candidate approval. A-02 remains open until acceptance; candidate is not Pi-installed. A-01 deferred, original two limitations and exhausted whole-request HTTP 2/2 unchanged. No Pi access/change, deployment or merge.

Next: coordinator obtains separate independent review and handles scoped publication; worker delivers staged changes only.


## Consolidated source and evidence review — 2026-12-06T17:07:48.795367Z

Consolidated review at source 2cd6373: 49 selected payload files read, 135 local tests passed/1 root-only skip/zero failures or errors, 23 commands. Fresh unprivileged Pi evidence: 43 stable hashes accounted for/6 known protected paths skipped, 13 selected units nonfailed. All application payloads and earlier accepted fixes remain unchanged. Historical disposable recovery/reconstruction/rollback/service/timer/rehearsal and one-time expansion results are preserved by version. Original 16-issue board: 14 closed, 2 open; two additional static application findings await a bounded decision. Reporting merge wording is corrected in this documentation pass. No application/Pi change, install, root access, hardware test or retry reset.

Supplemental permission/dependency metadata confirmed probe0700/status0600 owned by websiteaccount and expected administrative FAT tools present; mcopy/mdir absent. Historical evidence and older test/review records preserved in structured history and dated sections. Current pages now distinguish done, physical history, local simulations, gaps and focus. No new application/Pi/hardware work.

## Correction: disposable backup/restoration was already tested — 2026-12-06T16:33:42.370482Z

The December 2 [StorageV0.3.1 checkpoint](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7355385156) already records a physical disposable-image backup/restoration PASS on the Pi:5files verified, byte-identical restoration, incomplete candidate blocked, original unchanged and workspace cleaned, without live-image/service modifications. The owner correctly identified this completed work. The previous generic recommendation to run a disposable backup/recovery demonstration was too broad and should not be read as a new task to repeat that lab. This is historical owner-reported physical evidence; current full-size workflow/version qualification remains a separate, specifically scoped question. Immediate next proposal: GitHub presentation cleanup. No test, Pi operation or application change occurred.

## GitHub presentation review and next recommendation — 2026-12-06T16:23:19.491717Z

Reviewed rendered main README/repository layout, links, About metadata, current PR/release list and openIssue1. README is legible and screenshots/diagram help, but dense audit status/testcounts/repeated qualifications dominate the front page. About description/topics are empty; no license is selected (owner decision). Source entry points under installer/payload need a clearer guide. One openIssue1 is an older StorageManager development journal with dated owner-reported physical checkpoints; reconcile remaining followups before repeating any completed work. Recommended first cosmetic cleanup: concise product introduction, screenshot, normal workflow, short honest status, focused documentation links; keep detailed evidence in docs. Next functional proposal: qualify existing backup/recovery using synthetic/disposable test storage, preserving live USB, after checking historical coverage. No source/Pi/settings/license changes or new tests/review runs; recommendations grant no execution scope.

## Provisional baseline accepted and merged — 2026-12-06T16:03:36.907218Z

The owner accepted the provisional source baseline with documented limitations and approved merging PR2. GitHub confirms merged commit3a3de898bb0e833a4635b32f47b51fab8bb66bd4 at2026-12-06T16:02:06Z; accepted head8cd1a598, normal merge preserves history. Main now contains the source, README and status. Main14closed/twoopen and separate qualification/capability gaps remain. No current-head checks at precheck; scoped local/independent evidence and historical bot-review limits retained. No Pi action, branch deletion, forcepush, protectionbypass, release or retryreset. This is owner acceptance of a provisional source baseline, not full production/hardware qualification.

Next: Use main and this status as the accepted provisional baseline. Await the owner's next bounded maintenance/development request; no automatic further changes or hardware operations.

## Provisional baseline acceptance summary prepared — 2026-12-06T15:26:02.151688Z

The approved source corrections and two partial safeguards are complete. [The baseline acceptance summary](BASELINE.md#decision-ready-for-the-owner) proposes a provisional source baseline with14main findings closed and2open, plus separate capability/hardware qualification gaps. Recent36selected local passes, scoped independent acceptance and normal individual/ZIP checks retain their exact limits; no fresh whole-suite or current-head bot approval claimed. Summary preparation changes documentation only; no Pi action, merge or release.

Next: Owner reviews BASELINE.md acceptance summary and explicitly decides provisional-baseline acceptance. Merge requires a separate explicit instruction; no more automatic source or hardware work.

## Normal individual and ZIP downloads verified — 2026-12-06T15:16:28.449595Z

Owner-authorized normal website check passed. The existing signed-in browser reloaded and Files/Diagnostics navigation worked without horizontal overflow at the tested desktop viewport. One individual PDF download completed with byte count matching its listing and expected PDF start/end markers. One-file ZIP completed, passed its CRC read, and contained bytes identical to the individual download. Both downloaded local test copies were removed. File names, contents and hashes are not published. No source/config/service/USB/network/auth changes or induced writes; ordinary bulk ZIP temporary staging only. The host did not expose mounted media for synthetic-fixture creation, so no host fixture was written or USB state changed. No original-host byte comparison, PDF semantic rendering, concurrent-write/interruption test or full hardware acceptance. Main14closed2open; installed mitigation reduces risk, no snapshot guarantee. Historical bot reviews retain original SHA scope; PR2 remains provisional, draft and unmerged.

Next: Owner reviews provisional PR2 for baseline disposition with documented remaining limitations. No further automatic code changes, repeat test loops, concurrent-write tests, USB state changes, backup/restoration or merge.

## Post-update browser check; test-file identification pending — 2026-12-06T15:06:33.055741Z

The owner-requested post-update browser check confirms the existing signed-in website reloads without a visible error banner. Files and Diagnostics navigation select the correct visible section; no horizontal overflow at the current desktop viewport. No actual file opening/download, diagnostic-suite execution, maintenance or device mutation. Actual download verification remains pending the owner's identification of one existing synthetic/non-sensitive test file; no arbitrary USB data selected. No current-head bot review, hardware acceptance or merge. Existing automated and independent results retain their prior scope.

Next: Owner identifies one existing synthetic or clearly non-sensitive test filename. Coordinator then performs the bounded normal download check; do not use arbitrary USB contents or create test data on the Pi without approval.

## Observed-change safeguards installed and verified — 2026-12-06T15:00:12.957896Z

Accepted source commitdd17fb4 is installed. Separate read-only verification at 2026-12-06T14:53:13.373751+00:00 confirms exact expected source SHA25682a10da761ae485d529cc70141f1b3223bced223f878c099fbf8d33e1ca88a6f, syntax, active/running website and expected unauthenticated HEAD401/authentication challenge. Deployment terminal exited0; retained output unavailable, mutation not replayed, protected backup not directly rechecked. USB remains connected/writable; no extra image/engine, gadget/refresh/network/auth changes. Individual downloads use one100ms selected-file sample and bounded read/change checks; finalchunk withheld on detectedfailure. Bulk keeps existingchecks and gives503 on detectedchange; no bulk quietwindow. Worker36tests passed; independent22methods+30memoryscenarios passed, 4 originalcases reproduced, 14 methodsblocked/28sandboxerrors. No actual USB-file download/live write/timing/hardware test. This reduces risk but gives no hostbusy/completion/snapshot guarantee. Main14closed2open; historicalbots not freshapproval; PR2draft/provisional/unmerged.

Next: Owner reviews completed safeguards and provisional draftPR2. Normal USB stays connected/writable; observe normal use without deliberately changing storage/services or inducing failures. Further implementation, hardware tests and merge need separate bounded decisions.

## Download safeguards accepted; installation awaiting authentication — 2026-12-06T14:51:25.525536Z

Observed-change safeguards passed fixed independent review and are published asdd17fb4 (exacttree1b008c63). Worker36tests passed; independently22methods+30memoryscenarios passed, 4 originalcases reproduced;14methodsblocked by unavailable temporary fixtures/28 environment-error records. Pi installation awaits private sudo authentication in the existing terminal; no deployment success claimed. USB stays connected/writable; no extra image, engine or hostwrite pause. Single files get one100ms observation plus bounded transfer checks; bulk reuses existing checks with retry503. Main14closed2open; no fullsnapshot/wholeHTTP/hardware/merge acceptance or freshbotreview.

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

## Wi-Fi profile eligibility candidate — 2026-12-06T11:12:30.469139Z

Selector now admits exactly one enabled Wi-Fi profile per SSID, matching the existing controller. Four synthetic main() tests pass; original fails both ambiguity cases (2 fail/2 pass). Every subprocess query is intercepted and unexpected commands raise; current observation, strongest AP/ranking, disabled/non-WiFi filtering and escaped SSIDs remain covered. Provenance1, installer verify and status checks pass. Only selector candidate manifest/inventory hashes change; original/deployed records and installed six fixes remain intact. Six installed/ten open until selector deployment; independent review pending. Attempt1/2, prior budgets retained. No Pi access/change, real nmcli/network, switching, backup/restore or hardware qualification. Last verified local SHA01ea71ae0f247b78cc9d139b71e81bbfaad278b2; no publication/current-head external review claimed.

Next: coordinator independently reviews the staged tree, then handles authorized safe source-only update.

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


## 2026-12-06T02:49:43Z — Recovery HTTP candidate accepted

Fix 47dc20f3ef147dfdf3e3ce7a1227a03f5ba2c690 accepted by one independent fixed review, exact tree 6d367b471db8d293d375354f65c20116947f15f0, no scoped blockers. Selected27tests pass (focused4,baseline8,provenance1,backup8,restore6); verifier/integrity/status/diff checks pass. Original18failures+oneharnesserror is not19applicationbugs. Strict401/200 verification rejects wrong responses/redirects/timeouts and leaves safety/journal gates unchanged. Candidate only;no Pi/recoveryactivation/merge/deployment. No broader audit or fix cycle.

## 2026-12-06T02:41:41Z — Bounded legacy recovery HTTP candidate

Local Stage09 requires exactly 8091/401 and 8092/200, closes HTTPError responses and refuses redirects. Focused 4 tests (21 endpoint/transport subcases plus journal-failure test), baseline 8, provenance 1, backup 8, restore 6: 27 passed; installer verify PASS. Original focused run: 18 failures/1 error across 4 methods, valid401 rejected and error responses unclosed; missing-handler assertion caused the error. Initial pin refresh used wrong file_backup variant; verifier caught it, corrected to release-local mapping and dependent checks rerun. No live/privileged tests. Original export/deployed hashes and website fix unchanged. Attempt 1/2; independent review/publication pending with coordinator. Candidate NOT deployed; no hardware acceptance. Next: coordinator obtains fixed read-only review, then publishes only after acceptance.

## 2026-12-06T02:32:30Z — Download fix accepted; candidate only

Fix commit 083be6dd49db121a75d27b13b67a564774f33c51 (tree e3e68371a689e07b9de6fefb5cccc0ba97a6a320) passed the focused regression and independent fixed review with no blockers. Source preparation precedes headers; failed header/stream writes abort without appending another response. Baseline8 tests including8download subcases and provenance1 passed; verifier passed. Original regression reproduced3failures/1error. Final review/status receipt is factual reporting after the accepted code tree; no repeated review or full-suite/hardware claim. No Pi access/change, merge or deployment. Stop the single approved fix after draft publication.

## 2026-12-06T02:25:35Z — Local individual-download integrity candidate

Prepared source stream before headers; header/stream errors abort instead of sending a second HTTP response. Focused original regression failed (3 failures, 1 error); candidate baseline 8 and provenance 1 tests pass, payload verifier passes. Updated candidate hash only; original/deployed hashes preserved. NOT deployed; independent review and coordinator publication pending. No Pi access, commit or push.

## 2026-12-06T02:06:52Z — Final source-evidence review accepted; owner boundary

Fixed independent consultation accepted tree 7b02d25c0b5ee1cbd2c8835d54e3ea0467801e1b (commit 388746c2b87ae64dbf8fc73e27c826c6e864a680), with no publication blockers. All 49 inventoried originals reconciled across dated43+6collections; new6equalcandidate;5rollbackreferences. No payload/installer/testlogic/pins change. One existing provenance test and verifier/mapping/privacy/report checks pass; original35pass1skip, operational17/17 and utility12fixtures remain distinct. Current bounded recovery/reconciliation is complete. Final factual review receipt accompanies the authorized same-PR publication; no further read, code audit, fix loop, merge or hardware claim. Overall baseline remains provisional for documented historical/helper/inherited limitations.

## 2026-12-06T01:54:58Z — Six protected files recovered; inventoried source gap closed

The owner approved R1. One administrator read at 2026-12-06T01:47:22.858787Z
recovered six files (27,200 bytes), all equal to their selected original exports
and public candidate. The earlier 43 plus these six provide 49 inventoried hash
matches across dated collections: zero unreadable paths and five rollback references.
Payload, installer/test logic, manifests and pins are unchanged. Raw bytes remain
private. Normal SSH/sudo audit records may occur; no application, configuration,
permission, service, network or image state was changed. Ordinary collection remains
2/2; R1 is consumed. Focused evidence review/publication follows within existing
approval, without a full code-audit reset or hardware/merge claim. Entries below are
historical snapshots at their stated times.

## Protected-source acquisition decision — 2026-12-06T01:44:45Z

The owner requested the remaining six files. [Exact bounded R1 package summary](PROTECTED-SOURCE-ACQUISITION.md): one administrator read of six fixed source paths,private output,no live changes,no automaticretry;12 local synthetic safety tests pass. No Pi connection or sudo executed. Ordinary collection remains2/2; no reset. The concrete private command/program hashes are ready. **Next: owner approves that specific administrator-read exception**, then continue existing local reconciliation/review/sanitized draftPR2 publication automatically. Known findings,hardware limits and owner merge boundary remain.

## Final advisory comparison — 2026-12-06T01:33:49Z

ChatGPT reviewed three attached screenshots and agreed with the bounded approach. [Supplemental Pullfrog review](https://github.com/rtariq2015/cloudstick-direct/pull/2#pullrequestreview-6207467418) of exact `b1bafa4` found no blocking report issues and one timestamp-label correction, now applied. Pullfrog had no image input; coordinator and ChatGPT supplied visual assessment. Its public-handler paraphrase is qualified against source in the [combined report and proposed plan](EXTERNAL-WEBSITE-REVIEW.md). No app/Pi changes, further review runs, implementation, merge or budget reset. Six source gaps and prior code findings remain; owner reviews the proposed next scope.

## 2026-12-06T01:22:31Z — Bounded external website observation

Owner signed into the existing Orca website session. Safely viewed navigation and non-file pages, read one health/storage response, and ran the existing17-check operational suite once:17/17 reported passing. Captured privacy-reviewed desktop/mobile views; mobile storage/menu fit390×844. Published inventory displayed zero backups and disabled restoration; no integrity/recovery qualification inferred.

Prepared [external review evidence and W1–W7 proposals](EXTERNAL-WEBSITE-REVIEW.md). One sanitized ChatGPT advisory exchange agreed with provisional status and bounded observation; visual-packet comparison and owner-requested supplemental Pullfrog analysis are completed in the final entry above. No application/Pi configuration change, maintenance, file download, new service, paid API, merge, hardware acceptance or attempt reset. Baseline six-source gap remains; prior35pass/1skip retained, not rerun.

Updated: **2026-12-05T22:54:30Z (UTC)**. Current milestone: **0**, provisional baseline.
Verified project head at preparation: `e6d37cc61cd3953b0a9a5326ebe24323dde22c22`;
[draft PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) remains open.
See [current status](PROJECT-STATUS.md#latest-project-update-for-chatgpt) for all
shared task/test/reviewer/Pi/approval fields and [next action](NEXT-STEPS.md).
This records completed work, not a new roadmap or future authorization.

## 2026-12-05T22:47:42Z — Unified reporting and diagnostics assessment

- Extended the same reporting task, without restarting tasks or attempt budgets.
- Added public schema-versioned PROJECT-STATUS.json, with separate development and
  operational-health sections. Current device health remains unknown; prior snapshot
  time is explicit and historical measurements remain historical/null when unknown.
- Added a standard-library local renderer/checker so the marked ChatGPT Markdown
  summary stays synchronized with JSON, with no network/device/GitHub API access.
- Documented contributor responsibilities, approval boundaries and existing health,
  diagnostic/storage/probe sources. Identified sensitive free-form fields, mount
  dependency, freshness, resource, backup-integrity and installed-version limits.
- Live website/diagnostic integration is only evaluated/proposed; no collector,
  server, service, subscription, credential exchange or Pi/website change added.

## 2026-12-05T22:42:19Z — Persistent reporting established

- Added the concise “Latest Project Update for ChatGPT” at the start of current status.
- Added this chronological changelog and NEXT-STEPS; reused the existing known-issues,
  roadmap, review and deployed-provenance records.
- Persisted coordinator/session workflow rules: meaningful events update public status
  on the authorized branch/PR, with privacy/evidence/link checks and batched commits.
- No Pi/application change, service, scheduler, paid integration or review cycle added.
- Earlier tasks, review findings, approval gates and attempt budgets remain unchanged.
- Report-preparation SHA is explicit; publication SHA is recorded through PR/history
  rather than a self-referencing follow-up commit.

## 2026-12-05T22:08:26Z — Deployed evidence published (`e6d37cc`)

- Published separately reviewed documentation/inventory update to existing draft PR #2.
- Read-only recovery confirmed 43 current original-source hashes, including Final Update
  website/Guardian, and recovered five rollback references privately; six files inaccessible.
- Added 54-path deployed inventory and runtime-versus-installer/configuration distinctions.
- Payload/installer logic/pins/tests/workflow unchanged. Payload verifier and provenance
  regression passed; original 35-pass/1-skip suite retained, not presented as a fresh rerun.
- No Pi modification. Evidence tree `d21812734106eb64fc342f69cdc1118dd416fb3b` accepted
  by final fixed read-only reviewer at 2026-12-05T22:07:24Z after one stale-status correction.

## 2026-12-05T21:41:35Z — Pullfrog review and comparison completed

- Pullfrog submitted COMMENTED review of `a4ff665`; workflow succeeded, approval check
  failed for outstanding feedback. Reported reproducing 35 passes and one privileged skip.
- Coordinator compared overlaps/severity/new claims with CodeRabbit and fixed review.
  Qualified lock-contention and clock-publication claims; no proposed fix executed.
- Review completion is not code approval, deployment or hardware qualification.
- The review timestamp above is the public submission time; later comparison completion
  did not create a source commit. No Pi change or duplicate external review run.

## 2026-12-05T21:09:14Z — CodeRabbit review completed

- COMMENTED review on `a4ff665`: 8 Major, 21 Minor and one nitpick.
- Successful review-run check did not resolve findings or constitute code approval.
- Source remained unchanged; feedback retained for bounded evidence-based disposition.

## 2026-12-05T20:51:09Z — Sanitized baseline committed (`a4ff665`)

- Recovered existing source/installer without a rebuild; inventoried 203 exported
  regular files and selected 49 payload members; retained raw/private material outside Git.
- Generalized endpoint/shared-folder configuration, reconciled probe-directory ownership,
  regenerated manifests/first-party pins and supplied architecture/security/recovery docs.
- Reproduced accessible simulations: 35 passes, one privileged installer fixture skipped.
- Fixed reviewer requested original-member timestamp and capability-warning corrections;
  final review accepted tree `a78d2ade8aa1d685171019f45e90f3bcbdcfc132` at 20:49:20Z
  for a sanitized provisional public draft, not full acceptance.
- Ordinary push and draft PR #2 followed. Git history and existing workflow preserved;
  no force push, merge, release, active-image operation or Pi modification.

Historical owner physical tests and measurements predate this reporting record and
remain labeled historical in [PROJECT-STATUS.md](PROJECT-STATUS.md). They are not
newly executed tests. Missing source/evidence is retained as unknown.


## Legacy shared-operation guard candidate — 2026-12-06T12:28:37.174503Z

Legacy shared-operation guard candidate (attempt 1/2): Stage09 prepare/recover now reuse protected coordinator operation_lock and require_idle, reject foreign unfinished/unknown journals and private backup mounts, and hold shared lock through internal restoration/final verification. Six focused synthetic tests pass, plus HTTP4/backup8/restore6/baseline8/provenance1/installer7; 40 passed, one root-only installer skip. Payload verifier passes. Candidate only; separate independent review pending. No Pi access/change, activation, hardware acceptance, commit or push. Main16 remains11 installed source fixes +1 local installer fix +4 open pending acceptance.

Next: coordinator obtains separate fixed independent review of the staged tree; publication/live changes remain outside this worker task.


## HTTP deadline safety assessment — 2026-12-06T13:14:17.620083+00:00

Attempt1/2 stopped without application edits. The actual public wrapper accepted a modeled320-second request with10-second progress gaps; this is synthetic control flow, not a real socket timing result. Injecting a BaseException at the existing root ownership handoff registers the same FD for two closes. Other acquisition/cleanup windows need cancellation-safe design before an asynchronous alarm is suitable. No candidate, deployment, new bot review or hardware acceptance. Main16 remains13 installed source fixes +1 local installer +2 open. Baseline8/diagnostics3/provenance1 pass; payload verifier/status/diff pass. Verified base4f58209757d501304927409f6dc2350224dc8820, existing PR2 branch; no remote recheck. No Pi access/change in this task.

Next: coordinator reassesses the smallest cancellation-safe ownership change before attempt2/2; no naive alarm wrapper publication.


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

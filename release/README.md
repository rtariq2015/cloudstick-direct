# CloudStick Direct build inventory

**For installation, use [Downloads](../README.md#downloads) and the [illustrated guide](../docs/CloudStick-Guide.pdf).** This page is for maintainers. The versioned installation and test records below describe individual runs, some of which predate the public release.

| Channel | Contents | Status |
| --- | --- | --- |
| [Existing cards, revision 10](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10) | Compatible dev18 to dev19 Pi update and recovery, Linux Link dev20.2 | Published. The installed dev20.6 updater verified the release on one existing Pi. |
| New installation | Zero 2 W image with dev19 and updater dev20.6, Linux Link dev20.10 | For review. A new card still needs physical qualification. |
| [Laptop release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-link-20.11) | Linux Link dev20.11 | Adds [Update Link](../docs/UPDATING.md#update-link). A local upgrade with administrator approval passed. A live upgrade from the new button needs a later build. |

[Release checklist](CHECKLIST.md) · [Package hashes](SHA256SUMS) · [One set of inputs](#one-set-of-inputs) · [Build locally](#rebuild-for-verification)

## Publishing a future Link build

Keep the existing Pi update channel intact. For a laptop-only release, use an immutable stable release tagged `cloudstick-link-<version>` with a numeric start, a lightweight commit tag and one matching `CloudStick-Link-<version>_all.deb`. Keep the Pi release marked as latest. The desktop can also read Link from a `cloudstick-r<number>` or `cloudstick-setup-<version>` release. Use the package version or its final `dev` suffix on the asset. Never reuse a package version for different files.

The laptop looks at the first 50 public releases, skips drafts and prereleases, and picks the most recently published matching release. It checks GitHub’s signed release record, repository and owner, commit, asset and package identity before offering an upgrade. An expired certificate or unverifiable release stops the check. The [package policy](../device/cloudstick-os/laptop/link_upgrade.py) limits the upgrade to Link files and prevents installing extra dependencies. Changes outside that policy require a separately reviewed installation.

Test a newer package on a disposable Linux installation before publishing, including approval, cancellation, interruption, a saved pairing and reopening Link. Keep the previous installer for recovery. The laptop installer does not automatically roll back an interrupted installation.

## Local USB permission

The optional **cloudstick-link-eject** package is built privately for one laptop login, Pi pairing and tested drive. Version 1.1 includes the read-only drive check used for automatic mounting on reconnect. Keep it outside release archives and source control. The public app alone grants no additional USB permissions. See [remote eject](../docs/START-HERE.md#eject-from-a-remote-desktop).

## What can I download?

The [main page](../README.md#downloads) lists the supported downloads. Keep a setup-only release separate from the latest signed Pi update. Use a fixed setup tag with **Set as the latest release** cleared. Verify that the updater still resolves the current signed plan before announcing the setup links. Never change the asset names in an active update.

## First startup on a new card

**For a clean card only.** Keep the working card intact. Follow [physical test preparation](CHECKLIST.md#physical-test-preparation).

The qualified build creates a `first-boot/` directory alongside `packages/`. This directory is for assembling an unconfigured test image. Keep it off running systems. A user installing the resulting image has no separate Pi updater package to locate.

1. Start with the clean Zero 2 W base. Retain its three pinned font and browser packages, first-start service and service registration. Use the verified card kit from the matching desktop package. Remove the superseded staged desktop file from the disposable image.
2. Include the entire `first-boot/` tree at the root of the new image. Use root ownership, directory mode 0755 and file mode 0644. Check the desktop packages in `/opt/cloudstick-image` against `/usr/share/cloudstick-image.sha256` and the staged updater in `/usr/share/cloudstick-first-update` against `/usr/share/cloudstick-first-update.sha256`. The reviewed GitHub authority is part of the updater.
3. First startup installs the desktop and registers the completion watcher. After storage setup and restart, the watcher waits for the card, installs the updater and registers recovery. It checks the installed files and the GitHub authority. If newly registered services are still waiting for discovery, the package remains staged for one more normal boot. A second failed check stops setup for inspection.
4. Confirm both recovery services are enabled and the timer is disabled after a restart. Keep a fresh card’s original setup record. Never create an upgrade record to make an older release fit.

[Fresh installation tests](../device/cloudstick-os/image/virtual-pi/README.md#fresh-installation-with-the-pi-updater) · [Preparation for release](CHECKLIST.md)

## Results on one existing Pi

On 30 December 2026, the supervised **revision 9** installation kept the card in place and updated the dev18 apps to dev19. The laptop used Link dev20.2. The Pi used updater dev20.4. The drive was safely ejected and the cable stayed plugged in. The [backup and website check](../docs/KNOWN-ISSUES.md#revision-9-backup-and-website) used five files in five folders. Both download paths matched all five originals. The backup queue emptied and Guardian passed. This was a private update and did not test public signing or a fresh card.

### Earlier test

On 29 December 2026, the supervised dev18 update with both dev18.1 tools passed after safe eject with the data cable still attached. A separate Filen test matched five downloaded samples. After a supervised restart, the USB drive returned and five signed-in website downloads matched their originals. These were separate sample sets. The existing card was preserved. Fresh installation from a new public image remains unverified. [Dated evidence](../docs/PROJECT-STATUS.json).

## Update with the cable connected

The [dev18.1 tools](../docs/UPDATING.md#update-without-unplugging-usb) keep the dev18 app file and recovery pair. Eject **CLOUDSTICK** on the computer using the drive, then wait for backups to finish. A loaded drive, sleeping USB connection or missing backup confirmation blocks the installation. Scheduled updates still require disconnection.

**Offline ARM64 test on 29 December 2026.** Source `66121b082fd7d44dc43b41598e3c9ea7d8a586fa`. On the same virtual card, Link first got a waiting result while the drive was loaded. Ejecting without a completed scan also failed the check. The test then supplied the backup confirmation and verified that the monitor could not reload the drive during the transition.

| Test | Result |
| --- | --- |
| First signed trial | After a deliberate failure, the updater restored dev16. The drive returned and blocked another installation until the next eject. |
| Second signed trial | The updater installed the dev18 apps, website and Guardian. Link confirmed the result without resending the file. |
| Restart | The saved result, 576 package files and 254 card files matched. Checks found the same test drive contents, saved pairing, queue and partition layout. |

The [virtual test procedure](../device/cloudstick-os/image/virtual-pi/README.md#private-updates-with-usb-connected-in-dev181) uses a simulated USB controller, an offline backup workload and simulated laptop approval. That virtual test excluded real USB and cloud access. The separate hardware results above cover one existing installation. [Detailed report](../docs/PROJECT-STATUS.md).

## dev18 virtual update

**Tested on 29 December 2026.** Source `235c64ee9d813f449e6c29afbd68aca023f47ba7`. These tests used temporary signatures inside an offline ARM64 virtual Pi. The five local packages matched a clean rebuild from that source. The website and Guardian matched the programs in the fresh14 installer.

| Check | Result |
| --- | --- |
| Interruption before installation | The test stopped the updater just before the Pi could load the temporary service settings. Recovery cleared them on the same boot. The existing backup process stayed running. |
| Failed signed update | The test deliberately rejected revision 6 after both programs had changed and the website requested a password. Recovery restored the dev16 apps, website, Guardian and original setup record. |
| Interruption during recovery | The test stopped cleanup just before the Pi could reload its service settings. Recovery finished on the same boot. The website, Guardian timer and backup worker came back. |
| Successful signed update | Revision 7 installed on the same virtual card. Checks compared 576 package files and 254 card files. The website address, login settings, shared folder, test files, two queued backup versions and earlier recovery copy were preserved. |
| Reboot | The new files and receipt still matched. The test started services under lab control, checked the saved login and reopened the queue. Guardian recognized the local password prompt. Simulated responses covered a timeout, a busy website, an unavailable site and a missing password challenge. |

Link checked both results without resending anything. The updater refused damaged files and repeat installations. It waited when it could not confirm that USB was disconnected.

**Other checks.** Of 995 local regression tests, 994 passed. One test requires administrator access and a physical Pi and was skipped. All 23 shell tests passed after correcting an older test fixture. Eleven packaged checks, 16 property and tooling tests and two browser sizes passed. Independent review found two places where interrupted service setup could prevent recovery. The final scoped source review found no remaining blocker. [Detailed results](../docs/PROJECT-STATUS.json) include the test limits.

**Limits.** The first run used a preliminary build. A later test stopped because the test script reused a name for two records. The corrected script ran from an untouched copy of the same starting card. The guest had no network adapter. It used simulated USB and laptop approval, a local website login and a delayed Guardian timer. Only Guardian’s website check ran. The test did not cut power, contact a real account, use public sharing, run a fresh dev18 installation or update a physical Pi.

## dev17 virtual installation tests

**Historical test results.** The [previous build inventory](https://github.com/rtariq2015/cloudstick-direct/blob/c9a51cffd60985041ace9c859f2bbefc3cac440f/release/SHA256SUMS) covers the dev18 apps and dev18.1 tools.

**Tested on 29 December 2026.** The corrected build comes from `5a142467e5c2b5f975e7f76de659877f82985fa3`. The dev17 checksums are in that commit’s build inventory. The earlier test set also said dev17, but its fresh installer still expected a dev16 file. Setup stopped before preparing the card. The build and Setup now use the same filename and checksum. Three build checks rejected a wrong filename, the old checksum and damaged contents.

| Scenario | What happened |
| --- | --- |
| Automatic rollback | The test deliberately rejected the first signed update after validation. CloudStick restored the dev16 apps, installer files, USB monitor and installation record. The previous recovery copy remained available. |
| Signed upgrade | The next signed update installed dev17 on the same virtual card without formatting. The test checked 576 package files and 254 card files, the saved profile, test data, partitions and two queued backup versions. The result was still confirmed after reboot. |
| Fresh installation | A separate clean virtual card completed setup with a 16 GiB virtual drive. After a normal boot, setup stayed finished, the same drive was present and the backup status refreshed. The protected site returned a password challenge and the local page loaded over loopback. The final check found no failed CloudStick units. Two printing checks failed because the lab disabled the CUPS printing service. |

The upgrade tests started with dev16 on the original 42.15 base. Link read both installation results without resending the file. The updater refused a damaged transfer, a changed file and repeat installations. It waited when USB disconnection could not be confirmed. The fresh install used the fresh14 base. [Which update fits?](#which-update-fits) explains the difference.

Two builds matched. Of 408 follow-up laptop checks, 407 passed and one requiring administrator and physical Pi access was skipped. All 16 tooling and property tests passed. A separate read-only review found no blocking issue in the installer correction. See the [structured results](../docs/PROJECT-STATUS.json) for counts, times and limits.

**Limits.** The offline ARM64 tests used a temporary signing key, simulated laptop consent, USB and service fixtures, and local stand-ins for missing dependencies. A deliberate validation error tested recovery. A sudden power loss, real USB behavior, a live remote login, public access and real cloud delivery remain outside these checks.

## dev17 offline results

The following checks predate the installer correction above. They describe the earlier test set.

All eight findings from the dev16 audit have fixes in this source. The application commit is `67d571ea91be774f8f515c3fc839b808898d7a83`. The last test-only commit is `791a739c6d113be8d65593debf48b795c7058682`. The five packages matched on a second build using `python3 -IB tools/build_candidate.py` with a new output directory.

| Area | What changed |
| --- | --- |
| Interrupted installation | **Check install** checks the exact file and revision. A verified pause requires **Review pause…** before file selection. An unknown result still blocks transfers. Neither button resends anything. |
| Home recovery | If Home fails to start, keep a separate verified older version available for recovery. |
| USB | Retry once after a busy scan lock, only before any restart and after fresh checks. |
| Website and Guardian | Serve other requests during a download, limit simultaneous work and distinguish a busy site from a wrong sign-in response. |
| Laptop sign-in | Check for a supported terminal before enabling installation. |
| Send only | Remove old service readings until a new check succeeds. |
| Restart later | Offer restart again when Setup reopens during the same boot and preparation still checks out. |
| Accounts | Read current local status when Setup reopens. Missing evidence stays unknown. |

**Laptop.** In isolated Python test runs, 1,538 of 1,539 executions passed. One real administrator and Pi acceptance test was intentionally skipped. This count includes 74 packaged Link checks, 112 backup tests and 105 updater tests. Eight installer checks ran against each of two package inputs. The original website script test depended on a line number. It now finds the script by name. All 42 additional desktop checks passed with the existing Qt runtime. The [structured report](../docs/PROJECT-STATUS.json) lists each group.

**Virtual Pi.** An offline ARM64 guest booted an existing Pi OS test image, checked the five packages against the affected source files and both bundled installers, ran 16 targeted tests, and exercised Link with simulated sign-in and transport. It shut down normally with the original partition table unchanged. These tests used local fixtures for accounts and services. They do not establish physical USB behavior, cloud delivery, a fresh install or a full signed upgrade.

**Other checks.** The offline browser passed at two screen sizes. All 23 shell tests and 16 tooling and property tests passed. ShellCheck reported no issue in image preparation. For changed Python files, Ruff reported 66 notices compared with 86 before. Bandit reported 92 compared with 94 before. No additional categories appeared in the file-by-file comparison. The separate installer payload scans still reported 127 Ruff and 78 Bandit findings. A scoped independent source review reported no confirmed actionable issue. That review did not exercise the system or cover all imported helpers.

## dev16 checks on 29 December 2026

**Historical results.** The [dev16 audit](../docs/KNOWN-ISSUES.md) identified eight findings across the laptop, Pi setup, rollback, USB recovery and website. This is a separate check from the earlier dev15 work below.

**One working Pi and one laptop.** After safe eject, automatic backup processed five small files in five folders. These included two different files named alike, accented text, a spreadsheet-style CSV and a binary file. All five downloads matched the original sizes and SHA-256 checksums. The Pi reported all five verified after 10 minutes 37 seconds. The queue emptied. Guardian passed, and all eleven checked services and timers were running or scheduled. The public site required a password on all three checked paths before and after the test. No website credentials were used. These observations describe one upgraded device at the time of testing. They do not establish current availability, authenticated browsing or recovery after a power cut.

**Offline checks.** The application source was `3e2d2221d53fc10f842d2dbd1636ccec1e839815`. Across 1,450 selected test methods, 1,421 passed, 28 failed or errored, and one privileged test was skipped. An additional eight methods did not start because their class setup stopped. The 70 packaged Link tests, 112 backup tests, 104 updater tests and 26 USB tests all passed. Two ZIP tests passed when the isolated test environment provided its temporary folder. Supplying the verified card and helper packages allowed 34 product, inventory and repair tests to pass. Each method counts once.

| Open test gap | Evidence |
| --- | --- |
| Older Guardian builder | Eight errors and the separate class setup failure. The historical builder expects an older checksum. The current fresh build selects the reviewed Guardian files directly. |
| Maintenance tests | Eleven methods fail because their simulated filesystem lacks the boot record used by the current repair service. Five separate checks with synthetic repair records passed, including duplicate and interrupted requests. Those checks do not cover the entire older suite. |
| Installer preflight | Eight integration cases expect an explicit historical package argument. Generic test discovery did not provide it. No substitution was made with an unrelated release. |
| Website diagnostics | One method assumes every diagnostic row has the same fields. Private mode marks a public check as skipped. The older expectation still needs reconciliation. |

The [structured report](../docs/PROJECT-STATUS.json) records the suite counts and observation times. Offline tests used isolated, unprivileged Python processes, synthetic data and packaged components. They did not sign in to a cloud account or boot a new physical card. The earlier virtual Pi update and recovery results are separate.

## One set of inputs

| Component | Build | Role |
| --- | --- | --- |
| Pi desktop and first setup | dev19, arm64 | Setup, Home, accounts and card workflow |
| Installer helper | dev19, all | Setup, maintenance and service logic |
| Fresh base | candidate3.fresh14, all | Internal input for a new device |
| Pi updater | dev20.6, arm64 | GitHub release verification and recovery |
| CloudStick Link | dev20.11, all | Adds a manual GitHub update check for the laptop alongside Pi updates and USB controls |

The two installer files have different jobs. Never install them in filename order. The [pinned historical fixture](../tests/fixtures/cloudstick-installer-candidate3.README.md) supplies the original base payload needed by the fresh builder. It is retained for reproducibility. Never select that fixture for installation.

## Which update fits?

### Preparing the next update from dev18

Two cards can show **dev18** and have different histories. The Pi verifies its original installation record. The [reusable reader](../device/cloudstick-os/automation/update_plan.py) checks the exact ordered packages in each approved plan. For the previous format it keeps the fixed dev18 to dev19 checks. See [how plans are assembled](../device/cloudstick-os/automation/PRIVATE-UPDATES.md#preparing-an-update-plan).

| Starting card | What dev19 checks and preserves |
| --- | --- |
| Fresh dev18 | The fresh14 base, the installed dev18 apps and the original setup record. A card with no prior upgrade has no earlier transaction to restore. |
| Updated to dev18 from dev16 on the 42.15 base | The original base identity and the existing confirmed upgrade record, including the earlier recovery files. |

Use the exact dev18 helper and desktop from the [dev18 inventory](https://github.com/rtariq2015/cloudstick-direct/blob/c9a51cffd60985041ace9c859f2bbefc3cac440f/release/SHA256SUMS) as the recovery pair for dev19. Separately check the installed card files, USB monitor, website, Guardian and local configuration. Leave the original base in place. Keep the current signed dev16 recovery set intact.

Before release, test each starting card with the intended update, interrupt a separate trial after the software changes, and verify that recovery restores its own prior files and settings. Restart and compare the drive, backup queue, access settings and service status. A matching signature alone does not demonstrate recovery.

### Earlier tests

**Dev18 was tested on a card originally set up with 42.15 and updated to the dev16 apps.** For a [private update with the USB cable connected](../docs/UPDATING.md#update-without-unplugging-usb), prepare both dev18.1 tools first. The original dev18 tools require physical disconnection. The signed file includes the two new Pi packages and their exact dev16 recovery copies. The updater takes just the website and Guardian programs from the bundled fresh14 installer. It preserves the existing setup and saves the old programs for recovery.

A clean installation of a later preview may have different starting files. A custom website service can also point to a different program. Get those checked first. Do not erase the card or remove your settings to make the update fit.

**Earlier dev16 test.** This [private update](../device/cloudstick-os/automation/PRIVATE-UPDATES.md) was tested on the original 42.15 base after an upgrade to dev15. It needs the matching dev16 updater and laptop Link. The four signed files include the two dev16 apps and their exact dev15 recovery copies. The original base stays in place. A fresh dev15 card with a different base is outside this test.

Keep the dev15 recovery set from commit `f967e9abe971c4be87687734e03faff1242a8415` with its own checksums. The first switch to the new connection software may need the next desktop sign-in. [Check the result](../docs/UPDATING.md#if-the-connection-drops-during-installation) before retrying.

## Rebuild for verification

Use a regular account in a clean Linux checkout with the existing Debian packaging tools, GNU patch and Python environment. For this release the Pi and laptop share a pairing module. The dev19 Pi desktop build removes the laptop-only saved-login additions in its temporary tree. Both module hashes and the final package are pinned. Leave the laptop module intact. The destination must be new. From the repository root run

```sh
python3 -IB tools/build_candidate.py --packages-only ../cloudstick-verify
(cd ../cloudstick-verify/packages && sha256sum -c -) < release/SHA256SUMS
```

Omit `--packages-only` in a separate clean build to include the first-boot files. Compare both package sets and repeat the full build to compare the two overlays. Keep the output local until the [release checks](CHECKLIST.md) pass.

## GitHub release verification

The public channel in Pi updater dev20.6 uses [GitHub immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases). Anyone who can publish a release for this repository could authorize new software. Protect that permission and require review before publishing. There is no automatic fallback to an unsigned file or to the old public signature format.

1. For existing devices, verify the new updater installer and its recovery package independently before an administrator installs it. A new updater cannot vouch for its own first installation. Preserve the previous package, installation history and any old keys. The package leaves the automatic update setting as it was. New cards start with automatic installation off.
2. Check the source, exact starting and ending app packages, storage state and recovery copies. Follow [prepare an update plan](../device/cloudstick-os/automation/PRIVATE-UPDATES.md#preparing-an-update-plan) without `--private`. Use a new revision higher than all previously consumed revisions, including failed attempts. Do not seal a public plan with personal keys.
3. Stage the exact `plan.json` and all its digest-named `.deb` files on the same draft. Use a lightweight tag at the reviewed commit named `cloudstick-rN`, replacing `N` with the final revision inside the plan. The Pi checks the repository and owner IDs, release ID, tag, commit, file names, lengths and SHA-256 digests. Include only reviewed distribution files. Test data and private backups stay out.
4. Before publication, confirm immutable releases are enabled. After separate release approval, publish as the latest regular release. A draft cannot supply the final GitHub signature. Download and verify the published files, including the recovery packages, and check a supported test card before recommending installation.
5. The reader needs the current time, an unexpired plan, the [public attestation API](https://docs.github.com/en/rest/repos/attestations), and a valid GitHub release signer. The verifier checks the signature over the complete release record. It rejects expired certificates even when an older timestamp is present. It only trusts the packaged GitHub Fulcio Intermediate l1 for the release signer at `https://dotcom.releases.github.com`. This release authority came from [GitHub CLI’s trusted roots](https://cli.github.com/manual/gh_attestation_trusted-root). Its DER SHA-256 is `4290686d6648b0bb2a4ce6798eef506c8f0305ac005b9cc7223a4045c7db0eec`. Check for rotation before release and before November 2031. A changed authority needs a reviewed updater. Never take a replacement authority from a download being verified.
6. If verification fails, keep the existing installation and recovery files. Check the network, system clock and release configuration. A failed trial consumes its revision. Fix the cause and prepare a higher revision before trying again.

The Pi uses its existing OpenSSL and libsnappy packages. The downloader runs without administrator permissions and never uses a GitHub login. Private laptop transfers still require their own signatures. Keep the private and public processes separate.

The [builder](../tools/build_candidate.py) requires matching package identities, first-boot pins, a fixed set of filenames and exact hashes. The [compatibility check](../tools/verify_update_kit.py) then compares both update readers, the two new package identities, the card files and the USB monitor. The builder only makes the output directory of packages available after those checks pass. Changing source requires deliberately reviewing and regenerating the affected pins. Never overwrite the expected hashes to hide a mismatch. The old Manager publisher rejects this local product identity.

## dev16 signed upgrade and rollback

The tested source is `3e2d2221d53fc10f842d2dbd1636ccec1e839815`. Two builds matched all five checksums. An isolated ARM64 virtual Pi started with the dev15 apps and a simulated completed upgrade record. Its updater changed from dev15.1 to dev16 without changing that record.

| Test | Result |
| --- | --- |
| Before installation | The receiver refused a truncated transfer. The installer refused altered data and waited when it could not confirm a safe USB disconnect. |
| Forced failure | After both apps and the card files changed, a deliberate error triggered automatic recovery. The 576 package files, 254 card files, setup record and USB monitor matched dev15 again. The updater stayed at dev16. |
| Successful upgrade | A higher signed revision installed dev16 on the same virtual card. The previous recovery copy remained intact. The Pi refused to repeat both processed revisions. |
| New boot | Both queued test versions, nested files, simulated drive, partition identities and paused pairing survived. The backup worker reported ready. |
| Laptop | Packaged Link and the updater verified the same signed file and all four payloads. They rejected an edited revision, changed payload, truncated file, extra data and expiry. The older Link refused the new file. |

The test used a temporary signing key in a guest with no network adapter. It simulated terminal approval, USB state and external services. It did not test a live login, real uploads, an active desktop session or a fresh dev16 installation.

## Historical dev15 upgrade and fresh installation checks

The tested source is `f967e9abe971c4be87687734e03faff1242a8415`. A clean rebuild matched all five checksums. Older dev15 lab outputs can have different contents under similar filenames. Use the manifest from that commit to identify this older set. These are offline tests with disposable files and a test publisher. There is no production signature.

| Test | What the virtual Pi demonstrated |
| --- | --- |
| Starting point | A 42.15 base with the dev10 helper and desktop kept its completed update record when the installer replaced the dev13 updater with dev15.1. |
| Failed upgrade | The test rejected dev15 after installation and then interrupted the first recovery attempt. The Pi held the services, reported recovery was needed and refused another install. Recovery restored the dev10 packages, card files and original setup record. An interrupted history write finished without reinstalling anything. |
| In-place upgrade | After restarting the restored card, the Pi refused to replay the failed file. A higher revision installed dev15. The Pi checked the package contents, read back the setup record and reopened the test queue before confirming the result. Another guest boot verified the installed files again. |
| Data preservation | The same virtual card retained its partition identities, sample drive, nested files, access record, queue contents and previous recovery copy. The checks compared bytes and file metadata. |
| Fresh installation | A separate blank setup on the offline Pi OS fixture used the fresh13 base, created a 16 GiB drive and unlocked Accounts. The next boot kept setup complete. The local website responded and CloudStick services passed. Installing the updater separately left scheduling off. |
| Laptop | The packaged Linux Link verified all four files and showed dev15 for approval. It refused incomplete and altered copies. The public channel manifest was checked offline. |

The ARM64 lab used four virtual CPUs, 512 MiB of RAM and disposable 64 GiB virtual cards. It used real Debian package installation and service management. Network connections were disabled. The lab substituted test services, USB state and consent for hardware and interactive sign-in. A recovery interruption inside the program does not establish what would happen if power were cut during a write.

Two test setup problems were corrected. After rollback, a previous test file occupied the next output name. The forward test used an empty directory after restarting the restored card. The clean-install restart check was repeated from its saved image with the missing signed Home samples included. The final Home check covered success, failed startup, fallback and interrupted status saving. The isolated boot also logged a printer service warning with printing disabled.

Selected Python suites passed 685 tests, including 104 updater, 146 setup, 67 packaged Link, 21 card, 112 backup, 173 desktop, 26 USB, 5 website and 31 lab checks. The property run passed 15 tests and 17 subtests with one skip. The website and illustrated guide passed two offline viewport checks each. The focused source review found no blocking defect in the transition, rollback and receipt checks.

The focused Python scans reported eight Ruff notices and 23 low-severity Bandit findings. Two additional low-severity warnings concern the build check invoking the fixed Debian extraction tool with explicit arguments on packages already checked against the manifest. These scans cover the changed Python files only.

## Earlier source review and tests

The following results refer to the earlier draft. The package checksums above identify the revised local build.

Application revision **b006d0684188b2eb6ce8c3b2b98ac1315d814d80**. The December 28, 2026 review covered installation, data handling, the website, remote access and recovery. Screens in the guide use synthetic data. No live customer files, account sign-in, device connection or installation was part of this run.

| Area | Finding and change |
| --- | --- |
| Installation | Reconciled earlier conflicting first-boot and desktop versions. The card and package checks now agree. An interrupted first setup can still require supervised recovery. |
| Backup | Keep damaged, exhausted and retained items visible across later successes. Identify remote name conflicts separately. Reuse the directory inventory during a scan. No hardware speed gain has been measured. |
| Accounts and web | Explain the whole-drive upload scope and unencrypted saved Filen credentials. Avoid claiming that the website verified mount protection. |
| Updates | Check installed file types, links, ownership and permissions as well as content. Preserve holds after uncertain installation. Keep local builds separate from public release publishing. |
| Diagnostics | Retain important setup failures in reported status. A stale or missing reading cannot prove a healthy system. |

### Offline checks

The selected suites ran under an isolated home using Python unittest and a virtual display where needed. The counts below describe test executions. They do not represent every possible combination of hardware and accounts.

| Scope | Passed |
| --- | ---: |
| Backup and file integrity | 112 |
| Updater and recovery | 100 |
| Card and public website setup | 21 |
| Setup, accounts, Guardian and completion | 145 |
| Desktop, pairing, diagnostics and maintenance | 173 |
| USB recovery | 26 |
| Website public checks | 5 |
| Packaged Link with simulated Pi responses | 67 |
| SSH startup preset | 1 |
| **Total** | **650** |

Two clean rebuilds and a rebuild from the Git source snapshot matched the same five hashes. The helper inventory check covered 247 product files. Additional component checks covered paired and native observers. The shell suite passed 23 cases. Selected ShellCheck checks were clean. Offline browser checks passed at laptop and phone widths with no unexpected requests. The website inventory exercise covered 13 checks. The property suite passed 15 cases and 17 subtests, with one native test skipped. Some component checks preceded final warning and build-identity edits.

The full Python scans of installer, device and tools were **not clean**. Ruff reported 863 findings, including 247 import-order notices. Bandit reported 611 low and 73 medium findings, with zero high. These counts include tests and require triage. They are neither an exploit count nor a safety certificate.

Independent source review of earlier working snapshots identified the defects above. An additional review of the final application revision found no blocker to sharing the reviewed source as a draft. It excluded opaque binaries and minified library content, performed no runtime tests and did not approve a release.

### Before a first official release

1. Resolve or document the remaining static findings and verify external component provenance and distribution permissions.
2. Test a distributable image on a spare physical card with sample data, including USB eject, upload and download comparison, private access and optional website sign-in.
3. Verify the [specific upgrade and recovery files](../device/cloudstick-os/automation/PRIVATE-UPDATES.md) against the intended installation. Use matching update tools. Test with the actual hardware and check recovery after power loss on expendable media.
4. Verify fresh installation and upgrade instructions from the published assets. Publish signed artifacts only after review, hardware acceptance and owner approval. Retain recovery files independently of the public download page.

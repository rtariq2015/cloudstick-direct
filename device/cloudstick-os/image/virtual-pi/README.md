# Virtual Pi installation checks

## Guardian reporting on new cards

1. Keep automatic software updates off. Confirm that setup leaves `cloudstick-observe.timer` off until installation is complete.
2. After setup, check that the status timer starts automatically and remains enabled on the next boot. Verify two separate successful runs of `cloudstick-observe.service`. Check that `cloudstick-update.timer` remains disabled and inactive.
3. Check Guardian’s own exit result and its age. In Link, **Scheduled** describes the timer. **Checking** means a run was in progress when sampled. Wait for a completed run and the next report before comparing the result with Link. **No recent report** means the result is unavailable.
4. In the disposable guest, disable only the status timer and repeat the completed setup step. Confirm it stays disabled and that the Wi-Fi and clock settings remain unchanged.

## Automatic Wi-Fi and clock checks on a fresh dev21 image

1. Use the [recovery image builder](../recovery_overlay.py) and a clean, offline ARM guest. Check that both timers stay off while the desktop and storage are being prepared. If setup defers verification, check that they stay off until the next successful startup.
2. Finish setup without starting either timer by hand. After normal startup, check that `cloudstick-wifi-recovery.timer` and `cloudstick-clock.timer` are enabled and active. Check that scheduled software updates stay off and that storage and installation records are intact.
3. Verify a scheduled Wi-Fi reading from the current boot. With no radio attached the monitor must hold. Supply the simulated network time answer from guest memory only. A second mount of the card itself must fail the installer safety check. Confirm that the clock service ran, the website account can read its fresh report and no time correction was requested. This tests scheduling and reporting. It cannot establish real network time accuracy.
4. In the disposable guest, disable both timers, run the completed setup step again and confirm both stay off. Check the installation records and simulated drive again.

### Separate Wi-Fi outage drill

In a separate disposable guest, simulate a stable minute followed by ten minutes of disconnection. Check that a drive still presented to the computer blocks restart. With a safe eject and a verified local queue, allow one guest restart. Check the queue contents, the active timer and the lockout while disconnected. After a stable return, check that a later manual guest restart still works. See the [recovery checks](../../recovery/README.md#wi-fi-disconnects-and-restart-pi-in-link) for timing and hardware limits.

## GitHub verification with dev20.6

Use separate disposable ARM64 disks for the existing installation and the fresh install. Keep networking disabled inside both guests. The [release procedure](../../../../release/README.md#github-release-verification) describes the files a real offer will need.

1. Run `python3 -B -m unittest test_github_release` from `device/cloudstick-os/automation` with the existing test dependencies. [The lab helper](github_fixture.py) makes a temporary certificate and signed test responses. Keep these out of packages and release files.
2. Install the previous updater on a commissioned dev19 test card. Save the drive, settings, queue, installation record, old verification files, timer state and boot ID. Check the packaged dev20.6 updater against [the build inventory](../../../../release/SHA256SUMS) before installing it. Verify the old files and timer choice are unchanged.
3. With the installed verifier, check a genuine GitHub release statement from another project. Require rejection for CloudStick. Require rejection of the lab issuer too. Only inside the disposable test process, point the verifier at the test issuer and feed it offline responses. Require refusal after changing one plan byte.
4. Offer a compatible lab successor. Stop the trial after activation and before confirmation. Run the packaged recovery services. Compare both recovered packages, website, Guardian, drive, settings and queue to the saved state. Offer the failed revision again and require refusal. Confirm a higher revision. Boot the same disk and check the boot ID changed, the update stayed installed and the trial did not run again.
5. Start a separate clean disk with the new first-boot files. Confirm the updater waits for storage setup. Check the installed GitHub authority, recovery services, disabled schedule and absence of publisher and approval keys. Restart with the normal boot path and check the installation record, storage, service status and website login challenge.

Record the source of the GitHub proof and the scope of any simulated responses separately. A test successor is never a public release. A real CloudStick release needs its own download and installation checks.

## Public key setup and backup listing with dev20.5

These historical checks apply only to the earlier two-key public design.

Use two disposable, offline ARM64 cards and the [release checklist](../../../../release/CHECKLIST.md). Keep test keys, generated approval pins, test packages and the simulated successor outside the release tree. Use a private test copy for the two-key build. Without a reviewed pair, the standard image build must stop and only the explicitly requested local package build may succeed.

1. On a new dev19 card, confirm the first boot stages both public keys. Check their bytes, ownership and permissions after setup and recovery registration. On a dev18 card, upgrade the dev18.1 updater first. Check the original publisher file and installation history are unchanged. On both, check automatic installation stays off.
2. Present an offline signed offer to the installed updater with the approval key unavailable. Require refusal before package download. Repeat with the same offer and both test identities. Interrupt before confirmation, run the packaged recovery services and compare the restored apps, drive and settings. Reject a replay. Complete a higher revision and restart the same card.
3. Check the first backup listing separately from any later retry. Read the service journal for the current boot and compare the job start time with timer activation. Expect at least two minutes of startup grace, a three-minute service limit, and a fresh list with the current boot ID. Repeat after upgrading with 128 synthetic archives and receipts. Check the count and every archive checksum.
4. Only after the normal listing passes, run [the guest recovery check](verify-inventory-recovery.sh). Force one timeout, verify the last list stays intact, remove the temporary fault and verify a successful refresh. Keep the forced failure separate from the automatic first-run measurement.

Run the initial USB setup step on one guest at a time when the host is busy. Record any setup timeout and keep the failed run separate from a successful retry. Do not extend product deadlines in the test.

## Recovery retries with dev20.4

Run the [dev20.3 checks](#rollback-and-cleanup-with-dev203) with the dev20.4 Pi updater and unchanged Link dev20.2. Add the following steps before clearing each leftover recovery record. Use the installed updater code with a temporary state directory. Make file changes only in a disposable copy of its installation.

1. Interrupt replacement just before the updater records that installation has started. In a separate run, interrupt cleanup just after restoring the previous history. Repeat both with an existing history and with no history. Save the recovery file's contents and file number.
2. Change the history. Try cleanup and then retry the installation. Both must stop with the history and recovery file untouched. Restore the original history, then check changed permissions and modified files in the copy. A missing or different version and a fresh install must also stop.
3. Restore the exact original files. Retry the upgrade. Confirm that it uses the same recovery file, including its file number. Finish cleanup and check that the history matches the original byte for byte.
4. Run `python3 -B -m unittest test_updater_hooks` from `device/cloudstick-os/automation` on the laptop. Include unsafe recovery files and a retry during an active migration. Complete the signed update, rollback and reboot checks on both virtual cards.

## Rollback and cleanup with dev20.3

Run the [interrupted update tests](#interrupted-updates-with-dev202) with Pi updater dev20.3 and Link dev20.2. Start with one disposable fresh card and one upgraded card. Use separate temporary directories for the extra checks below. Keep both guests offline.

1. Test a signed four-step file covering revisions 8 through 11. Simulate a rollback on step 8. Apply a different signed file that reaches revision 9. Select the original file again with low space and again with enough space. It must be declined both times. Verify that its only final result is still the rollback and that the journal and any existing low-space record did not change.
2. Use a different signed file for steps 10 and 11. Pause it after 10, check its result, then explicitly resume. Confirm revision 12 with a further file. Check that every step ran once. Use synthetic packages for this sequence. Run the separate two-step package installations and reboot checks on each guest.
3. In a temporary updater state directory, interrupt replacement after saving the original state but before recording the migration. Separately interrupt cleanup after restoring the original journal. Test both cases with no previous journal and with an existing one. Require the wrong version to leave recovery information intact. Retry cleanup twice with the matching version. Compare the original journal byte for byte and verify removal is permitted. On the host also check altered history and changed files.
4. On the laptop, run the packaged Link checks with missing replies after each step. Verify the final result after both success and rollback. Confirm that checking a result alone never resends a file.

## Interrupted updates with dev20.2

Use the [two offline card histories](#reusable-tool-trials) and repeat the [earlier recovery checks](#recovery-and-result-checks-for-dev201). Use synthetic files and short-lived lab signatures. Never use a physical drive for these tests.

1. On both cards, simulate 233 MiB free before a two-step private update. Expect the updater to refuse the plan before activation. Compare the original journal and installed versions. Ask for the same file and final revision through a separate result check. Require the low-space reply. Restore the real space reading before the next deliberate attempt.
2. On the migrated card, let the simulated drive reappear after the first successful step. Require a pause at that revision. Confirm the saved result without retransmitting. Simulate another safe eject and approve the same file again. Require exactly one activation per step and a verified final result.
3. On the fresh card, interrupt a service start after the first step. Keep the result unavailable until the packaged recovery service finishes. Require a partial result even if the next attempt finds the Pi busy. Complete the remaining step with a separate signed public plan. After reboot, check that the private file still shows its own partial result.
4. In the packaged laptop tests, lose the first reply and use **Check install**. Verify that a paused update blocks transfers until **Review pause…**. Checking or reviewing alone must never install or send anything. Reject the wrong file, an invalid step or a missing record.

## Recovery and result checks for dev20.1

Use the [reusable test setup](#reusable-tool-trials) on disposable cards only. Run the following cases alongside the usual signed plan checks.

Check free space inside the guest before the first update. A 64 GiB virtual card can still have a 5 GiB filesystem if the test profile skips first-boot expansion. Use a disposable copy with the normal first-boot expansion. Check both install locations for at least 256 MiB of usable space for a two-step plan. Keep the original guard in place. Compare the saved update record before and after preparing the copy.

1. Before replacing the older Pi tool, use the new Link query with the migrated card's saved private result. Require the old read-only request and a full file and revision match. Reject the wrong file or revision. Simulate terminal consent inside the isolated guest.
2. After installing the candidate, try normal package removal during a lock, a recovery hold, a trial, an updater replacement and an unfinished history write. Expect refusal before deletion. Compare the journal, recovery units, program bytes and package status after each case.
3. On the fresh card, also try removing the updater after interrupting a real trial. Keep the actual hold in place. Require refusal before running the recovery services.
4. On the migrated card, make the **first** step of a two-step private plan fail during activation. Ignore its immediate reply. Request the final plan revision and file digest. Require a recovery result, the original files and the actual restored step. Never report an intermediate success as complete. Submit two later approved test upgrades, reboot and repeat the first lookup.
5. Once each guest is idle, remove and reinstall the same updater package. Compare the recovery records and check both startup services. Repeat the historical lookup on the migrated card. Run the separate package conflict test on copies of both starting cards.
6. When Debian refuses to remove a busy updater, it may keep a removal or purge request. Before resetting the lab for the next case, check that Link can read the exact result while the program remains fully installed. Verify the request, files and journal are unchanged. Partial installations must stay unconfirmed.

## Reusable tool trials

Use two disposable ARM64 Zero 2 W profiles with networking disabled. Use only synthetic files and test keys. Compare a copy of each original card before making changes. These runs build on [both dev18 histories](#upgrade-and-rollback-from-both-dev18-histories).

1. Start with a newly commissioned dev18 card and a second card upgraded from dev16 to dev18. Install the same candidate updater over dev18.1 on both. Compare the original journal bytes, including absence on the fresh card. Require recovery to be enabled and automatic updates to remain off.
2. Extract Link once. Keep it and the installed Pi updater unchanged. Use the dev18 recovery pair, current dev19 app pair and a separate synthetic successor with a different version and visible footer. Stage only the six digest-named files and canonical plan in the virtual fixture's `data` directory. Check both steps, the updater digest, Link reader, install protocol, plan builder and sparse-drive reader through `verify_profile.py` and `verify_trial.py`. The lab successor is excluded from the distribution inventory.
3. For each channel, use separate temporary publisher and approval credentials. Keep private keys only in the disposable lab. Give both readers independently verified test public keys. Assemble offers with [the plan builder](../../automation/plan_release.py). Feed public-format files from an offline fixture. Use the packaged Link reader, Pi receiver and local simulated authorization for private offers.
4. On the fresh card, interrupt a direct test update after the new programs have run. Start packaged recovery and resume units. Require exact dev18 restoration and no repeat of that revision. Then provide one later two-step plan for dev18 → dev19 → test dev20 and check both transitions.
5. On the upgraded card, verify a simulated USB connection is safe only after eject and the backup worker's capture. Install dev19. Make test dev20 fail at activation, verify restoration of dev19, and submit a higher revision. Reject changed bytes and replays. Check earlier results by full digest and revision after the latest result and again after reboot.
6. Compare package contents, permissions, setup receipts, rollback records, website password challenge, Guardian timer, account settings, sample storage extents and partition layout. On the migrated card also check the synthetic pairing, pending backup records and prior recovery files. Restart each virtual Pi and require the final version without another installation.
7. On independent copies of both starting cards, deliberately conflict with a file owned by a disposable test package during updater unpack. Require the old package, cleared temporary marker, original journal state and clean package database. Then install the real candidate tool and check recovery registration.

Only the local lab is exercised. USB controller state and connected backup services use synthetic fixtures. The website and Guardian templates are unchanged in the synthetic successor. Real power loss, live updates and public downloads need separate evidence.

Use these checks with the existing private, offline ARM test fixture. They require no laptop administrator access. Keep all test disks, launch scripts, serial output and simulated account data outside Git. Use only a verified new image and synthetic files. The helpers here do not boot a board, connect to a device or install packages.

## Before each boot

1. Verify the kit manifest, package versions and compressed image. Extract the boot files from that exact image into the private profile directory. Preserve hard links when copying the startup archive. Expanding the shared files exhausted guest memory before the first test could run.
2. From the private lab directory, run `python3 -B "$LAB/verify_profile.py" profile "$guest"`, where LAB points here and guest names the fixture directory. Check both launch profiles and the selected script. The guard compares the decompressed kernel, the reviewed board descriptions, CPU, memory, disk and isolation flags. Reject a changed device tree until the property differences have been examined. The 96 MiB limit guards the unpacked test archive.
3. Start only a powered-down copy. The guest runs `python3 -IB /p41/check_guest.py` from the test archive before assertions. It checks ARM64, the Zero 2 W model label, four online CPUs, usable memory, a 64 GiB virtual card and loopback-only networking.
4. Prepare 16 GiB of storage once. Shut down and byte-compare the copies before testing different outcomes. Run the main cases one at a time.

## Upgrade and rollback from both dev18 histories

Use the [two starting records and exact recovery packages](../../../../release/README.md#preparing-the-next-update-from-dev18). Keep the two offline cards separate. An original setup record must come from the installer. Do not edit the version number or make up an earlier upgrade.

**Check the lab first.** Run `python3 -B -m unittest test_profile test_trial` here. For these transitions, stage the chosen history in `p41/path-id` and the lab driver as `p41/transitions.py`. Use the tested `sparse` function in [verify_trial.py](verify_trial.py) for that driver. The existing profile check now runs a 15-second preflight before boot. It compares the staged updater with the build inventory, checks all four app packages and the Link readers, and rejects a different drive reader. The host parses the guest function without executing guest code. A temporary sample confirms changes beyond the first range are detected. The reader avoids pulling unused, preallocated space into memory.

1. **Prepare both cards.** For the first, use the dev18 first-start overlay with the dev18.1 updater and complete the fresh installation below. For the second, start with dev16 on the 42.15 base. Complete the [dev18.1 Link procedure](#private-updates-with-usb-connected-in-dev181) through revision 7. Retain the previous upgrade record and its dev16 recovery files. Shut down each guest before taking a private snapshot.
2. **Install the candidate updater.** Use the matching dev19 package on both idle cards. Check the existing upgrade record is unchanged on the older card and still absent on the fresh one. Check recovery services, the inactive automatic update timer, both app packages and the installed card files. Save the setup record, website settings, drive contents and service state for comparison.
3. **Test recovery.** Use a temporary lab key and the same four packages in each channel. On the fresh card, serve the signed public-format files from a local test directory. On the older card use the Link reader, receiver and simulated consent with the USB cable attached and the drive safely ejected. Verify the replacement apps and website password prompt before stopping the trial. On the fresh card run the installed recovery and resume services. On the older card let Link report the automatic recovery.
4. **Compare, retry and restart.** Require the exact dev18 software and setup record after rollback. Check that the failed revision cannot reinstall itself. Apply a higher signed revision on the same disk. Verify dev19, the saved dev18 recovery files and the original card history. Restart into the isolated check target, check the saved result again and compare the partition table, drive contents, website, Guardian and access settings. On the older card also check pairing, pending backups and the earlier recovery files.

These checks simulate an interrupted update inside the guest. They do not test a power cut, GitHub delivery, live USB hardware, a real account or a physical Pi. Never publish a lab key or a lab update.

## Fresh installation with the Pi updater

Use the [fresh image inputs](../../../../release/README.md#first-startup-on-a-new-card) on a clean disposable card. Keep the original card admission checks enabled. Never add a record claiming a previous upgrade. Record the boot identity and compare the partition table between stages.

1. **Start clean.** Verify the desktop, the staged updater, the public key digest and the registration of `pi-updater-setup.path`. Before preparing storage, require that the updater package, its state directory and `/etc/cloudstick-release.pub` are absent. Prepare the 16 GiB drive.
2. **Complete setup.** The isolated lab target replaces the normal boot target. Start the registered path watcher with that target before card setup finishes. Do not start the updater setup service directly. Check that the marker, protected installation record and finalizer agree. Record the process ID of the running SSH service before setup. The watcher must finish successfully. If the newly registered services are still unknown to the running system, require the staged key and first attempt record, an absent installed key and a disabled timer. Leave the watcher enabled. Check that SSH is still active with that same process ID after the updater finishes. Check the package version and all installed files against `/usr/share/cloudstick-updater.sha256`. Verify both recovery services are enabled and the update timer is disabled and inactive.
3. **Restart normally.** Require the same drive, Accounts access, fresh backup status and the local website. Card setup must not run again. If verification was pending, require automatic completion and removal of the staging directory. Otherwise the watcher must stay idle. Check the updater file identity and modification time to exclude reinstallation. Recheck the running service definitions, both recovery services, the timer and the installed files.
4. **Verify offline.** After activation and again after any further restart, use the installed public reader, its installed verification key and a previously signed sample. Supply the lab reference time within the sample's validity period if the virtual clock is unset. Check all four asset digests. A changed revision must fail signature verification. The earlier dev16 upgrade is only a verification sample. Do not install it on fresh dev18.
5. **Check which update fits.** Keep the same offline virtual card for every boot. With the dev18.1 tools, validate the signed dev16 to dev18 offer, then exercise the installed `device_update.apply_offer` under its lock. Use a test callback that fails if the reader requests a package. On a fresh dev18 card, expect `blocked` because no dev16 upgrade took place. Confirm the installed versions, setup record and drive identity are unchanged. There must be no transaction, installation hold or new revision folder.
6. **Check the recovery inputs.** Compare the dev18 helper and desktop in the verified draft to the installed packages with `verify_packages` in comparison mode. Check the card tree and USB monitor with `companions.verify`. Check the website, Guardian, local origin and service definitions with `site_update.check_record` and `site_update.units`. Do not use the old dev16 programs as recovery copies for the next release.
7. **Start normally a second time.** Check the boot ID changed. Require zero starts of the card finalizer and updater setup service. Compare the saved key, updater, desktop marker and update report by checksum and file identity. Require the same drive, fresh backup inventory, working local website, Accounts readiness and no failed CloudStick units. This tests persistence. A newer signed upgrade and its rollback need a separate test.

For fast regressions run `python3 -IB tests/test_firstboot_updater.py`, `python3 -IB tests/test_fresh_card_layout.py` and `sh tools/dev/check.sh bats` at the project root. Check package and key failures, both retry limits and interrupted cleanup before testing another image.

## Test sequence

| Guest | Check during setup | Check on the next boot |
| --- | --- | --- |
| running | Start SSH manually with automatic startup off. Interrupt setup just before the completion marker. Require the same process and listener, and automatic startup off immediately. | No SSH start or listening port, no repeated setup and Accounts locked. |
| stopped | Leave SSH off. Interrupt at the same point after setup starts it. Require no running server or listener. | Same checks as running. |
| arm | Finish the installation with an existing SSH process. Keep it running and unlock Accounts. | Verify the drive, settings, services, website and fresh local inventory. Check the unconfigured updater and both backup preferences. |
| cleanup | Simulate an error removing a temporary file after the completion marker. Confirm Guardian starts only after the final record and withhold Accounts on failure. | Recover without replaying setup. Verify Guardian, storage, inventory and Accounts. Force a delayed inventory refresh, check the warning and recover. |

### Website recovery for Preview 42.15

Follow the 42.14 procedure below with the matching 42.15 guest helpers. Use the clean card, commissioning and reboot stages. Before reboot, require `WEB_RECHECK_HELD_BEFORE`. After reboot, require `WEB_RECHECK_HELD_AFTER` and `WEB_RECHECK_RELEASED_ONCE`. The status check must preserve the unresolved repair until review of that exact request. Check that the browser warns about Wi-Fi recovery and that cancelling the warning submits no action. Use simulated network and repair actions.

### Recovery checks for Preview 42.14

Use the disposable, offline **arm** guest. Put `verify_link.py` and `verify_repairs.py` in both test archives. Include `qa-publisher.pub`, `qa-release-1.json` and `qa-release-2.json` in the restart archive. Use a test publisher and synthetic Home payloads. Keep real accounts, profiles and signing keys out of the lab.

1. After installation, run `python3 -ISBu /p41/verify_link.py before` as the unprivileged guest user. Expect `WEB_JOB_PRESERVED_PROCESS_RESTART` followed by `LINK_CLAIM_INTERRUPTED`. Shut down cleanly and preserve the guest home.
2. After the usual restart checks, run the same command with `after`. Expect `WEB_JOB_PRESERVED_REBOOT_EXACT_REVIEW`, `LINK_PAUSE_REVOKE_RECOVERY`, `LINK_REBOOT_REVIEW_NO_REPLAY`, `LINK_SIGNED_HOME_SUCCESS_FAILURE_ROLLBACK` and `HOME_FALLBACK_SAVE_FAILURE_UNCONFIRMED` in order before shutdown.
3. Require all seven results in addition to the common checks in `check_runs.py`. The fixture loads the installed website adapter and checks the unit definition. It substitutes a temporary state directory, a synthetic login and a fake service runner. It also simulates pairing, network replies and Home startup. The guest restarts and signature checks are real within the emulator.

For current local tests, use the **fresh14 core** named and pinned in
[`bundle.py`](../bundle.py). Check the archive SHA-256 against that entry before
extracting with `dpkg-deb -x` in a new temporary directory. Set
`CLOUDSTICK_TEST_CORE_TREE` to the extracted `usr/lib/cloudstick-installer`.
The setup helper’s embedded product tree contains older templates. The historical
fresh11 core lacks `check_repair`, so it cannot run the four repair-status cases.
Use this preflight from the repository root to catch a mix-up before the suite.

```sh
(
    set -eu
    LAB=device/cloudstick-os/image/virtual-pi
    export CLOUDSTICK_TEST_CORE_TREE
    for file in opt/cloudstick-maintenance/server.py etc/systemd/system/cloudstick-maintenance.service \
                opt/cloudstick-guardian/storage_manager.py opt/cloudstick-storage/publish_backup_status.py
    do
        cmp "${CLOUDSTICK_TEST_CORE_TREE:?Set the extracted installer directory}/payload/$file" "installer/payload/$file"
    done
    python3 -B -m unittest discover -s "$LAB"
)
```

If a comparison fails, reconcile the tested revision and package before continuing.
Use the project Playwright environment for `check_inventory_page.py`. These checks
use synthetic data and intercepted replies and do not boot a guest.

### Interruption and drive checks

In both interruption cases, check that the temporary Guardian record exists while the timer is still disabled and inactive. Confirm the Guardian service has no start timestamp. On interruption and on the next boot, check the timer, the service and removal of the temporary record. A live SSH process must retain its original ID through the interruption. A successful connection alone cannot prove that the service manager still tracks it.

The interruption fixture kills the setup process inside the guest. The installed service runs its own cleanup. Call `bash /p41/verify-interruption.sh started immediate` or use `stopped` for the other case. Use `reboot` in place of `immediate` on the next boot. Retain the first result even after a later success.

For each restart, check the original storage identity and records. Read the mounted drive only under the shared backup lock. With the guest powered down and its raw file unused, stream the full synthetic drive from the filesystem in read-only mode. Save the byte count, one space, SHA-256 digest and newline as `drive-before.sha256` and `drive-after.sha256`. Check both the full byte count and checksum. Keep this separate from the fresh install that creates the drive.

For each successful automatic refresh, record the service start and end using monotonic microseconds. Read the list as the desktop user. Require a timestamp from this boot. Print `CATALOG_TIMING` followed by the snapshot’s `catalog_start_monotonic_us` and `catalog_ms` before `LOCAL_INVENTORY_FRESH`. Reject a timing sample outside that service run. The time before the catalog starts includes interpreter startup and scheduling delays.

After measuring the ordinary restart in the cleanup guest, run `bash /p41/verify-inventory-recovery.sh` there. This fault test is only for a disposable offline guest. It delays one job using a temporary service override, verifies the previous file byte for byte and checks the desktop user's view during the delay, after timeout and after recovery. Keep the intentionally delayed run separate from the first automatic result.

After the individual boots, restart three identical copies of the finished system at once. Capture initial failures separately from the time of the successful inventory job. Use `python3 -B "$LAB/check_runs.py"` in the private results directory to verify all twelve stages. Missing markers, interactive retries and incomplete shutdowns invalidate a run. A recovered inventory failure must stay visible. To test the checkers and the actual packaged reader and writer, set `CLOUDSTICK_TEST_CORE_TREE` to the verified fresh-card core's extracted `usr/lib/cloudstick-installer` and run `python3 -B -m unittest discover -s "$LAB"`. Without that path, the package tests are skipped. The laptop installer carries earlier templates and cannot stand in for the fresh-card core.

## Limits

QEMU uses the raspi3ap board model with a modified Zero 2 W device tree. The console, Bluetooth, mailbox, SDIO, USB and watchdog differ. Startup bypasses firmware and several system services. The fixture supplies offline dependency checks, a simulated USB controller and a local backup stand-in. These tests cannot confirm a real power cut, physical USB behavior, SD card wear, Wi-Fi, an external SSH login, Filen transfers or Tailscale. See the [image guide](../README.md) for additional checks.

### Existing-card compatibility for Preview 42.16 dev7

This test starts from the 42.15 base and helper with the dev4 desktop. Use only the offline guest and synthetic data. Keep its original card kit and copied USB monitor in place. The published source archive alone is insufficient to reproduce the staged kits.

1. Rebuild the dev6 staging sources with [the receipt change](../dev7-receipt.patch) and [the kit and test changes](../dev7-card.patch). Build the dev7 helper, then the card kit, then the desktop with `--image-with-card`. Rebuild the separate updater from [automation](../../automation/build.py). Verify all three against the dev7 test record in [project status](../../../../docs/PROJECT-STATUS.json). Check the entire deployed kit inventory and monitor against [the exact supported pair](../../automation/companions.py). Stop on a mismatch.
2. Record drive and partition identities, saved pairing, setup receipt, pending queue and sample file hashes. Upgrade the updater through its normal package hooks first. Sign each offline test offer in its own temporary directory with a disposable test key. Leave the installed publisher configuration untouched.
3. Check that a simulated USB connection defers activation. Simulate disconnection. After the new runtime passes completion validation, inject a failure before confirmation. Verify the previous apps, original kit and monitor, queue integrity, file bytes, pairing and release of service holds. The updater itself stays upgraded.
4. Reboot the same virtual disk and check the recovered state. Offer the identical package bytes at a higher test revision with no fault injection. Verify confirmation, the new kit, matching live monitor file and the original recovery copy. Reboot again and repeat the data checks.

The lab uses service fixtures and a simulated USB controller state. It cannot qualify a physical monitor, public distribution or cloud upload.

## Preview 42.16 dev8 backup recovery

Use the same 42.15 base with the dev4 desktop as above. Keep the virtual Pi offline and use a disposable copy of the virtual disk.

1. Starting from the prepared dev6 sources, apply the two dev7 patches above, then [the dev8 patch](../dev8-kit.patch) at the staging root with `patch -p1 -F0`. Copy [protection.py](../../backup/protection.py) and [filen_transport.py](../../backup/filen_transport.py) into `src/installer/setup/protected/`. Use the matching dev8 desktop builder and updater sources. Rebuild in the order above, compare both packaged copies of the worker, and verify the package hashes before use.
2. In the first boot, upgrade the updater separately. Check the simulated USB hold and force the unconfirmed application update to roll back. Verify both old packages and the saved data, then confirm a higher signed test revision with identical new package bytes. Keep the upgraded updater installed through rollback.
3. Run the installed worker with a separate disposable queue and simulated Filen store. Back up one file, then simulate loss of confirmation just after the next edit reaches Current. Edit the source again. Persist the simulated store separately and restart the same virtual disk before retrying.
4. Verify that the boot changed and the saved profile, existing queue, partitions and sample files survived. Reopen the recovery queue. Compare the latest bytes in Current, both older copies in History and an unrelated file. Check SQLite integrity and zero pending versions. Finally replace Current with unrelated bytes in the fixture. A new edit must stay pending without disturbing the simulated store.

This procedure covers application rollback before new jobs are created. A downgrade with unresolved new writes and a real provider outage remain outside this test.

## Preview 42.16 dev9 update verification

Use the same offline 42.15 setup with the dev4 desktop and a disposable virtual disk. Disconnect the guest network and use only test data. Use separate directories for each signed offer.

1. Follow the dev8 staging steps through the dev8 patch. Apply [the dev9 patch](../dev9-kit.patch) from the staging root with `patch -p1 -F0`. Copy [worker.py](../../backup/worker.py) along with the two backup modules above. Build the helper, card kit, desktop and separate updater from the matching dev9 sources. Check all package digests and both supported kit inventories. Use a disposable test signing key in the lab.
2. Prepare the two application packages and their two rollback copies. The [signer](../../automation/sign_release.py) writes a v2 offer that names the exact required updater version. Give that offer to the old reader even under the v1 filename. Check for rejection without starting installation or recording an attempted revision. Upgrade the updater separately. The v2 offer should now reach the usual safety checks.
3. Verify the USB hold and deliberate rollback as for dev8. On the higher test revision, restart the simulated backup service during diagnostics, after it has opened the queue and answered the first check. Use the installed worker readiness code and a fresh service instance. Verify that the update reports recovery required. Run the next update cycle with downloads and package installation forbidden. Confirm only after the new worker answers both checks.
4. Restart the same guest disk. Verify the new backup worker again, then repeat the dev8 lost confirmation, later edit and conflicting destination checks across the restart. Verify partition identities, installation record, pairing, sample files and both queues.

The worker checks establish that the same service opened the local queue and answered at both checkpoints. Real USB behavior, continued cloud access and delivery of the separate updater still require supervised testing. The test harness triggers the next cycle directly.

## Preview 42.16 dev10 installation checks and backup history

Use the dev9 procedure above with the [dev10 kit changes](../dev10-kit.patch) applied last. Include the matching desktop builder and `firstboot/event_history.py` before packaging. Build the dev10 updater separately. Keep the original rollback packages and the original virtual disk throughout both boots.

1. In isolated service trees test the standard startup files, a disabled timer, a blocked update service and a conditional recovery service. Confirm that setup preserves local rules, fails safely on conflicting settings and keeps any pending migration record through a failed configuration. In the running guest check which service files the system loaded.
2. Verify that matching application versions alone cannot produce a successful update result. After rollback and upgrade, present the same signed offer again. Simulate a missing completion record, check for a blocked result and then run with the intact record. Check that neither path reinstalls packages.
3. On the second boot repeat the interrupted backup and unrelated-file conflict cases. Feed the resulting types of activity into the packaged dashboard and history reader with synthetic status files. Verify that a conflict appears as a problem and a safe-eject wait appears as the current activity. Check the paired summary separately with a temporary profile.

The lab uses simulated backup services and storage. This procedure does not connect to Filen or demonstrate live USB operation, delivery of the separate updater or a downgrade after new cloud writes.

## Private updates with USB connected in dev18.1

Run the [USB handoff tests](../../automation/test_usb_release.py) from the automation directory with `python3 -B -m unittest test_usb_release`. Use the private offline **arm** fixture for the complete installation. Keep the test updater, test signing keys and all sample disks out of releases.

1. Start with the dev16 apps and their original 42.15 card. Save the partition layout, sample drive contents, pairing, queue, setup receipt and recovery copy. Install the dev18.1 updater with its package hooks and keep the existing journal. Check the dev18.1 Link reader against the same signed dev18 file.
2. Model one DWC2 controller, its register status, the mass storage module and its removable drive in a temporary guest directory. Redirect only the simulated hardware paths in the test process. Run the installed monitor against that directory in a temporary service. Use the backup worker's actual pause socket and queue checks with a synthetic idle queue. Keep the release checks enabled.
3. Require a waiting result with media loaded. Simulate a host eject by clearing the test medium. Verify the updater still waits until the monitor issues a ticket and the simulated scan acknowledges that same ticket. Scheduled updates must still wait. Interrupt service preparation and recover without a reboot.
4. Check the exclusive ticket lock when the monitor stops. Model controller detach and module removal only when the simulated gadget stops. Require the normal storage exclusion checks during replacement. Deliberately fail the first signed trial after checking the local website challenge. Interrupt recovery cleanup, then finish it. Compare the previous apps, website, Guardian, drive, settings, pairing, recovery copy and queue.
5. Simulate the drive returning after recovery. Confirm that a loaded drive blocks another update. Eject it again before applying the next signed revision. Check the new files, restored services and returned drive. Reject a repeat installation and read the result through Link. Restart the same guest disk and verify the saved result and data again.

The simulated controller cannot prove how a real USB host, cable or power-saving mode behaves. This lab does not exercise an actual SSH login or Filen account.

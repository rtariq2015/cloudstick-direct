# Virtual Pi installation checks

Use these checks with the existing private, offline ARM test fixture. They require no laptop administrator access. Keep all test disks, launch scripts, serial output and simulated account data outside Git. Use only a verified new image and synthetic files. The helpers here do not boot a board, connect to a device or install packages.

## Before each boot

1. Verify the kit manifest, package versions and compressed image. Extract the boot files from that exact image into the private profile directory. Preserve hard links when copying the startup archive. Expanding the shared files exhausted guest memory before the first test could run.
2. From the private lab directory, run `python3 -B "$LAB/verify_profile.py" profile "$guest"`, where LAB points here and guest names the fixture directory. Check both launch profiles and the selected script. The guard compares the decompressed kernel, the reviewed board descriptions, CPU, memory, disk and isolation flags. Reject a changed device tree until the property differences have been examined. The 96 MiB limit guards the unpacked test archive.
3. Start only a powered-down copy. The guest runs `python3 -IB /p41/check_guest.py` from the test archive before assertions. It checks ARM64, the Zero 2 W model label, four online CPUs, usable memory, a 64 GiB virtual card and loopback-only networking.
4. Prepare 16 GiB of storage once. Shut down and byte-compare the copies before testing different outcomes. Run the main cases one at a time.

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

For the local tests, set `CLOUDSTICK_TEST_CORE_TREE` to the verified fresh11 package’s extracted installer directory. Run `python3 -B -m unittest discover -s "$LAB"` and use the existing Playwright environment for `check_inventory_page.py`. These tests exercise storage errors and website behavior with synthetic data and intercepted replies.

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

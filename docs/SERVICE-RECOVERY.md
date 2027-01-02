# CloudStick reliability review

## CloudStick dev24 and Link dev20.17 offline kit · 2027-01-02T12:28:06Z

The installer and updater used the same dev24 application files. The fresh image includes updater dev20.9. The upgrade test first moved the previous updater from dev20.8 to dev20.9. Only then did the Pi test the application update. Automatic software installs stayed off.

| Check | Verified result |
| --- | --- |
| Fresh Pi image | All three installation stages completed. Accounts opened on a 16 GiB test drive. The local website responded after restart. Wi-Fi recovery, the clock and reporting started. The installer also respected later opt-outs. |
| Interrupted update | The website required a password before the interruption. The recovery services restored the dev23 application, helper, site, Guardian and original settings. The failed offer could not run again. The updater itself stayed on dev20.9. |
| Completed update | A separate test offer installed dev24. Link could read the result after disconnect. A restart kept the completed update without replaying it. The checks compared the test drive, retained files, queue, earlier versions, website identity and permissions. |
| Laptop | A temporary package database with simulated dependencies accepted a fresh install, a dev20.16 to dev20.17 upgrade and an explicit dev20.16 restore. All 65 installed files matched after restoration. The sample profile survived. |
| Mixed versions | Six pairings covered the earlier, new and restored Link against both Pi versions. An older Link can show *Unknown* for a new Guardian warning. The new Link identifies the affected check. |
| Limits | The virtual network had no Internet access. The fresh reporting timer ran and returned *Unknown* for the offline check. No real Filen backup, public publishing, physical power cut, account login or live GitHub delivery was tested. |

### Reproducing the package check

From the project root, choose a new, absolute directory outside the checkout. The recipe runs unprivileged and checks all six packages against the [dev24 manifest](../release/dev24/SHA256SUMS). Use the dev23 recipe in a different new directory to reproduce the earlier package set. The installer patch applies only inside the temporary build folder. Do not edit the historical manifests.

```sh
python3 -IB tools/build_dev22.py "$HOME/cloudstick-dev24-check" --version dev24
(cd "$HOME/cloudstick-dev24-check/packages" && sha256sum --strict -c SHA256SUMS)
python3 -B -m unittest discover -s tests -p test_dev22_package.py
```

The [structured test record](PROJECT-STATUS.json) lists UTC observations under `development.dev24_offline_kit`. The final runs include 696 automated suite executions and 24 mixed-version checks. The packaged website also passed offline browser checks at widths of 390 and 1440 pixels. The ARM tests used an isolated four-core guest with a Pi Zero 2 W device tree, simulated USB and local release proofs. The lab materials and credentials are excluded from this source branch. The checked scripts reproduce the package checks only.

The first lab preflight expected an earlier package set and stopped before starting the upgrade. The corrected check used the two independently reproduced inventories. A busy-drive test had also counted polling delays from the verifier. The corrected test measures the updater’s own delay and still requires one minute-long wait, two idle checks and no installation while busy. Ruff passed. Bandit flagged the standard library subprocess import and fixed-argument process invocation at low severity. No shell expansion is used for these calls.

## What to combine first

**Decision for the local candidate, 2 January 2027.** Combine repeated observations and display rules. Keep independent recovery for the website, file copying, USB and updates. A stalled website should leave a backup running. There is no reason to add a permanent supervisor or remove a service solely to make the list shorter.

| Area | What can be shared | What must stay independent |
| --- | --- | --- |
| Home, Link and website | One definition of a current Guardian result. Read related service states together. | Show the schedule, completed check and last verified file transfer separately. |
| Setup and updates | Reuse package metadata parsing. Consider streaming large files during verification. | Recheck each package identity, release authorization, compatibility and recovery copy before changing files. Preserve the user's off switches on upgrades. |
| Filen | Reuse unchanged counts for the progress display only after testing invalidation. | Check the queue, locks and contents again before an upload, pause, restart or rollback. |
| USB | A single parser could identify the drive across Link and Pi helpers. | Eject, reconnect, restart and update require different checks. A display reading never grants permission to write or remount. |
| Wi-Fi, clock and remote access | Give the Wi-Fi tools the same vocabulary for signal, connectivity and outages. | Keep internet loss separate from a lost radio connection. Keep time checks, driver recovery and permission to restart separate. |
| Startup and recovery | Prefer the existing service manager's limited retry and timer features. | An intentional stop stays off. A missing reading alone must never force a reboot or repeat setup. |

### Changes tested locally

- [Guardian](../device/cloudstick-os/health/guardian.patch) adds seven fixed findings to its existing, private report. It still records one small file atomically. This adds no daemon or database. The combined check distinguishes website response, password protection, clock, Wi-Fi, Filen service, Tailscale and optional public access.
- [Home and Link](../device/cloudstick-os/readings.py) use the same freshness rules as the [candidate website](../device/cloudstick-os/health/build.py). They check the current boot, the last run and an age limit of five minutes when the status is read. Reporting can flag missing or old evidence even while the schedule is enabled. Timers and file safety rules are unchanged. Older successful exits without findings show “Run finished” in the new Link.
- Website diagnostics request the service states once per refresh. A redundant Tailscale row becomes the Guardian result. The other 16 results matched the previous implementation in all 256 active or failed combinations of the eight original units. Separate requests from different apps still read current service status.
- The [historical build recipe](../tools/build_dev22.py) restores the previous reader and login sources in its private copy only. This keeps development work out of old releases. All six checksums for each of dev22, dev22.1 and dev23 matched the original manifests. Those builds intentionally exclude the new behavior.

### Measurements and next decisions

| Measurement | Before | After | What the comparison means |
| --- | ---: | ---: | --- |
| Website commands per diagnostic request | 16 | 8 | Implemented in the candidate. Count of calls with scripted replies, including nine service state calls reduced to one. |
| Read metadata for two local dev23 packages | 23.16 ms | 8.02 ms | Prototype. Six separate calls versus two combined calls with the same three fields. |
| 100 unchanged progress reads of 10,000 jobs and 1,000 fault records | 42.46 ms | 0.56 ms | Prototype with synthetic in-memory SQLite data. No production caching. |
| Peak Python allocation while hashing a 16 MiB fixture | 16.00 MiB | 0.26 MiB | Prototype comparing whole-file and streaming reads. Identical digest. |

The timings are laptop medians of 11 alternating trials. Memory is a single Python allocation measurement. These are estimates for small operations, not total installation time, real Pi memory use or backup throughput. Measure real workloads before changing protected paths. The first follow-up should test a single metadata read in [package verification](../device/cloudstick-os/automation/device_update.py) against malformed, duplicate and unexpected fields. For [backup progress](../device/cloudstick-os/backup/protection.py), test concurrent writers, transaction rollback and connection replacement before reusing any displayed count. For the [USB checks](../device/cloudstick-os/automation/usb_release.py) and [restart guard](../device/cloudstick-os/recovery/restart_guard.py), compare decisions from both implementations before sharing parsing code.

### Verification and limits

The isolated runs covered 542 automated tests. Link contributed 193, Home and Pi communication 131, reporting 11, setup and packaging 47, Wi-Fi and radio 61, USB monitoring 31, and backup pauses and updater safeguards 68. The 256 comparisons are part of the reporting suite. Chromium separately showed the warning and file list at widths of 390 and 1440 pixels. Tests used isolated accounts, synthetic files and mocked services.

The independent source review found three cases to fix. An unknown public route now remains unconfirmed, existing failures stay visible to older Link versions, and an SSH alias no longer loses unrelated readings. The reviewer checked the corrections. An expanded test also caught an empty history on a new device. The final suite passed with that case included. Ruff reported no findings on the selected files. Bandit identified two new low-severity notices on the local builder's fixed patch command and import. It runs without a shell in a temporary directory against a pinned base.

The first offline boot lacked the system bus used to read service state as a normal user. With that fixture corrected, the ARM64 guest verified setup defaults, a website failure, interrupted reporting and recovery. The follow-up confirmed an unknown route stays unverified. After a virtual restart, the timer ran automatically, a missing history was handled, an earlier success was withheld until a fresh run and an explicit opt-out stayed off. Automatic installations stayed off throughout. The guest used the dev23 image, a simulated setup completion, real service scheduling, synthetic sensors and dummy clock and Wi-Fi actions. No external network was attached. This covers the reporting path only. It cannot verify live public routing, a real upload, physical USB behavior or an entire fresh installation.

Run the focused test from the project root with `python3 -IB device/cloudstick-os/health/test_reporting.py`. To reproduce historical packages, use `python3 -IB tools/build_dev22.py /absolute/new/directory --version dev23` and check the original manifest. The candidate builder emits test templates only. Pair the reviewed Guardian, website, Home and Link in a versioned test kit before any future release. Confirm upgrade and rollback preserve existing settings. No software was installed on the working Pi or laptop in this review.

## Earlier dev23 baseline

**2 January 2027 · Local review of the dev23 kit and Link dev20.16**

Keep the website, storage, backups and updates independent. Give them one shared way to tell Home and Link what happened. A website problem should leave backups running. A missing status report should trigger a check of reporting first.

## What the 17 rows mean

The website asks about eight distinct services and timers in nine rows. Another eight rows check outcomes or settings. The page does not measure how many programs are running.

| Website rows | What they check | Proposed display |
| --- | --- | --- |
| USB gadget, USB refresh timer, last USB refresh | Drive availability, schedule and most recent refresh | Drive ready, busy, safely ejected or needs attention |
| Website, local website, public website | Process, local response and latest public sign-in challenge | Separate local access and public access. Show the age of the last public check. |
| Tailscale, Tailscale agent, Funnel endpoint | Two queries for the same service and a separate check of the public route | Read the service once. Keep the route check separate. |
| Wi-Fi manager, Wi-Fi connection, internet | Network software, radio connection and internet availability | Distinguish a lost Wi-Fi connection from a provider outage. |
| Guardian timer, automatic recovery | Check schedule and a recovery setting | Show whether the last check ran and what it found. |
| Clock timer, HTTPS clock | Schedule and clock accuracy | Warn only when the time check is overdue, unreliable or wrong. |
| SSH | Remote login availability | Respect an intentional off setting. |

The 17 rows do not establish that a file reached Filen. Keep the last verified file transfer separate from “backup worker running.” Keep public sharing optional. A public password challenge alone does not prove that a user can download files.

## What already recovers

| Part | Existing design in the reviewed artifacts | Recommendation |
| --- | --- | --- |
| Website and Filen | The fresh core website unit and generated Filen unit have their own restart delays. Each allows three starts per five minutes, including the first. | Keep separate limits. After a restart check the page or backup progress before reporting recovery. Do not stack another restart loop on top. |
| USB | The gadget setup runs once. The monitor watches for safe transitions and has crash recovery. A separate timer refreshes the read-only view. | Preserve the captured eject, identity checks and lock. Never force a remount because a report went stale. |
| Guardian and status collector | Both run periodically. Guardian checks several functions. A separate unprivileged collector records changes for Link. | Share one timestamped result format. Keep the observer unprivileged. Check reporting independently if it stops. |
| Wi-Fi | The controller can request a rescan. A separate privileged job can consider a restart after ten minutes of confirmed loss when armed. A driver reset feature has its own opt-in. | Keep the safe eject, backup, update and restart guards. A failed internet probe by itself never warrants a reboot. |
| Clock, backup inventory and maintenance | Clock and inventory checks run periodically. The maintenance socket can start its service on demand. | Keep schedules independent. A finished task can be healthy while inactive. |
| Updates and setup | Boot recovery jobs require an interrupted update record. Installation steps and manual actions run when requested. | Preserve transaction recovery and explicit off settings. Never repeat an installation because a status request timed out. |

This is a package review. The running Pi was checked separately for Guardian reporting only. The fresh core and setup helper include different copies of some files. The core website policy above comes from the fresh installation payload. A full live service inventory and crash testing remain unverified.

## What the tests found

1. **A successful check can contain a warning.** In a simulated failure, [Guardian](../installer/guardian-r3/payload/opt/cloudstick-guardian/guardian.py) reported a failed website and returned normally. Given a normal exit, the [collector](../device/cloudstick-os/firstboot/diagnostic_agent.py) returned “Passed.” That means the check ran. Show “Check completed · Website needs attention” when a check reports a problem. The simulated failure is not evidence of a website outage on the Pi.
2. **The old result can outlive the check.** The collector validates a completed run for five minutes. The [history](../device/cloudstick-os/firstboot/event_history.py) stores a quiet heartbeat about every 15 minutes. [Link](../device/cloudstick-os/laptop/remote.py) accepts that heartbeat for 20 minutes. With collection stopped, a simulated pass still displayed after 19 minutes 59 seconds. At 20 minutes it changed to “No recent report.” A shorter timeout alone would create false alarms on healthy devices.
3. **The website can ask fewer questions.** An in-memory prototype reused the approach in the [desktop reader](../device/cloudstick-os/readings.py). Nine status calls became one. The entire simulated diagnostics request used eight commands instead of 16 in the clock-synchronized, sharing-off fixture. All 17 rows matched across 256 combinations of eight active or failed units. A duplicate unit identifier was rejected. These are command counts, not measured speed or battery savings.

## Recommended order

1. **Correct the reporting first.** Track the schedule, last completed check, findings and sample age separately. Show “Checking” alongside the previous result and its age. Keep current-boot freshness in temporary memory-backed storage with a monotonic timestamp. Continue writing only meaningful changes and bounded history to the SD card. If timing or identity is uncertain, show “Unknown.” Never act on dashboard data.
2. **Consolidate duplicate work.** Reuse the existing bounded reader with an explicit set of units. Keep independent outcome checks. An unavailable or malformed reply must never turn green. Keep older Link versions compatible and label legacy results as check completion only.
3. **Recover one component at a time.** Use the existing service manager first. A separate check may flag missing reports, but should only request a new sample when reporting is expected, enabled and idle. Respect deliberate stops, busy storage, upgrades and existing retry limits. Confirm recovery with a fresh functional check. For repeated failures, show the problem and one clear next step. Never use dashboard reports to grant privileges, enable remote access or start public sharing.
4. **Prove it on a disposable Pi.** Verify first boot and a normal reboot with automatic installs off. Stop the collector, simulate a hung page, interrupt a backup, lose internet while Wi-Fi is healthy, and test a prolonged Wi-Fi outage with USB busy. Check that stopped features remain off, false success expires, and recovery never loops. Compare CPU, memory, command counts, SD writes and time to recover using the same workload. Retain the previous packages and verify rollback before deployment.

A service that crashes and one that stops responding need different checks. The [systemd service manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) explains crash restarts and watchdog notifications. The [timer manual](https://man7.org/linux/man-pages/man5/systemd.timer.5.html) explains why another timer tick leaves an active job alone. Keep [start limits](https://man7.org/linux/man-pages/man5/systemd.unit.5.html) and check [what the user can actually do](https://sre.google/sre-book/monitoring-distributed-systems/).

## Evidence and limits

- The supervised repair recorded four scheduled readings. The timer was active, registered for startup and Link showed “Passed.” No reboot or new transfer was attempted. See the [dated project record](PROJECT-STATUS.json).
- The offline suites passed 176 tests. Wi-Fi and radio contributed 61, USB monitoring 31, backup activity and pausing 12, update hooks and USB release 56, and event history 16. Run each group with Python unittest in its module directory with the installer setup folder on the import path. Two groups initially lacked that path and passed after correction.
- The diagnostic comparison used fixed simulated responses. Its first matrix fixture accidentally marked Tailscale down for any failure. Correcting that fixture produced the 256 matching comparisons above. A separate decision-only exercise covered 26 examples including stale data, disabled features, conflicting files, unavailable internet and exhausted retries. These examples made no system calls to repair anything.
- An independent read-only review identified the reporting and freshness issues. The collector and history code matched the saved dev23 desktop package, and the Link reader matched the dev20.16 package. These findings describe local source and simulations. The prototype remains separate from the application. No new software was installed or published by this review.

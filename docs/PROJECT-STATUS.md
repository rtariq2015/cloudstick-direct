# CloudStick Direct project status

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-27T12:36:56Z (UTC). **Milestone:** Preview 42.8 passed fresh setup and interruption recovery on the virtual Pi.
**Overall status:** Three fixes tested locally. Independent review of this unsigned build is next. Hardware testing, upgrades and unattended use remain on hold.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `65eff17e05e1e4c3d65305f57f61457ec2088e90` — Documentation baseline. PR 12 tracks the Manager branch separately. The local preview has its own checksums. |
| Current branch / PR record | `rtariq2015/cloudstick-project-guide`; [PR #12](https://github.com/rtariq2015/cloudstick-direct/pull/12) OPEN / DRAFT → main |
| Active tasks | Independent review of the local Preview 42.8 build is pending |
| Completed tasks | Recovered unfinished SSH changes in the tested cases; Checked laptop and Pi setup decisions against account access; Ran normal and interrupted virtual installations and restarts |
| Remaining tasks | Review the tested artifacts; Obtain separate approval before any spare-card trial; Qualify signed upgrades and recovery separately |
| Source reconciliation | The preview was tested offline. The installed version and current health of any physical device are unknown. |
| Automated test results | Preview 42.8 application tests including the Qt journey: 496 passed / 1 skipped; Separate tooling checks: 15 passed / 1 skipped; Shell tests: 23 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | Independent 42.7 review, kit digest (8625d91): Three findings informed the current fixes; CodeRabbit and Pullfrog, Manager draft (4dc2235): CodeRabbit skipped the draft. No Pullfrog run, workflow or formal review was reported for its current commit. No product approval for 42.8. |
| Outstanding defects and blockers | Independent review pending; First readiness check stopped once before passing on the same boot; No signed upgrade or rollback qualification; Files can still change during a USB write |
| Raspberry Pi modified? | **No** — Only disposable virtual cards were used for this work. |
| Required owner approvals | Owner decision on the independent product review; Separate approval for merge or physical actions |
| Exact recommended next action | Review the matched 42.8 kit and unbooted image, including interrupted SSH changes and when Accounts unlocks. |
| Suggested owner prompt | Run the independent security and data integrity review of Preview 42.8 using the local kit and image. Leave the physical Pi and cloud accounts unchanged. |
| Attempt budgets | One repeat of the first readiness check passed. One image correction followed the SSH socket finding. Fresh virtual tests covered the corrected image. Earlier limits and decisions still apply. |

**Development status and device health are separate.**
Operational evidence is a **non-live snapshot from 2026-12-07T02:24:21.624665+00:00**; current device health is unknown outside those observations. No automated live collector, reporting refresh service or external device control is enabled.
Historical physical user observations, simulation/disposable tests, source/configuration metadata and unverified claims are distinct evidence classes. No new hardware qualification is implied.

Read [structured JSON](PROJECT-STATUS.json) for individual metrics, freshness/unknown values and reviewer SHAs; [next steps](NEXT-STEPS.md), [changelog](CHANGELOG.md), [known issues](KNOWN-ISSUES.md), [deployed evidence](DEPLOYED-BASELINE.md) and [integration assessment](STATUS-INTEGRATION.md) for detail.

Use the branch recorded above for current documentation; merged PRs remain historical records. Resolve the reporting commit from GitHub file history; its own SHA is not embedded in itself and no follow-up commit is made only for self-reference.

<!-- project-status-summary:end -->

## Preview 42.8 test record

This branch contains the project guide. [Pull request 12](https://github.com/rtariq2015/cloudstick-direct/pull/12) tracks the separate Manager code. The tests below used a local build identified by its checksums. The [prior report on main](https://github.com/rtariq2015/cloudstick-direct/blob/65eff17e05e1e4c3d65305f57f61457ec2088e90/docs/PROJECT-STATUS.json) preserves the earlier test counts, decisions and reviews.

1. **Remote login after an interruption.** Setup records whether SSH was already running before changing it. A one-boot permission and a service cleanup step protect an unfinished start. The next boot can finish cleanup without repeating storage setup. A warning remains if CloudStick cannot confirm recovery. The image preserves both remote login settings at first boot, including the separate socket that can listen for a login.
2. **Manager on the laptop.** The checklist and Continue button use the current installation checks. Missing or damaged records cannot unlock the next step using a previous result.
3. **Setup on the Pi.** The panel and Home check the same completion evidence as account setup. They distinguish a running installation from one that stopped and retain the SSH warning even after another error.

Offline ARM emulation with a virtual USB controller, synthetic files and substitutes for online dependencies. No physical Pi, cloud transfer, signed upgrade, rollback or real power cut was tested.

| Application checks | Passed | Skipped | Finished (UTC) |
| --- | ---: | ---: | --- |
| Pi desktop | 181 | 0 | 2026-12-27T11:58:27Z |
| Card | 17 | 0 | 2026-12-27T11:58:28Z |
| Backup | 82 | 0 | 2026-12-27T11:47:56Z |
| Graphical backup | 29 | 0 | 2026-12-27T11:48:18Z |
| SD setup | 109 | 1 | 2026-12-27T11:49:11Z |
| Manager diagnostics | 16 | 0 | 2026-12-27T11:48:21Z |
| Qt journey | 16 | 0 | 2026-12-27T11:47:57Z |
| Updater | 46 | 0 | 2026-12-27T11:48:21Z |

The application count comes from eight Python suites run with `python3 -B -m unittest`. The SD suite used the matching helper and core packages. The one skipped case requires administrator access. Overlapping checks are excluded from the total.

Additional checks covered five Manager checklist cases, ten Qt stages, twelve comparisons between the Pi and Manager, four failures during recovery, a GTK handoff to Accounts and fifteen storage preservation cases. All used synthetic data. Separate tooling checks passed 15 tests with one skip, 23 shell tests and two offline browser layouts. ShellCheck reported zero findings in the selected files. Ruff reported 20 findings against 21 previously, with no new finding. Bandit reported 32 low and two medium findings in the main comparison. The two additional low findings concern the subprocess import and a read-only call using fixed arguments without a shell. The separate preset test added two similar low warnings for invoking systemctl against a temporary directory.

The virtual Pi ran in `qemu-system-aarch64` with networking off, a 64 GiB virtual card and a 16 GiB drive. One prepared card was copied and compared byte for byte before separate normal and interrupted installations. The normal run kept the existing SSH process, reached Accounts and started Guardian’s timer, the USB monitor and local services. After a restart the same drive and setup records remained in place. The local website returned the expected responses. A separately installed updater without configuration stayed disabled.

An earlier image exposed a startup issue. After an interrupted installation, the SSH service was off but a separate socket was still listening. Its startup link predated the installation. The replacement image uses [systemd preset rules](https://manpages.debian.org/trixie/systemd/systemd.preset.5.en.html) to preserve the initial settings for both units. A disposable control reproduced the default behavior and checked all four combinations of enabled and disabled units. The fresh boot test checked both paths without first changing them.

An earlier readiness check stopped once before confirming the drive. Repeating the unchanged check on the same boot succeeded. The exact cause remains unknown. The final tests allowed up to 45 seconds for the read-only mount. The first check succeeded during setup. On the next boot the mount was ready on the second check. The lab deliberately disabled the printer service. Its socket and path reported failures outside the CloudStick checks.

The interrupted run stopped the installer immediately before it could mark setup complete. SSH returned to off with no listener or pending start. Accounts stayed locked, including after reboot. The checks covered drive size and identity plus setup record checksums. They do not establish the integrity of every byte in a physical drive.

Two additional stops exercised queued and accepted SSH starts. A third omitted immediate cleanup to check the next boot. SSH stayed blocked and cleanup finished without repeating setup. These three checks used a separate test image with the same installer package before a desktop import correction. The final desktop was used in the full installations and their restart tests.

| Local artifact | SHA-256 |
| --- | --- |
| Kit manifest | `49e4d49e063211dbb117f043fe35ce2c33296895026a2cc7024765226ef7ce75` |
| Compressed test image | `8959dc4b7ca7f0899d5dfb2cb0452153014c3bc7352fbb6b98c20842557144eb` |

The [structured report](PROJECT-STATUS.json) includes the remaining package hashes and individual test times. These checksums identify local artifacts and do not authorize an upgrade.

## Focus now

Review the matched 42.8 kit and unbooted image, including interrupted SSH changes and when Accounts unlocks. See [next steps](NEXT-STEPS.md).

## Completed work and component status

The following tables describe earlier work. Use the preview record above for the latest results.

| Component | Status and established work | Remaining scope / evidence limit |
|---|---|---|
| Source recovery/publication | **Completed:** 49-file source consolidation; provisional PR2 accepted and merged. Thirteen original-board source corrections installed; one installer correction published. | Historical reconciliation of all 49 originals is not a fresh whole-device inventory. |
| Website/auth/navigation | **Implemented; dated operation observed:** protected public listener, local administration boundary, navigation, diagnostics, themes and file browsing. Authenticated navigation succeeded December 6. | Fresh hash is accepted private-configuration variant `82a10da7…`; private configuration was not reread. UI version labels do not prove Git version. |
| Downloads | **Implemented; narrow physical observation:** individual PDF length/markers and one-file ZIP CRC/equal contents passed at `2026-12-06T15:15:16.646537Z`. Input and observed-change guards installed. | No host-original comparison, semantic PDF rendering, concurrent-write/interruption qualification or snapshot guarantee. Additional ZIP header-error finding below. |
| HTTP/resource protection | Local cooperative600s public-request candidate and explicit processing/output caps; existing15s input/idle and ZIP phase limits retained. | ONE fixed review pending; NOT deployed. Old full-HTTP2/2 exhausted; separate implementation1/1 consumed, no automatic fix cycle or exact wall-clock closure claim. |
| Gadget/refresh/mount | **Implemented; dated observation:** writable gadget and active refresh timer; USB controller reported configured. | Pi locks/read-only remounts do not exclude host writes. No fresh image, filesystem-content or mount-integrity examination occurred. Preserve connected/writable normal operation. |
| Funnel/remote boundary | **Implemented:** public authentication on protected listener; public maintenance POST refused; local controls have origin/host/token checks. Historical configuration evidence points Funnel at protected listener. | No fresh route/authentication configuration audit. Unauthenticated local listener must remain local. Challenge reachability alone is not authenticated application success. |
| Guardian/Wi-Fi/probe | **Implemented; accepted corrections installed:** eligible-profile selection and bounded trial/rollback accounting. Timer observed active. | Real failover, rollback under network failure and captive-portal recovery remain unqualified. Saved-profile handling is not automatic captive-portal login. |
| Clock | **Implemented; dated service evidence:** HTTPS observations, agreement/offset checks, status publication; timer active. | Two clock source files lack fresh hashes. Timer/service success does not establish current clock accuracy or failure recovery. |
| Maintenance/socket/permissions | **Implemented:** separate account/socket, authentication, bounded job execution and overlap protection; accepted source-install receipts. | Fresh service inactive/socket listening. Protected source not freshly hashed; no runtime job tested. Installer leaves repair unprovisioned; deployed credential configuration was not inspected. |
| Historical backup/recovery | **Historical physical PASS:** V0.3.1 disposable backup/restore; V0.4 FAT reconstruction; subsequent V0.5/V0.7/V0.8.1 physical fixtures/rehearsals. | These are real completed results within their dated scopes, not current Backup V1 end-to-end acceptance. |
| Historical expansion | **Historical owner-reported PASS:** V0.9 emergency-copy/candidate work and V1.0 one-time production 4→16 GiB expansion. | Not a general resize feature or acceptance of current restoration/activation code. No actual power-loss qualification established. |
| Backup V1/catalog/publisher | **Implemented; synthetic validation and installed corrections:** transaction ownership, receipt order, catalog comparison and status publishing. | Current release’s complete physical backup/recovery flow remains unverified. Historical product catalog count zero is separate from emergency/recovery copies. Current catalog contents unknown. |
| Restoration/activation | **Implemented candidate construction; activation disabled/reference-only.** Candidate checks and activation/rollback fixtures exist. | Current fixed-16-GiB reconstruction plus activation integration lacks end-to-end acceptance. Reference atomic-exchange tests do not prove production activation or power-loss behavior. |
| Desktop/installer/dependencies | **Partial:** fresh-device preparation/commissioning and staging safeguards implemented; desktop startup guard present. | Full desktop transition imports uncaptured helpers. Fresh-device installation unqualified; existing-device upgrade unsupported. Dependency evidence does not authorize installation. |
| Status/tests/reviews | Consolidation complete; 135 local tests passed/1 root-only skip; 49 payload files read. | Source review, local tests and historical physical work remain separate evidence. Historical bot reviews are not fresh approval. |

## Historical physical work already completed

Dated owner-reported results, not newly rerun or blanket current-version acceptance.

| December 2 milestone | Already completed result | Evidence |
|---|---|---|
| V0.3.1 | Physical disposable backup/restore: 5 files, byte-identical restore, original unchanged. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7355385156) |
| V0.4 | Physical 256 MiB reconstruction: 5 files / 3 directories, FAT metadata and failure rejection. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7355977000) |
| V0.5 | Physical disposable activation/rollback, 4 interruption boundaries; no real power loss. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7356471703) |
| V0.6/V0.7 | 32 abrupt-child fixtures; dummy-systemd mask/restore and 9 partial-mask cases. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7356677881) |
| V0.8.1 timer | Physical disposable timer-order test after V0.8 stopped safely. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7358355943) |
| V0.8.1 rehearsal | Actual offline rehearsal restored services/original identity; no image-content hash or power-loss test. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7358861349) |
| V0.9 preparation | Emergency 4 GiB copy byte-identical; separate copy repaired; 16 GiB candidate prepared. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7360948776) |
| V1.0 expansion | One-time production 4 → 16 GiB expansion/services restored; original retained. | [Owner record](https://github.com/rtariq2015/cloudstick-direct/issues/1#issuecomment-7361592810) |

## Evidence boundaries

Connected/writable USB remains required, with residual consistency risk. Full-request HTTP attempts 2/2 stay exhausted. Historical labs are completed work, not an automatic test queue. New application/Pi/hardware operations require applicable bounded owner scope.

Fresh metadata:43hashes accounted for, 6 protected not retried.13 selected units nonfailed is not global health. Local135 passed / 1 skipped does not establish current real backup/restore, power-loss, fresh installation or a coherent snapshot.

[File coverage](BASELINE.md), [tests/history](TESTING.md), [findings](KNOWN-ISSUES.md), [chronology](CHANGELOG.md). Earlier candidate/approval descriptions are dated history, not current queues.

# CloudStick Direct project status

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-27T12:53:38Z (UTC). **Milestone:** Preview 42.8 independent security and data integrity review complete.
**Overall status:** Hold upgrades and unattended use. The review found one high and three medium issues. A supervised spare-card trial is conditional and has no approval yet.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `55a0f1a639dbf15562b39364586c59bc056b8369` — Last verified documentation commit. The local application is identified by the separate kit and image checksums. |
| Current branch / PR record | `rtariq2015/cloudstick-project-guide`; [PR #12](https://github.com/rtariq2015/cloudstick-direct/pull/12) OPEN / DRAFT → main; [PR #13](https://github.com/rtariq2015/cloudstick-direct/pull/13) OPEN / DRAFT → main |
| Active tasks | Awaiting owner decision on corrections |
| Completed tasks | Verified the kit and image; Reviewed the packaged implementation independently; Reproduced four findings in isolation |
| Remaining tasks | Protect a user pause and preserve Guardian; Refresh the laptop and Home status checks; Verify a corrected build and review it before moving forward |
| Source reconciliation | The preview was tested offline. The installed version and current health of any physical device are unknown. |
| Automated test results | Review suites with corrected fixture: 226 passed / 1 skipped; Earlier build, overlapping coverage: 496 passed / 1 skipped |
| CodeRabbit / Pullfrog / independent reviews | Independent 42.8 review, kit manifest SHA-256 (49e4d49): One high and three medium findings confirmed in simulation; Manager draft (4dc2235): CodeRabbit skipped the draft. No Pullfrog run or formal approval reported; Earlier documentation draft (55a0f1a): Prior guide review covered documentation only. CodeRabbit skipped the draft. No Pullfrog run or formal approval reported |
| Outstanding defects and blockers | Update recovery can request a restart after the user has paused backup; A final cleanup error can disable the Guardian timer even though setup has recorded success; A failed connection or monitoring check can leave Continue available from an earlier success; Home can hide the SSH recovery warning if preferences are unfinished or unreadable; Temporary SSH warning during cleanup; Signed upgrade and rollback unverified |
| Raspberry Pi modified? | **No** — Offline review and simulations only. No current device health check. |
| Required owner approvals | Local corrections and virtual tests; Separate permission for a physical trial or a merge |
| Exact recommended next action | Fix the four findings on a local candidate, starting with the Filen pause. Repeat the failure cases and the virtual Pi restart checks before any physical trial. |
| Suggested owner prompt | Fix the four Preview 42.8 review findings, correct the temporary SSH warning and test the next preview on the virtual Pi. Leave the working card and live accounts unchanged. |
| Attempt budgets | The independent review completed once. One storage case passed after its core fixture was corrected. Existing limits and earlier receipts remain in force. |

**Development status and device health are separate.**
Operational evidence is a **non-live snapshot from 2026-12-07T02:24:21.624665+00:00**; current device health is unknown outside those observations. No automated live collector, reporting refresh service or external device control is enabled.
Historical physical user observations, simulation/disposable tests, source/configuration metadata and unverified claims are distinct evidence classes. No new hardware qualification is implied.

Read [structured JSON](PROJECT-STATUS.json) for individual metrics, freshness/unknown values and reviewer SHAs; [next steps](NEXT-STEPS.md), [changelog](CHANGELOG.md), [known issues](KNOWN-ISSUES.md), [deployed evidence](DEPLOYED-BASELINE.md) and [integration assessment](STATUS-INTEGRATION.md) for detail.

Use the branch recorded above for current documentation; merged PRs remain historical records. Resolve the reporting commit from GitHub file history; its own SHA is not embedded in itself and no follow-up commit is made only for self-reference.

<!-- project-status-summary:end -->

## Preview 42.8 independent review

| Priority | Area | What can happen | Required check |
| --- | --- | --- | --- |
| High | Filen pause | Update recovery can request a restart after the user has paused backup. | Keep the latest user choice through an update, its cancellation and a restart. A paused backup must stay stopped. |
| Medium | Guardian | A final cleanup error can disable the Guardian timer even though setup has recorded success. | Keep the timer consistent with the saved result. Repeat cleanup and check Guardian after restart. |
| Medium | Laptop Manager | A failed connection or monitoring check can leave Continue available from an earlier success. | Require a fresh successful installation check after a connection failure. |
| Medium | Pi Home | Home can hide the SSH recovery warning if preferences are unfinished or unreadable. | Show the warning even when preferences cannot load. Check the setup panel and Home together. |

The reviewer inspected the packaged code read-only. The coordinator reproduced all four findings with synthetic data and simulated services. No real upload, device connection, power cut, signed upgrade or physical recovery was attempted.

**What passed** · All 258 kit files matched the manifest. Five packages, the compressed and expanded image, 247 embedded product files and the permissions on 302 image entries checked out. The review used local checksums, read-only filesystem inspection and isolated Python, Qt and GTK checks.

The review covered 227 standard cases. 226 passed, including the corrected test fixture, and one administrator-only case was skipped. Additional failure simulations reproduced the findings. The earlier 496 application passes and seven virtual stages are separate build evidence. Do not add these counts together. The review suites covered 71 backup, 46 updater and 110 installation cases. One case first used helper files instead of the required core files. It passed after all 30 fixture files were compared with the packaged core.

A separate usability check caught a brief false alarm. During successful setup both displays can report that SSH recovery is uncertain while cleanup is still running. Accounts stayed locked. The Pi cleared the warning on the next refresh. Keep a genuine recovery warning visible if cleanup fails.

A supervised test is suitable only for gathering evidence on a spare card with synthetic files, a local screen, an isolated network and updates off. Stop if a recovery warning appears. Keep the working card untouched. Separate owner approval is required.

The reviewer checked the local kit at 2026-12-27T12:47:07Z. See [build identities](#preview-428-test-record) and [review details and times](PROJECT-STATUS.json). The test record below predates the independent review.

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

Fix the four findings on a local candidate, starting with the Filen pause. Repeat the failure cases and the virtual Pi restart checks before any physical trial. See [next steps](NEXT-STEPS.md).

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

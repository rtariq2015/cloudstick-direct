# CloudStick Direct project status

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-09T22:58:51.613561Z (UTC). **Milestone:** Step 148A-Live - laptop SSH context recovered; device network unreachable.
**Overall status:** Owner-approved laptop-only agent registration recovery succeeded: readiness ready with existing identities. Two bounded distinct Pi route attempts failed before SSH authentication (private timeout; local no route). No remote commands, enrollment, readings or live screenshots. Target calls stopped; no manager defect established.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `7a546e8286901409ef7923d6d34802ca0c25dcc4` — Last verified report baseline before this reporting-only update; application source remains b8f478b. Containing publication SHA resolves from Git history/PR metadata. |
| Current branch / PR record | `rtariq2015/cloudstick-direct-manager`; [PR #12](https://github.com/rtariq2015/cloudstick-direct/pull/12) OPEN / DRAFT → main; [PR #7](https://github.com/rtariq2015/cloudstick-direct/pull/7) CLOSED / MERGED → main; [PR #6](https://github.com/rtariq2015/cloudstick-direct/pull/6) CLOSED / MERGED → main; [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) CLOSED / MERGED → main; [PR #4](https://github.com/rtariq2015/cloudstick-direct/pull/4) CLOSED / MERGED → main; [PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3) CLOSED / MERGED → main; [PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) CLOSED / MERGED → main |
| Active tasks | Finish sanitized report publication, then stop target work at exhausted two-route failure budget. |
| Completed tasks | Owner accepted Step 147B appearance; approved themes and icons preserved exactly.; Guided registration, discovery/manual fallback, independently verified host identity, persistent routes and explicit connection, compatibility and monitoring checks reuse existing backends.; 38 new integration tests; canonical suite: 657 passed and one expected root-only skip across 658 cases; 192 additional legacy passes; 28 actual synthetic Light/Dark captures.; Independent code PASS and actual visual PASS; no blocking findings or required corrections. |
| Remaining tasks | Pi power/network availability and a newly bounded attempt allowance are required before resuming live qualification. |
| Source reconciliation | Two failed transport attempts, zero established SSH sessions or remote commands. No current Pi identity, measurements or deployed-source equivalence verified. |
| Automated test results | Historical pre-live: Step 148A canonical suite including 38 new integration tests: 657 passed / 1 skipped; Historical pre-live: Additional legacy modules: 192 passed / 0 skipped; Historical pre-live: Retained identical-source tooling: 16 passed / 0 skipped; Historical pre-live: Bats contracts: 9 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | Updated Step148A-Live routine report/privacy check (7a546e8): BLOCKED on three stale current statements. Coordinator corrected exactly those nonfunctional strings and verified reporting consistency/privacy; formal verdict retained, no independent reacceptance or live/code/visual/hardware acceptance claimed. |
| Outstanding defects and blockers | LIVE-AUTH-01 resolved for local context; Pi key authentication remains untested.; LIVE-NET-01: private route connect timeout and previously configured local route no-route failure. Two failed operations retained; no further automatic target calls. |
| Raspberry Pi modified? | **No** — Two connection attempts, zero SSH sessions and zero remote commands in Step148A-Live. No Pi files, services, networking or patient/QA/credential content accessed or modified. |
| Required owner approvals | One-setting laptop recovery approved and completed. Original read-only qualification scope retained, but the two-failure target budget is exhausted; no network/service/key repair is authorized. |
| Exact recommended next action | Owner checks that the Pi is powered and connected to its expected network. Stop target calls after the two distinct failed routes; do not restart services, change networking, unlock/add keys or repeat requests automatically. Resume requires a confirmed state change and a newly bounded attempt allowance; prior failures remain recorded. |
| Suggested owner prompt | The Pi is powered and connected again. I authorize a fresh bounded connectivity check within the original read-only restrictions; preserve both previous failures. |
| Attempt budgets | Recovery package one attempt completed. Target route failures 2/2 retained; stop. No manager corrections. Initial timestamp correction 1/2. Updated report review2 BLOCKED on three stale sentences; exact copy correction1/2, no third review or budget reset. |

**Development status and device health are separate.**
Operational evidence is a **non-live snapshot from 2026-12-07T02:24:21.624665+00:00**; current device health is unknown outside those observations. No automated live collector, reporting refresh service or external device control is enabled.
Historical physical user observations, simulation/disposable tests, source/configuration metadata and unverified claims are distinct evidence classes. No new hardware qualification is implied.

Read [structured JSON](PROJECT-STATUS.json) for individual metrics, freshness/unknown values and reviewer SHAs; [next steps](NEXT-STEPS.md), [changelog](CHANGELOG.md), [known issues](KNOWN-ISSUES.md), [deployed evidence](DEPLOYED-BASELINE.md) and [integration assessment](STATUS-INTEGRATION.md) for detail.

Use the branch recorded above for current documentation; merged PRs remain historical records. Resolve the reporting commit from GitHub file history; its own SHA is not embedded in itself and no follow-up commit is made only for self-reference.

<!-- project-status-summary:end -->

## Completed work and component status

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

## Focus now

1. A-02: ZIP partial-header error handling, in a separately approved source task.
2. A-01: exact-endpoint redirect rejection in coordinator/provisioner, including necessary pins and isolated tests.
3. Select a capability or qualification gap only when needed; check existing version/evidence coverage first.

## Evidence boundaries

Connected/writable USB remains required, with residual consistency risk. Full-request HTTP attempts 2/2 stay exhausted. Historical labs are completed work, not an automatic test queue. New application/Pi/hardware operations require applicable bounded owner scope.

Fresh metadata:43hashes accounted for, 6 protected not retried.13 selected units nonfailed is not global health. Local135 passed / 1 skipped does not establish current real backup/restore, power-loss, fresh installation or a coherent snapshot.

[File coverage](BASELINE.md), [tests/history](TESTING.md), [findings](KNOWN-ISSUES.md), [chronology](CHANGELOG.md). Earlier candidate/approval descriptions are dated history, not current queues.

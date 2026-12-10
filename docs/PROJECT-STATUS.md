# CloudStick Direct project status

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-10T02:04:48.669190Z (UTC). **Milestone:** Step 148A-Live - actual Pi enrolled; private-route read-only qualification complete.
**Overall status:** Actual Pi registered through the existing GUI wizard with independently trusted identity and saved routes. Private Tailscale SSH authentication, compatibility and monitoring succeeded. Eight unit states matched direct read-only measurements. Six actual Light/Dark screenshots captured; direct LAN route remains unavailable. No Pi changes or manager source changes.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `6acf4aea50c3e9642e74a7b4f3e455b92fabf03f` — Last verified reporting baseline; application remains unchanged from b8f478b. Publication SHA resolves from file history and PR metadata. |
| Current branch / PR record | `rtariq2015/cloudstick-direct-manager`; [PR #12](https://github.com/rtariq2015/cloudstick-direct/pull/12) OPEN / DRAFT → main; [PR #7](https://github.com/rtariq2015/cloudstick-direct/pull/7) CLOSED / MERGED → main; [PR #6](https://github.com/rtariq2015/cloudstick-direct/pull/6) CLOSED / MERGED → main; [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) CLOSED / MERGED → main; [PR #4](https://github.com/rtariq2015/cloudstick-direct/pull/4) CLOSED / MERGED → main; [PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3) CLOSED / MERGED → main; [PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) CLOSED / MERGED → main |
| Active tasks | Approved scope complete; stop afterStep148A-Live. No further automatic remote work. |
| Completed tasks | Owner accepted Step 147B appearance; approved themes and icons preserved exactly.; Guided registration, discovery/manual fallback, independently verified host identity, persistent routes and explicit connection, compatibility and monitoring checks reuse existing backends.; 38 new integration tests; canonical suite: 657 passed and one expected root-only skip across 658 cases; 192 additional legacy passes; 28 actual synthetic Light/Dark captures.; Independent code PASS and actual visual PASS; no blocking findings or required corrections.; Actual persistent GUI enrollment with independent existing host trust and private/local routes.; Actual private Tailscale authentication and monitoring; independent direct stable totals and eight ActiveStates match.; Six actual identifier-redacted Light/Dark renders; theme/selection/route/value preservation verified.; Fixed independent actual-live evidence/source boundary, six actual image visual and public privacy/report accuracy review PASS; no blocking findings or required corrections. |
| Remaining tasks | Owner may use the registered Pi through tailscale; LAN transport remains unavailable, with no repair authorized. Stop after Step148A-Live. |
| Source reconciliation | Actual device identity and readings verified privately. No deployed-source hashes collected; no deployed Git equivalence established. |
| Automated test results | Historical pre-live: Step 148A canonical suite including 38 new integration tests: 657 passed / 1 skipped; Historical pre-live: Additional legacy modules: 192 passed / 0 skipped; Historical pre-live: Retained identical-source tooling: 16 passed / 0 skipped; Historical pre-live: Bats contracts: 9 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | Fixed independent actual-live evidence/source boundary, visual and privacy assessment (b8f478b): PASS within supplied-evidence limits; all six actual PNGs personally viewed,15 public hashes and31 source pins verified. No blockers or corrections. No independent target re-observation/private trust read; no broader hardware/functionality/release acceptance. Historical blocked/incomplete reviews preserved. Current-head publication checks are collected in PR metadata after push; CodeRabbit draft skip is not approval; Pullfrog not invoked. |
| Outstanding defects and blockers | LIVE-LAN-01: Direct LAN route unavailable; private Tailscale works.; Nonblocking UI terminology: active timers/socket/oneshot display Running; direct substates are documented. |
| Raspberry Pi modified? | **No** — Six successful bounded read-only SSH commands in the current task, one LAN transport failure; two earlier failed transports retained. No sudo, requested writes, service/key/network/USB/Filen/website/backup changes or sensitive file access. |
| Required owner approvals | Current enrollment, bounded read-only qualification and sanitized publication authorized and performed. No pending approval for completed work. No Pi modification, Step148B, merge or installation authority. |
| Exact recommended next action | Step148A-Live complete with private-route qualification and LAN limitation. Use the refreshed-session Manager window, select CloudStick-Pi and tailscale, and explicitly Refresh status when needed. No Step148B or further automatic Pi requests. |
| Suggested owner prompt | I can see CloudStick-Pi in the refreshed Manager window. Stop here; I will choose the next milestone separately. |
| Attempt budgets | Current initial strict-pinned identity request used1/1; post-identity requests used6/6, including one final corrected capture monitor. Current one LAN failure, six successful sessions; previous two transport failures retained. Capture annotation correction1/2. No extra remote polling or automatic attempts. All old copy/review counters retained; new actual-live review separate. New actual-live review1 PASS with zero product corrections; previous counters preserved. |

**Development status and device health are separate.**
Operational evidence is a **non-live snapshot from 2026-12-10T01:53:04.685248+00:00**; current device health is unknown outside those observations. No automated live collector, reporting refresh service or external device control is enabled.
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

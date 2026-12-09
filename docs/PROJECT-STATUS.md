# CloudStick Direct project status

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-09T20:34:46.266705Z (UTC). **Milestone:** Step147B - Reviewed UI refinement candidate.
**Overall status:** Light/Dark/Follow system, responsive panels and native-control fixes implemented and locally tested. Independent findings are recorded in the refinement report. Actual screenshot candidate is ready for owner design comparison; missing concept attachments prevent a reference-match claim. No Step148 or main merge.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `29244f87dd7f7c0ece27b723c6c16acd7b465fe2` — Last verified commit at report preparation; Step147B reviewed bytes are pinned in MANAGER-UI-REFINEMENT.json. Resolve containing publication SHA from Git history/PR metadata. |
| Current branch / PR record | `rtariq2015/cloudstick-direct-manager`; [PR #12](https://github.com/rtariq2015/cloudstick-direct/pull/12) OPEN / DRAFT → main; [PR #7](https://github.com/rtariq2015/cloudstick-direct/pull/7) CLOSED / MERGED → main; [PR #6](https://github.com/rtariq2015/cloudstick-direct/pull/6) CLOSED / MERGED → main; [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) CLOSED / MERGED → main; [PR #4](https://github.com/rtariq2015/cloudstick-direct/pull/4) CLOSED / MERGED → main; [PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3) CLOSED / MERGED → main; [PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) CLOSED / MERGED → main |
| Active tasks | Implementation and independent review complete. Actual branch publication receipts are recorded in PR metadata; owner screenshot comparison is next. |
| Completed tasks | Tokenized persistent appearance and collapsible accessible navigation with no new backend operation.; 25 new tests; complete canonical620-case run,55 final GUI cases and actual22-image capture.; Native popup/control-state defects reproduced/corrected; readable actions/type and panel layouts refined. |
| Remaining tasks | Compare actual screenshots with owner concepts once available; owner design acceptance remains pending.; No Step148 or functional-management expansion authorized.; History/activity/future sections remain unavailable; live Android/HiDPI/accessibility qualification remains outside this local test evidence. |
| Source reconciliation | UI-only development checkout. No Pi access or new deployed-source equivalence established. |
| Automated test results | Step147B canonical suite including25new tests: 619 passed / 1 skipped; Final affected realTk GUI tests: 55 passed / 0 skipped; Additional legacy modules: 192 passed / 0 skipped; Retained identical-source developer tooling: 16 passed / 0 skipped; Bats contracts: 9 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | Step147B independent code and actual visual review (29244f8): Code PASS; intrinsic rendered visual quality PASS; cached-popup/light-state defects fixed, Reloading mapped. Reference comparison remains unavailable.; CodeRabbit / GitHub Actions (29244f8): Current-head publication results recorded in PR metadata after push; no bot approval inferred.; Pullfrog (29244f8): Manual-only optional workflow preserved; not invoked. |
| Outstanding defects and blockers | Reference images not delivered, so exact comparison/owner design acceptance remains pending.; One nonblocking C408 style finding plus three inherited Ruff and two contextual LOW Bandit findings disclosed.; Historical device/production limitations unchanged; no new hardware acceptance. |
| Raspberry Pi modified? | **No** — Step147B made zero Pi connections or changes; all validation used local disposable fixtures. |
| Required owner approvals | Existing Step147B scope authorizes this candidate publication. Owner visual acceptance/future milestones, dependency migration, merge and Pi actions remain separate. |
| Exact recommended next action | Review actual Light and Dark screenshots in Step147B gallery. Stop; await owner feedback and reference comparison before further development. |
| Suggested owner prompt | Here is my feedback comparing the actual Step147B screenshots with my reference designs. |
| Attempt budgets | Per-issue limits preserved: native popup/state/action/type/panel corrections1/2, compact header2/2, prior lint2/2 closed. Initial review changes requested and final confirmation recorded; no old retry reset. |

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

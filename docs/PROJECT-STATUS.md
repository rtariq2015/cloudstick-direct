# CloudStick Direct project status

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-10T17:26:52.481462Z (UTC). **Milestone:** Approved Manager registered-agent launch correction.
**Overall status:** Manager-only launch wrapper implemented/tested: explicitly validated saved agent, readiness in identical child environment and immediate registration/socket recheck before fixed GUI exec.29new launcher tests and11existing resolver tests passed; canonical799passed/oneexpected root skip of800across75groups, all optional groups executed; ShellCheck0/Bats15. Original resolver/Manager GUI/backends remain unchanged. Independent code/security, supplied evidence/reporting and public privacy reviews PASS; authorized publication tracked in PR12; no new Pi access.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `27ca3d9fc0ae6178b5ac16b67bbf115642fa6399` — Last verified published baseline at approval. This containing change adds a scoped Manager launcher/test/runner hook and reporting; exact publication SHA is in GitHub history/PR12 metadata. |
| Current branch / PR record | `rtariq2015/cloudstick-direct-manager`; [PR #12](https://github.com/rtariq2015/cloudstick-direct/pull/12) OPEN / DRAFT → main; [PR #7](https://github.com/rtariq2015/cloudstick-direct/pull/7) CLOSED / MERGED → main; [PR #6](https://github.com/rtariq2015/cloudstick-direct/pull/6) CLOSED / MERGED → main; [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) CLOSED / MERGED → main; [PR #4](https://github.com/rtariq2015/cloudstick-direct/pull/4) CLOSED / MERGED → main; [PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3) CLOSED / MERGED → main; [PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) CLOSED / MERGED → main |
| Active tasks | Ordinary authorized branch publication/fresh-head receipts, then stop after the approved launch correction. |
| Completed tasks | Approved Manager-only saved-agent launcher and29new tests implemented; canonical799pass/1expected root skip; original SSH resolver and Manager source retained.; Step148B-1-Live: existing desktop agent independently verified and backed-up reference corrected; actual one-session Qt terminal commands/resize/exit/cleanup PASS; two actual masked captures.; Step148B-1 functional Qt/xterm/OpenSSH terminal implemented, locally qualified and independently accepted; 60new methods and12actual screenshots.; Qt Overview, Devices, guided enrollment/results and Settings preserve original backend/security.; Historical Qt migration validation:20new actual Qt tests and4new Bats contracts; canonical712passed/1root skip;192legacy and13Bats passed. Current terminal counts are reported separately.; Historical Qt migration:30actual synthetic screenshots across both themes/six sizes; no real device access.; Distinct semantic service text/dot colors; legacy masked password helper preserved. |
| Remaining tasks | Publication/consolidation only. Invoke the new wrapper for saved-agent launches; no new Pi test, global desktop installation or148B-2. |
| Source reconciliation | Laptop-only launch correction with synthetic qualification; prior actual Pi terminal snapshot remains dated, no new deployed-source or current-health comparison. |
| Automated test results | Current canonical800case command, all75groups/optional integrations executed: 799 passed / 1 skipped; Current existing resolver targeted suite outside canonical: 11 passed / 0 skipped; Current Bats shell-runner contracts: 15 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | Fixed independent password-login security/code, supplied test evidence, actual visual and sanitized reporting review (843f480): PASS scoped;34public paths,14current source hashes and53protected hashes verified; all8actual PNGs personally viewed. No blockers/corrections. Supplied local evidence only, no Pi password proof or whole-branch/production certification. Ruff18/Bandit7 contextual nonblocking; not clean scans. CodeRabbit/current-head check receipts follow in PR metadata after push; Pullfrog not invoked.; Qt Manager exact-candidate independent code/security/actual visual/supplied-evidence/privacy review (759d077): CODE/VISUAL/TESTS PASS; privacyPASS; minor reporting correction applied; Exact working candidate manifest349d6d0a...,50paths/30actualPNG; source/image identity checks. ParentSHA is not a current-head whole-branch approval.; Fixed isolated Step148B-1 code/security, actual visual, supplied evidence/report accuracy and public privacy review (a661461): Four scoped PASS verdicts; all50public/35protected/12proof pins matched and all12actual PNGs personally viewed. One low factual status correction applied without source/image changes. No blocking findings; scans and qualification limitations retained.; Fixed isolated blocked Step148B-1-Live evidence/report accuracy and public privacy review (a2a549f): Two scoped PASS verdicts;9public/3proof pins verified, no required correction. Exact reporting candidate over baseline, not source/live/visual/hardware acceptance. Prior incomplete review and launcher refusal retained.; Fixed isolated actual Qt terminal evidence/boundary, screenshot visual/privacy and report review (1a9e439): Three scoped PASS verdicts,14public/55protected/7proof pins and both actual1920x967 PNGs verified; oneSSH/sevencommands/one resize21x148/exit0/cleanup6.103s supported. No blocker or correction. Private helper untriggered failure-path limitation disclosed; no reuse. No raw trust reobservation or extra target operation.; Fixed isolated registered-agent launcher code/security, supplied evidence/report accuracy and public privacy review (27ca3d9): Three scoped PASS verdicts;14public/59protected/17proof pins match, canonical799pass1root skip/800 and29new11resolver15Bats reconcile. No blocker/source correction. Minor archived-log mapping annotated preserving original receipts; disclosed5LOW Bandit accepted contextually. |
| Outstanding defects and blockers | No failing final tests or blocking independent findings. Bandit5LOW fixed process-launch findings independently triaged as nonblocking; not a clean scan. Wrapper-only/new-process and same-userTOCTOU limits remain. Historical failed harness startup extent remains unverified and disclosed. |
| Raspberry Pi modified? | **No** — Zero Pi connections/commands or changes in this launch-correction task. Prior148B-1-Live qualification remains separate dated evidence. |
| Required owner approvals | This narrow launcher development/publication was explicitly approved. No new dependency, desktop installation, global config or Pi activity is authorized or needed. |
| Exact recommended next action | Publish the independently accepted scoped change and current-head receipts, then stop. Use the documented new launch command; no new Pi test, desktop installation or148B-2. |
| Suggested owner prompt | Use the new Manager launch command and review its completed evidence; no next milestone is automatic. |
| Attempt budgets | Original counters retained, including closed2/2 limits. Owner explicitly approved exactly one additional dialog attempt3; it passed. No retry/reset/other extra permission inferred. |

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

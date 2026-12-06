# Project status and technical notes

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-06T09:47:57.087595Z (UTC). **Milestone:** 0 — audit, source recovery, consolidation and independent review.
**Overall status:** Website download fix is live. Backup catalog atime false-change fix is now tested, independently reviewed, published and installed on Pi. No actual backup/restore or service action for catalog update. Baseline remains provisional; confirmed software fixes continue.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `65b21f8fc9c7552c2bc41dea3db5276de6e21cc6` — Exact accepted catalog code commit at receipt preparation; final reporting head resolves from PR history. |
| Authorized branch / active PR | `rtariq2015/milestone-0-baseline`; [PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) OPEN / DRAFT → main; nothing merged |
| Active tasks | Catalog fix completed; coordinator continuing with recorded website diagnostic mount-gate defect. |
| Completed tasks | Sanitized existing source/installer and original provenance.; Isolated tests, fixed independent reviews and CodeRabbit/Pullfrog comparison.; Reviewed deployed-evidence documentation published in e6d37cc.; Public Markdown/JSON reporting and source-only diagnostics assessment.; Owner-authenticated Orca website observation: safe navigation, resource/storage snapshots, one17-check operational suite, desktop/mobile screenshots; no file downloads or maintenance.; ChatGPT reviewed3 attached safe screenshots; supplemental Pullfrog COMMENTED review of b1bafa4 found no blocking reporting issues, one timestamp-label correction now applied. Combined proposed plan recorded; no code fixes.; R1 completed once: six source files (27,200 bytes) recovered privately and equal to both original exports and public candidate. The earlier 43 plus these six cover all 49 inventoried paths across two dated collections; five rollback references retained; no payload changes.; Independent fixed consultation accepted the exact 17-file evidence tree, committed as 388746c; no publication blockers. Final coordinator receipt is factual reporting, not a new whole-code review.; Local candidate prepares download source before headers and aborts on header/stream failures without a second response; focused regression failed on original (3 failures, 1 error) and passes after fix.; Independent fixed consultation accepted download fix commit 083be6d / tree e3e6837 with no blocking findings; checked normal/pre-header/mid-stream/header-failure behavior, cleanup, tests and candidate hashes.; Local recovery HTTP check accepts exactly 8091/401 and 8092/200, closes HTTPError responses and refuses redirects; no live restore.; One fixed independent review accepted recovery fix47dc20f/tree6d367b4 with no scoped blockers; exact status pairs, error closure, redirect rejection, guards and pin chain verified.; Prepared website-only minimal download-fix deployment proposal locally. Corrected remote entry, pi/root ownership metadata handling and bounded startup retry. R2 has14 offline fake tests; final fixed reviewer independently reran3 corrections and accepted ONE READ-ONLY PREFLIGHT only. No Pi access or restart during preparation.; Owner-approved bounded password-handoff reassessment complete. Fixed visible marker and safe error classifications, then stale-prompt-on-exit correction.15 offline tests passed; final independent review accepts corrected R2 for one replacement read-only check only. Remote program/read scope/transport unchanged from handoff R1.; Owner-approved result-format repair completed implementation2/2 and review2/2: snapshot before success frame, stdout-only success, strict reserved control rejection and safe fixed error stages.24 offline tests pass; final independent review accepts one fresh read-only proposal only.; Under owner Check and fix used ordinary trusted SSH metadata check, identified groupwrite on website directory0775/server0664, removed only group-write bits and verified0755/0644. Owners pi:pi/root:root retained. No application code edits, service action, network/auth changes or deployment.; Applied reviewed download patch to running Pi website, preserving private settings/all other bytes. Original code backup protected on Pi. Only website service restarted; installedSHA256 a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da, active/running and expected unauthenticated loopback HEAD401 verified. No rollback needed.; Deterministic atime-only fstat regression reproduced invalid on original; local catalog excludes access time and retains mode/device/inode/link/owner/size plus nanosecond mtime/ctime checks. Only catalog candidate manifest/inventory hashes changed; no dependent engine pins exist.; Catalog fix accepted exact501e4tree, committed65b21f8 and installed only backup_catalog.py on Pi. LiveSHA256 6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24 and syntax verified, ownership/mode retained, original code backed up. No import/backup/restore/service action. |
| Remaining tasks | Owner decision on the reconciled provisional baseline and any merge; no automatic merge.; Historical handoff/start/import material, nested archive and legacy helper gaps remain explicit.; Inherited defects need bounded fix scope; hardware qualification and deployment remain separate. |
| Source reconciliation | All 49 inventoried selected-original hashes confirmed across two dated collections (43 + 6); zero unreadable payload paths; five rollback references. The new six also equal the candidate. This is not an atomic or whole-host snapshot, or proof of an installed release. Newly edited website candidate differs from the recovered reference; the dated 49-file source evidence does not describe this candidate as deployed. Stage09 and transitive pins also differ in this local candidate; original and dated deployed hashes unchanged. Website now has only accepted083be6d delta applied to private original, SHA256 a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da. Dated49original hashes remain historical; no full candidate installation claim. Catalog atime fix is a local candidate only; original/deployed catalog hashes retained. |
| Automated test results | Original full isolated suite: 35 passed / 1 skipped; Deployed-evidence update: 1 passed / 0 skipped; Reporting mechanism setup (historical): reporting validation only; no app suite rerun; Protected-source export utility,local fixtures only: 12 passed / 0 skipped; Protected-six provenance update: 1 passed / 0 skipped; Individual-download candidate fix: 9 passed / 0 skipped; Legacy recovery HTTP candidate: 27 passed / 0 skipped; Website deployment preflight utility R2, private sidecar only: 14 passed / 0 skipped; Corrected password handoff R2, private sidecar: 15 passed / 0 skipped; Format preflight helper R2, private sidecar: 24 passed / 0 skipped; Catalog atime local candidate: 27 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | CodeRabbit (a4ff665): COMMENTED;8Major,21Minor,1nit;runSUCCESS is not approval;findings outstanding.; Pullfrog (a4ff665): COMMENTED;runSUCCESS,approvalFAILURE;35pass1skip reported;no auto-fixes.; Fixed independent consultation (a4ff665): Accepted provisional public source tree only;no deployment/full acceptance.; Fixed independent evidence review (e6d37cc): Accepted43matches/6unknown/5rollback evidence tree after stale-status correction;no remaining delta findings.; Owner-selected ChatGPT advisory conversation (b1bafa4): Two bounded advisory exchanges completed,3 attached screenshots reviewed; retain design,clarify remote restrictions/browser-only access/freshness; optional Overview expansion deferred. No live access or full-code acceptance.; Pullfrog supplemental reporting-delta advisory (b1bafa4): COMMENTED;runSUCCESS in4m6s,but pullfrog-approval FAILURE. No blocking reporting issues;one nonblocking update-time label corrected. No PNGvision;public-handler paraphrase qualified. Review binds b1bafa4,not later-head approval;original findings remain.; Fixed independent six-source closure evidence review (388746c): ACCEPTED sanitized provisional source-evidence publication; no blockers. Verified 49 originals, six exact candidate files/27200 bytes, dates, scope and privacy. Acceptance does not cover full M0, behavior, hardware, deployment or merge. Final factual receipt added afterward is not independently rereviewed.; Fixed independent individual-download integrity review (083be6d): ACCEPTED; no blocking findings within the single-defect scope. Independently ran verifier/provenance1/status/whitespace checks; inspected writing regression fixtures, did not rerun them. No full-suite, FAT consistency, deployment, hardware or merge acceptance. Final factual receipt added afterward is not rereviewed.; Fixed independent legacy recovery HTTP review (47dc20f): ACCEPTED,no scoped blockers. Verified exact port/status pairs,response closure,redirect rejection,unchanged guards/journal order/transitive pins. Independently passed verifier/provenance1/status/integrity comparisons. Worker-reported27passes inspected,writingfixtures notrerun. Finalfactualreceipt afterward notrereviewed;no live/fullbaseline/hardware/mergeacceptance.; Fixed independent deployment-preflight consultation (c03d280): ACCEPTED FOR ONE READ-ONLY PREFLIGHT; no blockers to requesting exact approval. Package SHA256 05363e1cd5eafdde9aab425491293eda733bdc462bfcb23cecd3201f89d4ab7d. No deployment/restart/live-readiness acceptance. Review1 final exit/verdict unverified; source-confirmed helper issues addressed. Reviewed artifact is the pinned private-sidecar package, not a new review of this PR source SHA; SHA shown only as repository context.; Fixed independent corrected-handoff review (86d83e2): Accepted ONE REPLACEMENT READ-ONLY PREFLIGHT for private package 8c8d58a24fc597f4fb9df435371ea94b2627164ecfac42d7f75e89f0cd6a5091; not a PR source review (SHA context only).13tests passed/2readonly-temp fixture errors; no scoped blockers. No deployment/hardware acceptance.; Fixed independent format repair finalreview (6218d85): ACCEPTED ONE FRESH READ-ONLY PREFLIGHT for private package e9d76df9649c13931df09d6f74b7db86934ba7fa23cfec8e04b05fcfa092707d; SHA is repositorycontext only, not PR source review.22passes/2readonlytemp errors; no scopedblockers. Exact live approval required, no deployment/hardware acceptance.; Fixed independent catalog atime review (65b21f8): ACCEPTED scoped candidate,no blockers. Independently reproduced original atime-only rejection/candidate acceptance and metadatachange rejection with mocked reads.5testspassed/22no-temp-directory environmenterrors, zeroassertionfailures; implementation27pass separate. Integrity/status/diff passed. No actualbackup/hardware/mergeacceptance. |
| Outstanding defects and blockers | Six-file access blocker CLOSED;remaining historical/helper evidence and inherited defects prevent fully verified reproducible/production acceptance.; Concurrent writable-FAT snapshot/incomplete-read risk.; Backup/recovery ownership, locking, admission and durability.; Protected-listener mismatch fixed and independently accepted in candidate only; catalog atime comparison fixed locally, separate independent review pending.; Guardian rollback budget, maintenance queue/session.; Resource/capability/dependency gaps; physical qualification incomplete.; Website W1-W7 are evidence-based presentation proposals; full visual/file/error/performance coverage remains limited. No implementation approval is inferred.; Download-error corruption fixed and independently accepted in candidate only; running Pi unchanged. Concurrent writable-FAT consistency remains unresolved.; Live website metadata/restart isolation still unknown; exact read-only preflight approval pending. Website-only rollout excludes the unqualified recovery path. Preparation/review budgets are2/2; no automatic third correction.; Approved R2 preflight returned generic failure; no allowlisted result. Exact cause unknown because detailed output was suppressed. One-shot authorization consumed; helper preparation/review budgets2/2. Password must not be typed at the returned shell.; Handoff stale-prompt blocker corrected and final-reviewed. Corrected R2 exact approval pending; old failed preflight receipt preserved. Live health/restart isolation still unknown.; Corrected replacement returned malformed-result:preflight; no metadata result. This is not proof of an incorrect password. Both one-shot live approvals consumed. Local error framing can mask a precondition failure; actual remote cause unknown. No further automatic helper repair.; Result/control parsing defects fixed and final-reviewed in helper proposal. Exact fresh formatR2 live approval pending; actual Pi prerequisites and previous underlying failure remain unknown.; Current blocker is parent-directory safety refusal. Helper rejects non-directory/symlink or group/world-writable ancestors; exact failing ancestor/condition unknown. This does not establish an application defect or require password retry. Further reads/permission changes unapproved.; Parent-directory groupwrite blocker CLOSED by direct verified permission correction; full preflight not rerun, other live readiness unproven.; Download-response corruption CLOSED in live website with hash/service verification. No authenticated USB download or hardware qualification; concurrent FAT consistency remains open.; Catalog atime false-change defect CLOSED in installed source; data identity/size/mode/ownership/linkcount/mtime_ns/ctime_ns checks retained. No production backup qualification. |
| Raspberry Pi modified? | **Yes** |
| Required owner approvals | Continued scoped software fixes approved. Real backup/restore, USB/image operations, network/auth changes, hardware qualification, merge/release retain separate boundaries. |
| Exact recommended next action | Reproduce recorded website GET diagnostics blocked when USB mount is absent, using isolated fakes; minimal scoped fix/tests/review and safe update if confirmed. No actual USB manipulation. |
| Suggested owner prompt | No prompt needed for approved confirmed software fixes; coordinator continues. |
| Attempt budgets | Ordinary collection remains 2/2. Approved R1 completed once and is consumed. Targeted evidence integration used 2/2; focused evidence review accepted on attempt 1; publication uses its recorded bounded task. No prior attempts reset. Individual-download defect uses attempt 1 of maximum 2; prior counters unchanged. Recovery HTTP defect attempt 1/2; prior counters unchanged. Website deployment preparation2/2 and independent review2/2; R2 live preflight0/1 and approval absent. Previous source-export exception remains consumed. R2 preflight invocation1/1 consumed with failure; no retry or automatic new helper correction. Separately owner-authorized handoff reassessment completed implementation2/2 and review2/2; corrected replacement0invocations. No oldattempts reset. Corrected handoffR2 replacement1/1 consumed with malformed-result failure; no retry or reset. Separately approved format repair implementation2/2, review2/2 complete; fresh formatR2 invocation0, exact approval pending. Fresh formatR2 invocation1/1 consumed by precondition refusal; authentication succeeded; no retry/reset. Direct check/fix task2/2: one metadata read, one permission correction plus same-command stat. All earlier counts/consumed approvals retained. Website deployment2/2 completed (precheck then backup/patch/restart/verify), no rollback or prior reset. Catalog atime logical issue attempt1/2; no prior counters reset. Catalog implementation1/2, independentreview1/2, publication/install2/2 (precheck/install), no prior reset. |

**Development status and device health are separate.**
Operational evidence is a **non-live snapshot from 2026-12-06T01:22:31.550Z**; current device health is unknown outside those observations. No automated live collector, reporting refresh service or external device control is enabled.
Historical physical user observations, simulation/disposable tests, source/configuration metadata and unverified claims are distinct evidence classes. No new hardware qualification is implied.

Read [structured JSON](PROJECT-STATUS.json) for individual metrics, freshness/unknown values and reviewer SHAs; [next steps](NEXT-STEPS.md), [changelog](CHANGELOG.md), [known issues](KNOWN-ISSUES.md), [deployed evidence](DEPLOYED-BASELINE.md) and [integration assessment](STATUS-INTEGRATION.md) for detail.

Until owner-approved merge, use this file on the authorized PR branch, not stale main-only documentation. Resolve the reporting commit from GitHub file history or [live PR commits](https://github.com/rtariq2015/cloudstick-direct/pull/2/commits); its own SHA is not embedded in itself and no follow-up commit is made only for self-reference.

<!-- project-status-summary:end -->

[Back to the beginner-friendly homepage](../README.md)

The sections below retain technical and historical context; the timestamped summary
above is the current coordination status.

Milestone 0 update: sanitized source is recovered under `installer/` with offline
activation reference under `reference/`. [Baseline](BASELINE.md) records provenance
and component classifications. Original four test groups now reproduce 27 passes
and one skipped privileged fixture locally; additional consolidation regressions
are described in [TESTING.md](TESTING.md). Independent reviews of baseline `a4ff665`
are complete and draft PR #2 is published. Two dated read-only collections now confirm
all49 inventoried selected original payload hashes, plus five rollback references.
The six protected-source gaps are closed without payload changes. Full baseline
acceptance remains provisional because inherited defects, missing historical evidence
and separate qualification limits remain; this is not a whole-host/atomic snapshot.
No live change or hardware test was performed. The device descriptions and
measurements below are retained historical evidence.

Correction attempt 2 resolves review 1's provenance timestamp and capability-warning
findings. All local groups reran with 35 passes and one privileged skip, including
the new provenance check; [independent review 2 accepted that provisional snapshot](REVIEW.md).
The deployed-evidence update was separately reviewed, accepted and published as `e6d37cc`.
Known inherited deployment blockers remain unchanged and explicitly documented.

## Current device

The developer's Raspberry Pi Zero 2 W runs a 16 GiB FAT32 USB gadget, a read-only Python file website, Tailscale Funnel, Guardian, clock recovery, Wi-Fi management and local maintenance controls. The desktop is retained. Concurrent access to a writable FAT image is not a guaranteed consistent snapshot.

## Historical handoff evidence and limitations

| Component | Evidence |
|---|---|
| USB storage | Physical expansion from 4 to 16 GiB and reboot tested |
| Remote website | Protected HTTP access and cellular browser access tested |
| Downloads | Synthetic individual and bulk ZIP contents verified |
| Networking | ngrok and Zrok removed; Funnel reboot recovery tested |
| Clock | HTTPS fallback and reboot correction tested |
| Guardian | Periodic local health and configuration checks; not independent end-to-end monitoring |
| Backup executor | Installed; eight fixture tests passed on Pi; actual current USB backup blocked by SSH safety gate |
| Restoration candidate | Installed; six simulated tests passed on Pi; real 16 GiB reconstruction pending |
| Historical recovery | Three 4 GiB images compressed losslessly to approximately 208.49 MiB total; original hashes matched; one full reconstruction passed |
| Storage cleanup | 12 GiB reclaimed; last reported available space 30.76 GiB; original live image preserved |
| Backup inventory | Catalog, publisher, five-minute timer and website API installed; browser display qualification pending |
| Memory | 415 MiB RAM, 1,054 MiB configured swap (ZRAM and disk-backed overflow); last reported 187 MiB available RAM |
| Installer | Private baseline staged successfully; eight simulated fresh provisioning tests passed; real fresh hardware installation pending |
| Atomic activation | Disposable-file recovery rehearsal passed; live activation disabled |
| Desktop mode | Desktop retained; complete mode transition not requalified |
| Public source | Publication pending privacy and dependency review |

## Remaining work

- [x] Publish a sanitized provisional application/installer baseline in draft PR #2.
- [x] Reconcile all49 inventoried payload paths against selected original exports across two dated collections; six protected gaps closed.
- [ ] Resolve confirmed review findings through a separately bounded fix scope; Pullfrog's approval check remains failed.
- [ ] Complete coordinated live image activation and interrupted-operation recovery.
- [ ] Physically qualify backup and 16 GiB restoration with safe host disconnection and local console access.
- [ ] Qualify fresh installation, boot configuration, dependency setup and commissioning.
- [ ] Review concurrent filesystem consistency, security and authorized deployment.

## Safety

A local backup on the same microSD card is not an independent disaster-recovery copy. Do not bypass local maintenance gates. Use synthetic data in testing, and obtain appropriate authorization before workplace use. No actual device addresses, credentials or reports belong in this repository.

Multi-device support and other enhancements are deferred until the original single-device system is complete.

## Current read-only source reconciliation

[Deployed evidence](DEPLOYED-BASELINE.md) distinguishes current runtime configuration
from fresh-installer defaults. The current UI runs, maintenance socket listens, and
refresh/Guardian/clock/backup-status timers are enabled/listed. The image's metadata
reports 16 GiB, its mounted view is VFAT read-only, and Funnel configuration targets
protected loopback port 8091. No stored files/images/authentication data were opened,
no authenticated browser/USB test was run, and the device was unchanged.

The latest deployed website/Guardian bytes exactly match Final Update exports.
All49 inventoried payload files have deployed-hash evidence matching selected originals
across two dated collections; five rollback references were recovered privately.
The six new files also equal the public candidate. No whole-host or simultaneous
snapshot completeness is inferred, and source presence does not prove behavior.
The selected package query found no `mtools` package; dependency qualification remains.
Existing isolated tests report 35 passes/one privileged skip, with an additional
Pullfrog-reported reproduction. Independent reviews are complete for baseline
`a4ff665`; [outstanding findings](REVIEW.md) and physical qualification remain.

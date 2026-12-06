# Project status and technical notes

<!-- project-status-summary:start -->
## Latest Project Update for ChatGPT

**Updated:** 2026-12-06T01:44:45Z (UTC). **Milestone:** 0 — audit, source recovery, consolidation and independent review.
**Overall status:** Provisional baseline published; full acceptance blocked by source gaps and unresolved findings.

| Status field | Evidence at this update |
|---|---|
| Latest verified project commit | `0b2b8086fa71a5f6cca7f2b1e478769d5e4c4ad5` — Verified head at preparation; reporting commit is resolved from PR/history, avoiding self-reference. |
| Authorized branch / active PR | `rtariq2015/milestone-0-baseline`; [PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) OPEN / DRAFT → main; nothing merged |
| Active tasks | Six-file acquisition task blocked pending exact R1 administrator-read approval;package preparation completed;no remote execution or application workers.; Full baseline acceptance still blocked by six inaccessible files and retained findings. |
| Completed tasks | Sanitized existing source/installer and original provenance.; Isolated tests, fixed independent reviews and CodeRabbit/Pullfrog comparison.; 43 deployed original-hash matches, five rollback references; six gaps explicit.; Reviewed deployed-evidence documentation published in e6d37cc.; Public Markdown/JSON reporting and source-only diagnostics assessment.; Owner-authenticated Orca website observation: safe navigation, resource/storage snapshots, one17-check operational suite, desktop/mobile screenshots; no file downloads or maintenance.; ChatGPT reviewed3 attached safe screenshots; supplemental Pullfrog COMMENTED review of b1bafa4 found no blocking reporting issues, one timestamp-label correction now applied. Combined proposed plan recorded; no code fixes.; Prepared exact one-shot six-file administrator export package R1;12local synthetic boundary tests pass. No Pi connection/sudo execution; old unprivileged2/2 unchanged. |
| Remaining tasks | Six protected source files and missing historical evidence.; Verified defects under new bounded fix scope.; Separately approved physical qualification.; Owner baseline/merge review; no deployment approval. |
| Source reconciliation | 43 of 49 selected original payload hashes confirmed; five rollback references collected; six current files inaccessible. Sanitized candidate hashes are separate from deployed hashes. |
| Automated test results | Original full isolated suite: 35 passed / 1 skipped; Deployed-evidence update: 1 passed / 0 skipped; Current reporting-only update: reporting validation only; no app suite rerun; Protected-source export utility,local fixtures only: 12 passed / 0 skipped |
| CodeRabbit / Pullfrog / independent reviews | CodeRabbit (a4ff665): COMMENTED;8Major,21Minor,1nit;runSUCCESS is not approval;findings outstanding.; Pullfrog (a4ff665): COMMENTED;runSUCCESS,approvalFAILURE;35pass1skip reported;no auto-fixes.; Fixed independent consultation (a4ff665): Accepted provisional public source tree only;no deployment/full acceptance.; Fixed independent evidence review (e6d37cc): Accepted43matches/6unknown/5rollback evidence tree after stale-status correction;no remaining delta findings.; Owner-selected ChatGPT advisory conversation (b1bafa4): Two bounded advisory exchanges completed,3 attached screenshots reviewed; retain design,clarify remote restrictions/browser-only access/freshness; optional Overview expansion deferred. No live access or full-code acceptance.; Pullfrog supplemental reporting-delta advisory (b1bafa4): COMMENTED;runSUCCESS in4m6s,but pullfrog-approval FAILURE. No blocking reporting issues;one nonblocking update-time label corrected. No PNGvision;public-handler paraphrase qualified. Review binds b1bafa4,not later-head approval;original findings remain. |
| Outstanding defects and blockers | Six inaccessible files and missing historical evidence.; Concurrent writable-FAT snapshot/incomplete-read risk.; Backup/recovery ownership, locking, admission and durability.; Protected-listener status mismatch, catalog atime comparison.; Guardian rollback budget, maintenance queue/session and download-error integrity.; Resource/capability/dependency gaps; physical qualification incomplete.; Website W1-W7 are evidence-based presentation proposals; full visual/file/error/performance coverage remains limited. No implementation approval is inferred. |
| Raspberry Pi modified? | **No** — no new Pi access or sudo for package preparation; prior approved browser observations remain separately dated; no application/configuration changes |
| Required owner approvals | Approve exact CD-PROTECTED-SIX-20261206-R1 one-time administrator source-read exception;no general sudo/live changes. All commandbytes/hashes/privateoutput/limits are in coordinator package.; New bounded fixes and separate hardware scopes.; Explicit merge;no release/deployment. |
| Exact recommended next action | Owner approves exact R1 read-only administrator export,or supplies approved readable copies of the six source files. Then one recorded attempt,private recovery/hashcomparison/sanitation/relevant checks/independent review of genuine deltas/update same draftPR2;stop failure or final baseline approval. Do not repeat exhausted ordinary reads. |
| Suggested owner prompt | Approve CD-PROTECTED-SIX-20261206-R1: one fixed read-only administrator export of the six listed source files,with its recorded limits and private terminal authentication. Continue the existing local baseline reconciliation and sanitized draftPR2 workflow. No Pi changes,unrelated fixes,merge or retry resets. |
| Attempt budgets | Existing collection, consolidation and evidence-review counters remain recorded; exhausted attempts are not reset. Reporting setup remains its existing task. |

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
are complete and draft PR #2 is published. Later read-only recovery confirms 43
selected original payload hashes and five rollback references, with six current
source paths still inaccessible. Full equivalence and acceptance remain blocked.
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
- [ ] Complete authoritative source reconciliation: 43 current payload hashes match selected exports; six files remain inaccessible.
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
All 43 readable payload files match selected original source hashes; five rollback
references were recovered privately. Six inaccessible paths prevent full equivalence.
The selected package query found no `mtools` package; dependency qualification remains.
Existing isolated tests report 35 passes/one privileged skip, with an additional
Pullfrog-reported reproduction. Independent reviews are complete for baseline
`a4ff665`; [outstanding findings](REVIEW.md) and physical qualification remain.

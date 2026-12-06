# Evidence-driven roadmap

## Provisional baseline accepted and merged — 2026-12-06T16:03:36.907218Z

The owner accepted the provisional source baseline with documented limitations and approved merging PR2. GitHub confirms merged commit3a3de898bb0e833a4635b32f47b51fab8bb66bd4 at2026-12-06T16:02:06Z; accepted head8cd1a598, normal merge preserves history. Main now contains the source, README and status. Main14closed/twoopen and separate qualification/capability gaps remain. No current-head checks at precheck; scoped local/independent evidence and historical bot-review limits retained. No Pi action, branch deletion, forcepush, protectionbypass, release or retryreset. This is owner acceptance of a provisional source baseline, not full production/hardware qualification.

Next: Use main and this status as the accepted provisional baseline. Await the owner's next bounded maintenance/development request; no automatic further changes or hardware operations.

Latest (2026-12-06T15:00:12.957896Z): observed-change safeguards reviewed and installed; continuous-writable requirement retained. Next boundary is owner provisional-baseline disposition; no automatic further FAT/HTTP redesign or hardware tests.

## Observed-change safeguard candidate — 2026-12-06T14:43:49.053852Z

Owner resolved the operating requirement: conventional USB stays connected and writable during normal operation. Local observed-change safeguards candidate (attempt1/2) adds one 100ms selected-file metadata observation and bounded individual reads, withholding the final advertised chunk on detected change. Pre-header failures return503; failures after headers abort without an appended error. Bulk retains existing traversal/ZIP staging/length/growth/size-time/CRC checks, returning503 for detected file changes, with no sampling wait. This is risk reduction only: unseen host buffering and cached/same-size changes remain possible; no quiet/completion/snapshot/integrity guarantee or USB-wide busy detector. Main board remains14 closed/2 open (writable-FAT consistency and whole-request HTTP duration). Candidate only, pending separate fixed independent review and deployment; no Pi/network/service/auth change, commit or push. Existing bot reviews remain prior-SHA evidence; no new CodeRabbit/Pullfrog acceptance.

Next: Coordinator obtains separate fixed independent review of the exact staged tree; no worker publication or deployment. Preserve previous exhausted HTTP2/2 and completed input-only1/1 budgets; this mitigation uses implementation attempt1of2.

Current next boundary (2026-12-06T14:28:21.694021Z): [choose the USB consistency requirement](ARCHITECTURE.md#smallest-practical-direction-and-owner-decision) before any storage implementation. Read-only assessment complete; no live changes authorized, no prior attempt reset.

Updated: 2026-12-06T13:11:10.515922Z (UTC). Milestone 0 remains a provisional recovered baseline, not a production release.

## Current repair work

Fourteen of the 16 main source-supported findings are fixed: thirteen source corrections installed on the Pi and one local installer correction published. Latest source commit: `c08fd726b2cfa8dbcec0e67de1cfc1fd027df91f`; reporting commits appear in the existing [draft PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2).

- Remaining: absolute HTTP request deadline and consistent file reads while the USB host writes.
- The [bounded HTTP duration policy](HTTP-DEADLINE-PROPOSAL.md) was approved. Both source attempts stopped safely without a code candidate; cancellation-safe library/authentication/subprocess ownership was not established. No automatic third attempt or counter reset. Further work needs owner disposition or a separately bounded alternative proposal; do not claim the deadline is implemented.
- Guardian timing correction is independently accepted and source-installed. No profile changes or failover were triggered; hardware behavior remains unqualified.
- Download integrity, diagnostics during mount failure, catalog atime comparison, backup ownership and receipt ordering, maintenance accepted-job/responsiveness, legacy recovery HTTP/locking, snapshot mode admission, Wi-Fi selection and installer links are corrected. Do not restart completed investigations.
- Each correction retains its own tests, reviewed tree and installed-source evidence in [current status](PROJECT-STATUS.md), [testing](TESTING.md) and [changelog](CHANGELOG.md). Historical bot reviews remain bound to their original SHAs.

## After the repair pass

1. Consolidate baseline evidence and remaining limits in the existing PR. Run relevant final validation for the actual candidate; avoid repeating unchanged audits or resetting budgets. Present the baseline for owner review and merge approval.
2. With separate explicit hardware authorization, qualify real backup creation/integrity and reconstruction into disposable storage, independent backup copies and controlled interruption/recovery. Live image replacement or restoration activation requires its own exact approval.
3. Qualify the installer on a spare compatible Pi. Confirm dependencies, configuration and documented installation reproduce the existing project; a simulation pass is not a fresh-device pass.
4. Review proposed website usability/diagnostic improvements with the owner and implement only bounded approved changes. Preserve working features; no AI application integration or replacement diagnostic engine.
5. Transition to routine maintenance: small reviewed updates, status reporting, backup checks and documented recovery.

Resolve or explicitly accept the writable-FAT consistency design risk before claiming production safety. A read-only mount is not a consistent snapshot. Current read-while-write behavior remains unqualified.

## Baseline evidence and limits

All 49 inventoried original payload paths were reconciled across two dated collections; five rollback references retained. This is not an atomic whole-device snapshot. Historical/helper material and installer capability gaps remain documented. Source correctness, simulations, installed code and physical functionality remain separate evidence classes.

Full captive-portal/failover, desktop switching and physical USB qualification remain incomplete. Missing legacy desktop helpers are not a reason to rebuild unrelated components. Multi-device features and broad enhancements stay deferred.

## Approval boundaries

Roadmap entries are proposals, not execution approval. Current bounded confirmed-software fixes continue under their recorded owner scope and persistent attempt budgets. No automatic merge, release, hardware testing, real backup/restoration, image operations, network/auth settings changes, spending or new services. Owner approvals and native gates remain authoritative.

Use [NEXT-STEPS.md](NEXT-STEPS.md) and [PROJECT-STATUS.json](PROJECT-STATUS.json) for the current task and exact next permitted action.

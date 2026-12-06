# Next steps and priorities

Updated 2026-12-06T18:12:13.246724Z. Both new audit findings have independently accepted source corrections in draft PR #3. No Pi change.

## Current authorized next action

| Priority | Focus | Why / boundary |
|---|---|---|
| 1 | Owner reviews [draft PR #3](https://github.com/rtariq2015/cloudstick-direct/pull/3) | Both A-01 and A-02 accepted for source publication. Merge remains an owner decision. |
| 2 | Bounded Pi update proposal, if wanted | The fixes are not installed. Pin exact affected files, integrity records, service effects and recovery before any execution approval. |
| 3 | Future reproducible installer | Finish the existing installer and qualify on a spare Pi after a stable baseline; proposal only, no implementation or hardware approval. |

## Work already done

- Historical V0.3.1 backup/restore, later reconstruction/rollback/dummy-unit/timer/rehearsal tests and one-time V1.0 expansion were reported passed.
- Source consolidation/PR2 merge, 13 Pi-source fixes+1 installer correction, partial input/download safeguards and normal PDF/ZIP checks are done.
- Current existing local suite:135 passed / 1 skipped. No repeat is needed without a change or unresolved concern.

## Boundaries

Connected/writable USB remains required, with residual consistency risk. Full-request HTTP attempts 2/2 stay exhausted. Historical labs are completed work, not an automatic test queue. New application/Pi/hardware operations require applicable bounded owner scope.

Suggested next prompt: Review PR #3 and prepare a bounded Pi update proposal for its accepted fixes; keep execution and future installer development separate.

[Current status](PROJECT-STATUS.md), [findings](KNOWN-ISSUES.md), [evidence](TESTING.md), [one current roadmap](ROADMAP.md). Older planning snapshots remain in Git history and dated chronology, not an active queue.

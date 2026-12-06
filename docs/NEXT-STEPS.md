# Next steps and priorities

Updated 2026-12-06T17:07:48.795367Z. Accepted source baseline is on main. Consolidation is complete; no application or Pi fix was performed.

## Ready for a bounded owner decision

| Priority | Focus | Why / boundary |
|---|---|---|
| 1 | A-02 ZIP partial-header response | Medium static source finding; partial header error can attempt another response. Scope the branch, synthetic regression and independent review. |
| 2 | A-01 exact-endpoint verification | Medium static source finding in coordinator/provisioner; Stage09's prior correction stays valid. Reject redirects while preserving other recovery gates. |
| 3 | A specific capability gap when needed | mtools not reported installed/expected mcopy+mdir absent; fresh-install/desktop/current-recovery acceptance are separate. No automatic install or physical test. |

## Work already done

- Historical V0.3.1 backup/restore, later reconstruction/rollback/dummy-unit/timer/rehearsal tests and one-time V1.0 expansion were reported passed.
- Source consolidation/PR2 merge, 13 Pi-source fixes+1 installer correction, partial input/download safeguards and normal PDF/ZIP checks are done.
- Current existing local suite:135 passed / 1 skipped. No repeat is needed without a change or unresolved concern.

## Boundaries

Connected/writable USB remains required, with residual consistency risk. Full-request HTTP attempts 2/2 stay exhausted. Historical labs are completed work, not an automatic test queue. New application/Pi/hardware operations require applicable bounded owner scope.

Suggested next prompt: Approve bounded fixes for the two new audit findings with isolated tests and independent review; stop before Pi changes.

[Current status](PROJECT-STATUS.md), [findings](KNOWN-ISSUES.md), [evidence](TESTING.md), [one current roadmap](ROADMAP.md). Older planning snapshots remain in Git history and dated chronology, not an active queue.

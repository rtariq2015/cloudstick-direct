# Independent baseline review and correction record

Independent review 1 is complete, with changes requested. The separate read-only
reviewer used gpt-6.1-sol high; it did not edit files or run writing tests, install
tools, access the network or perform hardware validation. Review 2 of the corrected
candidate is **pending**. No final reviewer acceptance or publication approval is
claimed here. Correction attempt 2 exhausts the implementation's two-attempt budget.

Review 1 inspected all 75 staged/current baseline files: root rules/handoff/README/
ignore file; every file in docs; installer README, verifier, provisioner, manifest
and tests; all 49 payload members including units/drop-ins/tmpfiles, website and
embedded browser code, Guardian/auth/Wi-Fi, maintenance, clock, refresh, desktop,
storage stages/core/coordinator and backup/restoration release tests/pins; four
activation reference files and baseline regressions. It also inspected the
unchanged upstream workflow, six historical commits, both full inventories and
permitted private implementation evidence. No publication-blocking privacy exposure
was identified; excluded actual-data material was not opened.

| Finding | Classification | Attempt 2 disposition |
|---|---|---|
| All 49 selected-source mtimes used extraction times | Medium, publication-blocking consolidation defect | Replaced with exact original tar-member times, labeled units/origin and explicit archive/member mapping; focused reproducible public-inventory validation added. Source hashes retained. |
| Missing explicit dependency/capability warnings and dangling installer doc reference | Medium, publication-blocking consolidation documentation defect | Restored rsync, uncaptured desktop helpers, deliberately unprovisioned browser repairs and default-disabled timer/backup-readiness warnings; provisioner points to existing installation docs. No functionality or permissions enabled. |
| Concurrent host-writable FAT reads/single-download integrity | High, inherited deployment blocker | Recorded source evidence and Safe Eject/exclusive-acquisition requirement; no behavior change. |
| Legacy Stage09 expects 200 from protected listener | Medium, inherited deployment blocker for legacy recovery | Recorded incompatibility with expected 401; future scoped regression/fix required. |
| Catalog checksum comparison includes atime | Medium, inherited deployment defect | Recorded unchanged-archive false rejection and future comparison excluding atime, preserving identity/size/mtime/ctime. |
| Single-threaded public HTTP lacks absolute deadline | Medium, inherited deployment availability concern | Recorded slow-client/ZIP/diagnostic contention; separate qualification required. |

Review 1 independently reconciled all 203 raw member hashes and all 49 selected
source/candidate hashes, and verified payload syntax/manifest/first-party pins.
It confirmed runtime folder/origin configuration, pi-owned 0700 probe/0600 status,
two-second GET retry versus immediate bulk failure and restricted credential modes.
It examined implementation test logs: 34 passes plus one privileged installer skip;
the historical four groups are 27 passes plus one skip, not 28 passes. It did not
rerun those writing tests. [Testing](TESTING.md) records correction validation.

Limits remain: backup/restoration mock system/image effects, activation uses
disposable files rather than power loss, some probe/bulk assertions inspect source,
and maintenance substitutes session validation. Real credential/session/socket/
polkit/browser integration and physical qualification remain unverified. Probe 401
proves challenge reachability, not valid credentials or authenticated file access.
Current and rollback deployed hashes are unknown after access denials; source
equivalence and full Milestone 0 acceptance remain blocked. No Pi access occurred
in attempt 2. See [known issues](KNOWN-ISSUES.md), [baseline](BASELINE.md) and
[roadmap](ROADMAP.md). A provisional draft can proceed only after coordinator-run
final independent review; deployment remains prohibited.

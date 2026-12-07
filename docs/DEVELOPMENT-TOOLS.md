# Isolated local development tools

For installed/enabled/configured/operational/automatic distinctions and the verified
main Trail index, see [the focused integration audit](INTEGRATION-STATUS.md).

This tooling candidate is development-computer only. Cooperative HTTP remains
installed as recorded in the canonical status; these tools do not change the device.
Independent tooling review2/2 accepted commit9898ce14d97e6814069edfb844be12da0884203b, treee4f16da905e2fd69f7a9fbe558cf8f1ebc978071. [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) merged into main under owner approval on December7UTC. Tracked rules and configuration are now on the default branch; the installed environment remains ready in the retained tooling worktree, so no duplicate installation is needed.

The lock targets CPython 3.12, Linux x86_64 with compatible manylinux/glibc wheels.
It contains pytest 9.2.0, Hypothesis 6.170.32, Ruff 0.17.6, Bandit 1.9.4 and
Playwright 1.65.3 plus 11 transitive packages. See [wheel inventory](../tools/dev/wheels.json)
for filenames, SHA256, dependencies, license metadata and entrypoints. markdown-it-py
and mdurl omit license metadata but include MIT license text. Greenlet is MIT/PSF;
packaging is Apache/BSD; other dependencies are MIT, BSD or Apache. Hypothesis is MPL2.
No source build, optional extras or startup `.pth` hooks were accepted.

```sh
sh tools/dev/setup.sh wheels
sh tools/dev/setup.sh browser
sh tools/dev/check.sh properties
sh tools/dev/check.sh browser
sh tools/dev/check.sh ruff > .devtools/ruff.json
sh tools/dev/check.sh bandit > .devtools/bandit.json
python3 -B tools/dev/measure.py sh tools/dev/check.sh properties
```

Native positive controls are selected separately with
`CLOUDSTICK_NATIVE_CONTROLS=1 sh tools/dev/check.sh properties` after approved
native setup. The default suite explicitly skips those controls and provides no
native success evidence. Selected controls and direct native checks fail closed
for missing, changed or unsafe installations. Automatic shell/native task selection
still requires the native checks. Native inventory validation permits only the exact
Bats fixture links qualified from the hash-pinned archive and recorded in the lock.
Targets must match and resolve within its fixture tree; other symlinks and extra
files fail before native execution.

Setup downloads only hash-locked binary wheels from official PyPI, then installs
offline with no compilation into `.venv-devtools`. Initial wheel review used
`python3 -B tools/dev/audit_wheels.py`; this regenerates the lock and should be used
only during an explicitly approved dependency refresh. Review changed metadata and
license text before installing a refreshed lock. Browser installation is separate;
never use `--with-deps`, sudo or sandbox-disabling flags. Playwright reported an
unsupported OS fallback to Ubuntu24.04 binaries on this machine; launch with
`chromium_sandbox=True` succeeded. Browser download provenance is Playwright's CDN,
separate from the verified PyPI wheel hashes.

The wrapper clears inherited PYTEST_PLUGINS/PYTEST_ADDOPTS, disables pytest plugin
autoload and explicitly loads Hypothesis, puts
temporary files/caches under ignored `.devtools`, disables bytecode, and sets umask077.
Existing unittest scripts remain unchanged and runnable as described in TESTING.md.
The two property tests extract only the actual Handler search method via AST and
exercise generated filename URL roundtrips, hidden/symlink exclusion and output cap.
They never execute server initialization. Browser smoke extracts public STYLE/SCRIPT
literals and supplies synthetic markup/API data at a reserved invalid origin with
all requests intercepted; no listening server, cookies, credentials or device calls.
Fresh contexts and browsers close in finally. Desktop1440/mobile390 screenshots
and measured outputs remain ignored. This is limited synthetic UI coverage, not
full accessibility, operational, browser or hardware acceptance.

Read-only scans use Ruff and Bandit defaults; there is no tracked Ruff configuration. Exit1
means findings. Baseline: Ruff133; Bandit100 (87low/13medium), zero scan errors.
No fixes, formatting or blanket suppressions were applied. Ruff covers unused imports,
style and selected safety rules; Bandit flags subprocess/exec/assert/exception patterns
without establishing reachability or exploitability. Synthetic unused-import/eval
canaries were detected. These findings need scoped triage, not automatic app changes.

OSV official querybatch checked names/versions for all16 locked packages, returning
no matches at evaluation time. Only names/versions were sent. Hash verification and
metadata/entrypoint review are bounded supply-chain checks, not third-party security
certification. Bandit loads local stevedore plugins; pytest plugin autoload is isolated;
Hypothesis extras and optional services are absent. Playwright explicitly downloads
browsers and can access networks unless intercepted, as this smoke does. No MCP,
duplicate CLI integration, hooks, daemon or global settings were added.

Observed development-computer overhead (single warm invocation, no production claims):
properties0.77s/45452KiB peak childRSS, Ruff0.015s/29544KiB,
Bandit0.93s/40592KiB, browser1.76s/139140KiB. Environment227336KiB;
downloads/browser/artifacts approximately785960KiB at initial measurement.
RSS is resource.RUSAGE_CHILDREN high-water reporting, not aggregate process-tree RAM.

Rollback: from this worktree root remove only `.venv-devtools` and `.devtools`.
Tracked tooling can be reverted separately after review. Never remove global caches,
existing environments or production files. No commit, publication, merge or Pi action
was performed by the implementation worker.

## Automatic task selection

At task/session start the coordinator reads AGENTS, HANDOFF, BASELINE, canonical
PROJECT-STATUS/NEXT-STEPS/CHANGELOG/KNOWN-ISSUES and the existing private
COORDINATOR/STATE/DECISIONS authorization records. Verify approved scope, owned
paths, base/staged content, acceptance, environments, dependencies and persisted
attempt counters before development. Neither this policy nor a roadmap is approval.
Classify changed functions as well as filenames: STYLE/SCRIPT or public HTTP handler
changes in server.py select browser smoke; its search changes also select properties.
Unknown classifications require bounded inspection before choosing checks. Never
substitute arbitrary live URLs, Pi, production calls or real data for fixtures.

Use these routes explicitly in native dispatch and verify actual headers/argv:
ordinary development/testing gpt-6.1-sol medium; notes/docs/routine status gpt-6-luna
low; difficult architecture/critical integrity gpt-6-astra high. Independent notes,
research and architecture use the existing fixed `~/.local/bin/raspi-agent` role
launcher, not inherited Full Access chat; independent consultation uses that fixed
review route with the coordinator's approved role/task file. No review launch by
implementation workers. Keep existing model unless authorized routing specifies
otherwise; no automatic effort above high. At most two native workers, no nested
teams and persistent per-operation two-attempt limits; restarts do not reset them.

| Task class / example | Automatic selection inside approved scope |
| --- | --- |
| Docs/status only, docs/NEXT-STEPS.md | Status renderer write/check if JSON summary changes; renderer check, diff/privacy; no application or browser rerun |
| Pure Python bug, backup_catalog.py | Relevant existing catalog/backup tests during development; search properties only if search inputs changed; post-change Ruff and Bandit; relevant final provenance/integrity/regressions; fixed independent review |
| UI layout, server.py STYLE/SCRIPT | Targeted website regressions; offline browser desktop/mobile; Ruff/Bandit because Python container changed; relevant final regressions; fixed review |
| Auth/download security or public web handlers | Targeted auth/download/bulk/deadline tests as affected; search properties if relevant; Ruff/Bandit plus offline browser; final relevant baseline/provenance/integrity regressions; fixed review, critical integrity consultation when justified |
| Dependency refresh / tooling wrapper | Approved wheel download/hash/license/entrypoint/dependency review and official OSV names/versions only; environment validation, impacted properties/browser/scanner canaries and controlled fresh-process persistence; fixed review |
| Routine worker status | Existing native task evidence and task-update/worker_done only; no app/scanner/browser suite or routine polling commits; Umlando once completion/real stop |

Tracked policy.json is a small declarative scenario inventory, not a dispatch engine.
The existing coordinator selects specific `check.sh` commands and exact existing
regression scripts from TESTING.md. Multiple applicable classes combine checks.
Record why a property/test is relevant; do not run the full 87 again for docs/wrapper
edits with unchanged application/test inputs. After Python/security edits scans are
read-only, retain findings for scoped triage, never blanket suppress or auto-fix.
Before repeating any check, consult existing STATE/native task reports for successful
compatible evidence keyed by relevant source-content hashes, exact command, tool
version, configuration hashes and environment/platform. Changed relevant inputs or
unresolved failures require a rerun; expected scanner exit1 findings are findings,
not a clean pass. Missing/skipped/blocked review is never reusable acceptance.

Selected integrations: native Orca Run/Task/coordinator roles and existing sidecar
ledger; existing gh plus connected GitHub; fixed independent reviewer; these five
local tools; existing Decision Gate for genuine approval forks; Umlando once at
completion or real stop. Pitwall/Regia/FleetMonitor already available are optional
observers. AgentPool is an optional manual queue without account routing/new hooks.
SQLite has no current application database use. Ensemble is redundant/not selected;
do not spawn its teams. Preserve all global plugin settings and existing CodeRabbit
and Pullfrog configuration. Collect actual reviewed SHA/checks/comments; draft skip,
pending or prior-SHA success is not current approval. Do not invoke new external
review posts/paid runs. Only after fixed acceptance of exact staged tree and valid
publication authority may the coordinator publish a sanitized report/draft PR via
existing GitHub. No automatic merge, release or deployment.

Trail remains targeted structural-only, explicit approved worktree/cache paths;
use DO_NOT_TRACK=1 TRAIL_CLOUD=0 TRAIL_NO_FETCH=1 GRAFT_NO_GITIGNORE=1
GRAFT_NO_IGNORE=1, no deep/prose/LSP/paid summaries/global hooks. Refresh where
relevant, retrieve bounded context and report structural freshness separately from
missing optional prose. Save only deduplicated approved privacy-safe decisions;
no new decision was required here. No measurable token-savings claim. Tailscale
Funnel is the baseline, not Zrok; diagnostics fixtures may model expected protected
401 probes but never call the network.

Invoke the wrapper by absolute path from any directory, without activating a shell:
`sh /path/to/worktree/tools/dev/check.sh environment` (or properties/browser/ruff/bandit).
All bindings use that wrapper's repository, local Python and ignored temp/cache paths;
user Python path/home/virtualenv overrides are unset and user site loading disabled.
No argument or unknown command exits2; missing environment exits3 with the fixed
approved setup action. No global fallback or implicit setup/browser download occurs.
Setup wheels/browser are explicit separate approved actions, never per-task hooks.

`python3 -B /path/to/worktree/tools/dev/verify_persistence.py` runs controlled fresh
shell/Python processes from outside the repo with a minimal environment and no
VIRTUAL_ENV. It validates tracked policy identity, tool versions, properties/browser,
ignored artifacts and hashes of a fixed allowlist of global configuration files
before/after without displaying content. This does not restart Orca or prove future
agent compliance/platform enforcement; independent fresh fixed CLI review must recover
the six choices from project instructions without this implementation conversation.

## Scoped tooling review corrections

Fixed review1 recovered all six task choices but blocked tree132a429d on three
tooling guards: overflow was recorded without failing; inherited pytest overrides
could load a plugin or alter execution; the wheel hash assertion disappeared with
optimized Python. Implementation2/2 uses explicit browser verdict exceptions for
overflow/request/page errors, clears both pytest overrides, and uses an explicit
hash-mismatch exception before publishing inventory/lock. Offline regressions
exercise actual browser overflow, shell injection canaries, and the wheel verifier
with modified synthetic wheel bytes and mocked release data under normal/-O Python.
At the correction staging checkpoint, ten tooling tests and fresh-process desktop/mobile smoke passed; final review2/2 subsequently accepted this candidate (see final verification record). Initial six-test evidence remains historical. No environment
refresh, application edits, broad application suite rerun or retry reset occurred.


## Final verification record

Ten distinct corrected tooling tests passed; the same ten passed again in fresh minimal-environment processes, alongside16locked-version checks and desktop/mobile offline smoke. Independent review recovered6task selections and verified the guard corrections with14browser-memory and6wheel-memory cases plus environment/pin/syntax/status checks. Read-only fixture restrictions and two corrected reviewer harness errors remain disclosed. No actual Orca restart or guarantee of future agent compliance is claimed. Baseline findings remain133Ruff/100Bandit; they are not233confirmedbugs. No further automatic correction/review cycle is available for this task.


## ShellCheck/Bats finalization (CD-PDI)

Pinned official ShellCheck0.12.0 (GPL3) and Bats1.14.0, commit eb7f42f8d608ac693d7a4b67474f6714ea68cfc5 (MIT-style), reuse retained native prefixes. tools/dev/native-tools.lock.json records archive/manifest hashes and explicit relative prefixes; no global fallback or reinstall. The setup helper is an explicit separately authorized action, never automatic.

Shell language/shebang changes, including extensionless installer, recovery and service setup, select `sh tools/dev/check.sh shellcheck <explicit paths>` and relevant `sh tools/dev/check.sh bats` synthetic contracts, followed by fixed review. Python installer scripts select Python checks. `python3 -B tools/dev/native_persistence.py` verifies fresh-process versions, wrapper ShellCheck, Bats9, expected-failure control, missing-binding closure, old environment versions and global hash preservation. Installation, tracked configuration, functional verification and coordinator-selected future usage are separate claims; no Orca restart, daemon, hooks or OS enforcement.

Owner removed unaccepted Gitleaks from active roadmap: no precommit/publication requirement. Inactive files/install remain in private retained checkout. Manual privacy/diff and accepted independent review/publication boundaries remain. Existing five-tool bindings/guards and unchanged Bats9 evidence are retained.

# Development tooling evaluation

Evaluated December 6, 2026 for **CloudStick Direct**, on the development computer.
This is tooling infrastructure, not an application redesign, Pi deployment or release.
Use [the configured commands and automatic selection policy](DEVELOPMENT-TOOLS.md).
Independent acceptance and the final PR result are recorded in PROJECT-STATUS.

## What was already present

The audited runtime is Orca **1.4.292**, Codex CLI **0.172.0**, Node **24.22.2**,
and Python **3.12.3**. All eight requested Orca plugins were already installed;
none was reinstalled, enabled, upgraded or given new permissions. Existing native
Run/Task/dependency handoffs, explicit role routing, the project coordination
sidecar, GitHub reporting and fixed read-only reviewer remain authoritative.
The default Codex configuration reports Sol/high; that is not evidence of the
primary session's launch settings. New implementation dispatches explicitly use
Sol/medium; fixed consultation launch evidence identifies Sol/high/read-only.

The GitHub connector and `gh` were available. Orca's configured MCP inventory
contained Decision Gate and Umlando; Codex's inspected MCP names included its
existing Node REPL. No additional MCP server or credential was necessary.
Public repository metadata, installed manifests/source entry points, declared
capabilities, official package metadata and documentation were checked. Upstream
repositories were not archived at evaluation; recent commits establish activity,
not reliability or a full security audit. Installed plugin minimum Orca versions
range from 1.4.248 to 1.4.276, below the audited 1.4.292 runtime.

## Selection matrix

“ALREADY AVAILABLE” does not mean selected for automatic execution. Optional views
remain optional, and no global plugin settings were changed. “INSTALL” below means
installed in this topic worktree's isolated development environment.

| Candidate | Classification | Decision and verified boundary |
|---|---|---|
| [Agent Pool & Test Queue](https://github.com/VictorStochero/orca-agent-pool) 1.0.18 | ALREADY AVAILABLE | Optional manual queue. Account routing/global test hooks overlap explicit roles and the two-worker policy; do not install its launchers or hooks. MIT manifest. |
| [Pitwall](https://github.com/sonthh/orca-pitwall) 0.3.0 | ALREADY AVAILABLE | Optional local observation. Manifest includes workspace write and agent/workspace read capabilities; its read-only description is not a sandbox guarantee. MIT. |
| [Regia](https://github.com/cryptosecco/orca-regia-plugin) 0.9.2 | ALREADY AVAILABLE | Optional navigation/context view; not a second task ledger. Workspace write/read, agent read and notifications are already granted. MIT. |
| [Fleet Monitor](https://github.com/mswdev/orca-fleet-monitor) 1.5.1 | ALREADY AVAILABLE | Optional existing monitor, no new remote agents or host access. Settings/notifications declared; trusted worker code is not confined by this list. MIT. |
| [Decision Gate](https://github.com/Tsdsj/orca-decision-gate) 0.1.0 | ALREADY AVAILABLE | Selected only for genuine approval forks, never routine successful steps. Loopback MCP binding inspected; scoped list operation succeeded. Durable approval evidence still belongs in native tasks/ledger. MIT. |
| [Agent Report Umlando](https://github.com/0xskars/agent-report-umlando) 0.1.1 | ALREADY AVAILABLE | Selected once per completion or real stop. Reporting works in this project. Has agent-launch/history/workspace capabilities: do not invoke its summary-agent features or submit private transcripts. MIT manifest. |
| [SQLite Browser](https://github.com/stablyai/orca-plugins/tree/main/plugins/sqlite-browser) 2.0.1 | ALREADY AVAILABLE | Sandboxed UI editor, no declared capabilities. No application database currently justifies use; never open private Orca/session databases for this task. MIT installed manifest; root upstream API did not identify a license. |
| [Ensemble](https://github.com/DueGin/orca-ensemble) 0.5.15 | REDUNDANT | Already installed globally but not selected for Direct. Teams, agent-launch/prompt hooks, workspace creation and terminal access overlap and could bypass coordinator limits. No teams launched or permissions changed. MIT installed manifest; upstream API license ambiguous. |
| [pytest](https://github.com/pytest-dev/pytest) 9.2.0 | INSTALL | Local runner for new properties/tooling tests; existing unittest scripts preserved. Plugin autoload disabled, exact Hypothesis plugin allowed. MIT. |
| [Hypothesis](https://github.com/HypothesisWorks/hypothesis) 6.170.32 | INSTALL | Bounded generated tests of actual extracted search behavior, hidden/symlink exclusion, URL handling and result cap. MPL-2.0 package metadata. No optional extras/service. |
| [Ruff](https://docs.astral.sh/ruff/) 0.17.6 | INSTALL | Fast local read-only Python lint/safety feedback. No auto-fix or formatting. Existing 133 findings are baseline observations, not 133 confirmed bugs. MIT. |
| [Bandit](https://github.com/PyCQA/bandit) 1.9.4 | INSTALL | Local Python security-pattern scan plus a positive synthetic detection canary. Existing 100 findings: 87 low/13 medium, no scan errors. Reachability and exploitability require triage. Apache-2.0. |
| [Playwright Python](https://github.com/microsoft/playwright-python) 1.65.3 | INSTALL | Offline synthetic desktop/mobile functionality and layout checks using public UI literals. Dedicated browser cache and fresh contexts; no live login/profile/server. Apache-2.0. |
| [Playwright CLI and skills](https://github.com/microsoft/playwright-cli) | OPTIONAL | Official CLI supports Node20+ and project-local skill installation. Existing Orca browser handles interactive inspection and the selected Python API handles repeatable tests; avoid duplicate CLI installation now. Apache-2.0. |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | REDUNDANT | Overlaps existing browser and selected test library, adds persistent browser-state/tool exposure. Its official documentation explicitly does not treat it as a security boundary. Apache-2.0; not installed. |
| [Context7](https://github.com/upstash/context7) | OPTIONAL | Plugin discovery found an available uninstalled integration. Hosted queries add network/data/account considerations and overlap primary documentation retrieval. API-key requirements differ by interface in current docs; no account/key purchase or connection made. MIT server code. |
| [Serena](https://github.com/oraios/serena) | REDUNDANT | Symbol retrieval/memory overlaps existing targeted Trail and `rg`. On-demand language-server dependencies and editing/shell surfaces add maintenance and access. Current [license](https://github.com/oraios/serena/blob/main/LICENSE): SolidLSP MIT; Serena application GPL-3.0-or-later. Not installed. |
| [GitHub MCP](https://github.com/github/github-mcp-server) | REDUNDANT | Official server supports restricted toolsets/read-only mode, but connected GitHub and existing `gh` already support this PR workflow. No additional server, broad token or duplicate schemas. MIT. |
| [Trail-Code](https://github.com/trailhq/Trail-Code) 0.29.0 | ALREADY AVAILABLE | Reuse targeted structural retrieval with explicit worktree/cache, no paid/deep/LSP pass, upgrade or global hooks. Structural graph fresh; optional prose context missing makes combined status partial. MIT. |
| [CodeRabbit](https://docs.coderabbit.ai/configuration/file) | ALREADY AVAILABLE | Existing hosted integration is supplementary, not the fixed reviewer. Current main has no tracked `.coderabbit.yaml`; do not import another project's config. Preserve settings; a skipped draft or prior-SHA review is not approval. No subscription purchased. Hosted terms apply. |
| Pullfrog | ALREADY AVAILABLE | Existing on-demand workflow/settings retained unchanged. Optional integration is not triggered; no fresh run or approval claimed. Preserve no-push/no-auto-merge policy and data boundaries. Hosted service, not audited as an open-source local tool. |
| [ShellCheck](https://github.com/koalaman/shellcheck) | OPTIONAL | Useful for a later shell-heavy installer task, including the new small wrappers. Not in default PATH and not installed here; wrappers have contract/syntax checks, not ShellCheck coverage. GPL-3.0. |
| [Trivy](https://trivy.dev/docs/dev/docs/configuration/db/) | OPTIONAL | Broad artifact/OS/container coverage needs database downloads/cache. No container or new OS image is being produced here. Local Bandit plus name/version-only OSV dependency query addresses the narrower current scope. Apache-2.0. |
| Python `time`/`resource` and existing `/usr/bin/time` | ALREADY AVAILABLE | Selected bounded local measurements, no load daemon. Record elapsed time, RSS semantics and disk use; no Pi performance inference. |
| Live gadget/image/network fault tools | OPTIONAL | Synthetic source guards and existing mocks are used now. Actual USB writes, mounts, image operations, failover, restoration and hardware qualification remain separately authorized work. No QEMU, new filesystem engine, containers or Pi tools installed. |

No candidate was labeled incompatible or malicious without evidence. Broad-access
or overlapping candidates were left unselected rather than speculatively declared
unsafe. No new third-party Orca plugin was installed, so no new full-access plugin
consent was required. Existing permissions were observed, not expanded or revoked.

## Supply-chain and permission review

The five selected tools and eleven required transitive packages were downloaded as
binary wheels only, compared with exact official PyPI release hashes, inspected
for metadata/licenses/entrypoints and startup `.pth` files, then installed offline
with full version/hash requirements. See [the lock](../tools/dev/requirements.lock)
and [wheel records](../tools/dev/wheels.json). No source build or install shell script,
optional extras, global package install, OS dependency install or credential read.
The package-name/version-only official OSV query returned no matches for sixteen
packages at evaluation time. This is neither a vulnerability-free guarantee nor
an exhaustive audit of every dependency's source/network behavior.

Playwright has an executable driver and explicit browser download/network powers.
Its browser is local to ignored `.devtools`; all test requests are intercepted,
unexpected requests fail, no cookies or live credentials are supplied, and contexts
close in `finally`. `chromium_sandbox=True` launched successfully without weakening
flags. This host is outside the package's advertised OS set and used its Ubuntu24.04
fallback: successful smoke does not prove general platform support. Browser CDN
provenance is separate from PyPI wheel-hash verification.

Installed Orca manifests, entry paths and source indicators were examined for
network/process/credential/global-write behavior. Indicator matches are navigation
aids, not a security verdict. These existing trusted workers can have broader OS
access than their capability labels imply. In particular, do not turn Agent Pool,
Ensemble or Umlando summarization into another agent launcher for Direct. No plugin
update or global permission/configuration change was made. The fixed reviewer
disables plugins/integrations and nested agents independently of these native views.

## Functional coverage and limits

Existing selected regressions: **87 passed, one root-only skip**. Source properties
initially passed two tests; with policy/wrapper checks the fresh process passes six.
Desktop1440/mobile390 smokes cover synthetic search/navigation, diagnostics success
and error, protected Funnel401 presentation, unavailable health, no page errors,
unexpected network calls or horizontal overflow. This does not verify real downloads,
authentication sessions, successful storage expansion, hardware recovery or all UI.
Existing source tests cover download integrity, request bounds, ZIP failure behavior,
permissions, backup/restoration guards and mocked services; they are not USB hardware
or network interruption acceptance. Current networking is **Tailscale Funnel**, not
Zrok. No Zrok service or alternative diagnostic engine was introduced.

Ruff's unused-import and Bandit's unsafe-eval synthetic canaries demonstrate positive
detection. Scanner findings are retained without suppression or automatic application
edits. No new service, daemon, paid API or uncontrolled retry loop. Per-operation
failures/retries are preserved privately; at most two attempts, and scanner exit1 for
findings is not a broken scanner. No broad suite reruns for unchanged documentation.

Single warm development-computer measurements: properties about0.77s/45,452KiB peak
child RSS; Ruff0.015s/29,544KiB; Bandit0.93s/40,592KiB; browser1.76s/139,140KiB.
Environment about222MiB, downloads/browser/artifacts about768MiB at initial snapshot.
The browser measurement predates expanded assertions; RSS is child high-water, not
aggregate process-tree memory. No idle process is newly installed and no token-saving
or production speed claim is made. Existing plugin overhead was not independently
benchmarked or changed.

## Persistence and removal

Tracked AGENTS rules, policy JSON, scripts, lock and documentation persist in Git.
Fresh minimal-environment processes from outside the repository recovered all sixteen
versions, initially ran six tooling tests and the two-viewport smoke without an activated venv.
The checked Codex/pip/Ruff global configuration hashes did not change. This verifies
fresh-process configuration, not an actual Orca restart or guaranteed future agent
compliance. A new fixed-reviewer session additionally checks task-selection recovery.
Coordinator-driven automatic use is not a background scheduler or sandbox boundary.

Fixed independent review1 recovered all six task rules but blocked tree132a429d
on overflow verdict, inherited pytest overrides and optimized-Python wheel hash
guards. Scoped implementation2/2 adds explicit fail-closed guards and injection/
corruption regressions: ten tooling tests and fresh-process two-viewport smoke pass.
Ruff uses defaults (no tracked Ruff configuration); retained read-only scans report
133 findings and Bandit100, zero scan errors. Final fixed review2/2 remains pending;
prior-SHA policy recovery is not acceptance of this corrected candidate.

Remove only this worktree's new `.venv-devtools` and `.devtools` to remove installed
packages/browser/artifacts. Revert tracked tooling through normal reviewed Git changes.
No global plugin uninstall, credentials or OS rollback is necessary. A fresh checkout
needs its explicit setup once; it must not silently use global executables or download
dependencies on every task. Further tool additions or upgrades repeat the pin/security/
smoke/review process within the owner's authorization.

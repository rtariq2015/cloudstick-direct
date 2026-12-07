# Integration state audit

Audited December7,2026 UTC for CloudStick Direct. This distinguishes software
presence from demonstrated use. No production application or Pi was accessed or
modified. Existing passing tests were reused where relevant content was unchanged.

## State definitions

- **Installed:** files/package/app are present.
- **Enabled:** Orca or the connector admits use; CLI tools are available on demand.
- **Configured:** a project binding, command or explicit selection policy exists.
- **Operational:** the stated bounded function succeeded, not every advertised feature.
- **Automatic:** evidenced coordinator selection or runtime hook. Instructions are
  not OS enforcement, and a running plugin is not proof of automatic task usage.

## Consolidated matrix

| Integration | Installed | Enabled | Direct configuration | Operational evidence | Automatic usage for Direct |
|---|---|---|---|---|---|
| Trail-Code0.29.0 | Yes, existing CLI | On demand | Main structural map now configured; earlier tooling-worktree map retained | Main59Python files/816nodes/2102edges, graph freshness and file skeleton retrieval pass | Conditional coordinator policy; actual build/retrieval recorded in this audit and earlier tooling tasks. No universal hook/compliance guarantee |
| GitHub MCP, standalone official server | No separate server | No separate server | Deliberately not added | Not separately tested; do not confuse it with the connector below | No; redundant for current tasks |
| Existing GitHub connector/MCP tools and `gh` | Yes | Yes | Repository binding and approved publishing workflow | Repository read succeeds now; earlier PR5 create/update/merge and current metadata reads succeeded | Coordinator-selected for authorized GitHub tasks; observed, not a new server |
| Context7 | No connected install | Catalog available, not connected | None; optional | No invocation; no claim of functionality | No; not currently justified |
| Serena | No detected local CLI/MCP/skill | No | None; not selected | Not tested | No; overlaps existing structural retrieval for this repository |
| CodeRabbit | Hosted app present | Yes | Existing repository/app settings; no tracked config file | Latest PR5 check completed **SKIPPED**, no code review. Historical review evidence is separate | A check was automatically emitted, but draft review was skipped; automatic code-review coverage not established |
| Pullfrog | Existing hosted integration/workflow | On demand per dated saved settings | Review-only/no-push policy, manual-dispatch workflow preserved | Historical PR2 workflow and `pullfrog` check succeeded, but `pullfrog-approval` **FAILED** with outstanding feedback. No current run; account settings not revalidated in UI | Automatic PR reviews/fixes disabled in saved settings; coordinator may use only within explicit bounded review authority |
| Agent Pool & Test Queue1.0.18 | Yes | Running | Optional manual view/queue; no new account-routing or hooks | Panel-open smoke passed; real queue/routing not exercised | Not selected as an automatic launcher/test wrapper |
| Pitwall0.3.0 | Yes | Running | Optional observer | Panel-open smoke passed; telemetry accuracy not independently validated | Existing tool hooks declared, not proof of complete Direct telemetry; not a required stage |
| Regia0.9.2 | Yes | Running | Optional context/navigation view | Panel-open smoke passed | No required automatic task stage; internal behavior beyond manifest not certified |
| Fleet Monitor1.5.1 | Yes | Running | Optional observer | Panel-open smoke passed; metrics not independently validated | No required automatic task stage |
| Decision Gate0.1.0 | Yes | Running; MCP admitted | Genuine approval forks only; native ledger retains authority | Project-scoped list operation returned successfully | Conditional coordinator selection; no fake approval card was created for testing |
| Agent Report Umlando0.1.1 | Yes | Running; MCP admitted | One report per completion or real stop | Actual project report calls succeed | Coordinator automatically reports completions/stops; separate summary-agent feature not used |
| SQLite Browser2.0.1 | Yes | Idle/on demand, approved | No application database integration needed | Editor opened a synthetic-only SQLite fixture; no full plugin SQL-query roundtrip claimed | No automatic database task selected |
| Ensemble0.5.15 | Yes | Running globally | Explicitly unselected for Direct | Runtime presence only; team launch intentionally not tested | Its global launch/prompt hooks exist; no Direct team was invoked. No competing orchestration activated |
| pytest9.2.0 | Yes, retained local venv | On demand | Explicit wrapper, isolated plugins, local caches | Ten tooling tests passed; sixteen locked versions rechecked | Selected by task rules; actual prior coordinator-invoked runs evidenced |
| Hypothesis6.170.32 | Yes, same venv | Exact pytest plugin allowed | Bounded properties of actual search behavior | Two source-property tests within the ten-test suite passed | Only when relevant properties/inputs change, not every task |
| Ruff0.17.6 | Yes, same venv | On demand | Read-only scanner/default rules; no auto-fix | Synthetic canary detected; baseline133findings retained | Python/security task stage policy; actual prior scans evidenced |
| Bandit1.9.4 | Yes, same venv | On demand | Read-only scanner; no blanket suppression | Synthetic canary detected;100baseline findings, no scan errors | Python/security task stage policy; actual prior scans evidenced |
| Playwright Python1.65.3 | Yes, same venv/browser cache | On demand | Offline fixture, intercepted network, fresh contexts/sandbox | Desktop/mobile smoke and overflow-negative guard checks passed | UI/public-web task stage policy; actual prior runs evidenced |

The five packages exist in the retained **tooling worktree**, not a duplicate venv
in main. Its absolute wrapper resolved all sixteen versions from outside the repo.
Fresh worktrees still need the documented explicit one-time setup. No global fallback
or per-task automatic download was introduced. Automatic selection is coordinator
policy within approved tasks; it does not independently authorize any operation.

## Trail index and usage verification

Before this audit, main's explicit `trail status` reported `codeMap:null`. Earlier
successful indexing applied to the tooling worktree and did not prove main indexed.
This audit built a **structural-only** map of public `installer`, `tools`, and `tests`
directories in ignored `.devtools/trail-map`;59files parsed,816nodes/2102edges.
Freshness reported graph ok, no added/removed/changed/stale files, and status reported
inSync. A skeleton query resolved the actual browser verdict/main/route functions.
No optional LLM prose was generated: missing context summaries/pending summary IDs
are not failed structural indexing. No `--deep`, LSP, cloud, paid call, update or init
hook was used. No learnings/session-history import was requested.

Use the current worktree as the root, never silently analyze main for changed code
in another worktree. Commands must pass the explicit graph directory. All invocations
in this audit set `DO_NOT_TRACK=1 TRAIL_CLOUD=0 TRAIL_NO_FETCH=1 TRAIL_NO_LOOK_BACK=1
TRAIL_NO_HOOKS=1 GRAFT_NO_GITIGNORE=1 GRAFT_NO_IGNORE=1`, with a project-sidecar
TRAIL_HOME. Build was bounded with `--only-dir installer --only-dir tools --only-dir
tests --include-dir tools --no-gitignore --no-ignore`. The installed tool generated
local `.graft/config.json` containing only `includeDirs:["tools"]`; `.graft/` is now
ignored so it and index artifacts cannot be accidentally published.

For future approved source analysis, the coordinator checks graph freshness, then
uses one relevant bounded `skeleton` or `callers` query before changing a symbol,
unless the same-content result is already recorded or `rg` is more appropriate.
Record the choice and evidence. Docs/status-only work skips code indexing. Do not
infer universal usage from instructions: this audit establishes policy plus observed
invocations, not automatic interception of every future agent request.

## Skills and MCP distinction

Orca listed55installed skill records. Relevant installed skills include orca-cli,
orchestration, plugin-management, openai-docs and skill-installer; unrelated document,
template and media skills are not new Direct integrations. No separate Trail,
Context7, Serena or Playwright CLI skill was detected in that inventory. The selected
Python Playwright test library does not require an agent browser skill.

Orca's configured MCP inventory lists Decision Gate and Umlando. The inspected Codex
config names its existing Node REPL. The connected GitHub tool surface is operational
but is not proof that the standalone official github-mcp-server is installed locally.
Plugin discovery explicitly distinguishes Context7 catalog availability from an
installed connection. No credentials, private settings or session databases were read.

## Additional integration decisions

- **GitHub MCP:** no new installation. The current connector already covers repository
  reads and approved PR operations; the official server's restricted toolsets/read-only
  modes would matter if a future environment lacked this connection. See [official
  configuration](https://github.com/github/github-mcp-server/blob/main/docs/server-configuration.md).
- **Context7:** no connection now. Current code is predominantly Python standard
  library, with existing primary-documentation retrieval for development tools.
  A future library-heavy task could justify documentation-only queries; it must not
  submit private source/config or assume hosted account/API terms. [Official docs](https://github.com/upstash/context7).
- **Serena:** no installation now. Trail plus `rg` provides the currently needed
  bounded structural search across this small Python repository. A demonstrated need
  for compiler/language-server precision could justify reassessment; on-demand language
  server downloads, edits and shell surfaces must be reviewed first. [Official security
  documentation](https://github.com/oraios/serena/blob/main/docs/02-usage/070_security.md).

Existing plugins remain installed and enabled as found; no permissions or global
settings were expanded, and no optional queue/team/cloud operation was launched to
manufacture a green result. Saved Pullfrog settings and its earlier setup status had
stale “unexercised” wording; later public PR2 run evidence supersedes that historical
wording. The successful workflow was not approval: the historical `pullfrog-approval`
check failed. New independent verification accepted the main Trail configuration;
canonical PROJECT-STATUS records this audit and distinguishes its reporting-only
corrections from the accepted configuration.

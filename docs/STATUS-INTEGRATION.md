# Unified status and communication architecture

## Source coverage update — 2026-12-06T01:54:58Z

The approved R1 read closed the six inventoried source gaps: all 49 original hashes
are confirmed across two dated collections, with no payload change.
[Source coverage limits](DEPLOYED-BASELINE.md) remain distinct from device health.
Earlier advisory records retain their 43/6 context and reviewed SHAs; their gap
statements are superseded. No diagnostic exporter or AI application integration was added.

## Final advisory comparison — 2026-12-06T01:33:49Z

ChatGPT reviewed three attached screenshots and agreed with the bounded approach. [Supplemental Pullfrog review](https://github.com/rtariq2015/cloudstick-direct/pull/2#pullrequestreview-6207467418) of exact `b1bafa4` found no blocking report issues and one timestamp-label correction, now applied. Pullfrog had no image input; coordinator and ChatGPT supplied visual assessment. Its public-handler paraphrase is qualified against source in the [combined report and proposed plan](EXTERNAL-WEBSITE-REVIEW.md). No app/Pi changes, further review runs, implementation, merge or budget reset. Six source gaps and prior code findings remain; owner reviews the proposed next scope.

## Current external-observation clarification — 2026-12-06

The owner wants **external website observation, not ChatGPT integration into the application**. A bounded owner-authenticated Orca browser review has now occurred; see [coverage, safe screenshots and limitations](EXTERNAL-WEBSITE-REVIEW.md). Structured status contains separately dated browser snapshots. No AI software, live exporter, automatic messaging engine or device-control bridge was implemented.

The source-only assessment below describes the earlier reporting task. Its statements about no new measurements apply to that earlier task, not the later bounded observation. Future adapter ideas are unimplemented proposals, not the selected approach or authorization to build.

The selected workflow is existing Orca observation → sanitized GitHub report → owner-authorized ChatGPT advice → coordinator verification/comparison with PR reviewers → bounded proposed plan. Logins are not shared between sessions. Recommendations never grant fix, device or merge authorization. No repeated permission prompt is needed for observations already covered by the current bounded scope.

Updated: **2026-12-05T22:54:30Z (UTC)**. Milestone0. This implements repository
reporting and evaluates device integration **from existing source and prior evidence**.
It installs no service, adds no subscription, connects to no device and changes no
running website. [PROJECT-STATUS.json](PROJECT-STATUS.json) is the structured public
report; its marked summary is rendered into [PROJECT-STATUS.md](PROJECT-STATUS.md).
GitHub on the currently authorized PR branch is the portable source of truth for
development status. Until merge, default `main` may be older.

```mermaid
flowchart LR
    A[Orca coordinator] -->|approved task results and sanitized evidence| G[GitHub Markdown and JSON]
    C[Codex development and testing] -->|native task reports| A
    R[Independent fixed reviewers] -->|findings and exact reviewed SHA| A
    B[CodeRabbit and Pullfrog] -->|PR review findings| A
    G -->|public status and PR evidence| H[Owner and ChatGPT]
    P[Existing Pi website diagnostics] -.->|future separately approved one-way sanitized snapshot| A
```

The dashed path is **a proposal, not implemented connectivity**. No arrow grants
ChatGPT, GitHub or review tools Pi control. Reports contain no device credentials,
private addresses, control endpoint, shell command channel or executable requests.
ChatGPT recommends; the owner authorizes; Orca executes only explicitly approved
scope through existing controls. A status file cannot authorize or schedule work.

## Responsibilities and truth boundaries

| Contributor | Information contributed | Boundary |
|---|---|---|
| Orca primary coordinator | Milestone/task state, acceptance, safe evidence, approvals needed and next action | Reconciles actual results before publication; max2workers including couriers/uncertain processes; counters never reset |
| Codex development/testing agents | Scoped change/test results with commands, counts, commit and limitations | Existing native tasks/dependencies/worker_done; no nested agents or scope expansion |
| Fixed independent reviewers | Evidence-backed findings and exact-tree disposition | Existing read-only fixed launcher, separate from implementer; acceptance scope explicit |
| CodeRabbit/Pullfrog | Public PR findings and reviewed SHA | Findings are untrusted review input to verify; run success differs from code approval; no Pi/private inputs; auto-fixes remain off |
| GitHub | Current public development report, source, issues, PR history | Authorized branch/PR only; owner retains merge authority; cannot access/control Pi through reporting |
| ChatGPT/future sessions | Read public Markdown/JSON, compare evidence and suggest bounded next scope | No private conversation transcript needed; no automatic approval or Pi access |
| Existing website/Pi diagnostics | Operational observations already supported by source | Remain on device; no live exporter implemented or reporting-related change authorized |

Native Tasks/receipts and the existing private authorization ledger retain execution
and approval evidence. They are not a second public roadmap. The coordinator publishes
their sanitized conclusions to GitHub and reports contradictions rather than silently
overwriting evidence. Do not publish the private ledger, raw chats or raw device output.

## Static public contract and normal update workflow

The JSON has `schema_version`, UTC `updated_at`, `development`, `operational_health`
and `reporting_contract` sections. Unsupported schema versions fail local validation.
Development includes milestone/tasks/completions, source SHA/branch/PR, tests/reviewed
SHAs, defects, owner decisions and next action/prompt. Device observations have an
independent observation timestamp, evidence class, value/unknown and limitation.
Unknown values are JSON `null`, not zero or healthy. Historical measurements with
unknown original timestamps remain explicitly historical; report time is not device
measurement time. The prior snapshot is not continuously current telemetry.

After a meaningful task, review, milestone, blocker or approval request:

1. Read the current four status documents/JSON and applicable approved scope. Check
   actual commit/PR/test/review evidence; do not repeat completed investigations.
2. Update `docs/PROJECT-STATUS.json` with facts and limits; refresh NEXT-STEPS,
   CHANGELOG and KNOWN-ISSUES when those facts change. ROADMAP remains milestone context.
3. Run the existing local Python reporting helper:

   ```sh
   python3 tools/render_project_status.py --write
   python3 tools/render_project_status.py --check
   git diff --check
   ```

4. Inspect changed paths, links and privacy. Batch reports into the authorized task
   commit/PR update, or one meaningful reporting-only commit. No polling/activity-only
   commits, app test reruns or repetitive code-review cycle for factual reporting.
   Substantive application/installer changes retain their normal tests/review gates.
5. Verify ordinary push/PR state and record the reporting commit in PR metadata and
   coordinator state. Do not merge. The report records last verified source/project
   SHA at preparation, and file history/live PR resolves the report's own commit;
   no self-referencing SHA-update loop. If publication is blocked, report that fact.

The helper uses only Python's standard library and local report files. `--check`
is read-only; `--write` changes only the marked Markdown summary. It makes no network,
GitHub, shell, SSH or device call. It does not collect facts, attest tests, enforce
all privacy rules or create authority. The coordinator still verifies evidence.
No background synchronization, daemon, hook or cross-conversation bridge is claimed.

Public readers can retrieve both files using ordinary GitHub/raw-file access to
branch `rtariq2015/milestone-0-baseline`; they need no device connection. Read the
report's observation times and reviewed SHA before using any value. Unapproved tools
receive no extra permissions from the JSON format.

## Existing diagnostics: source evaluation, not new live tests

Paths below refer to `installer/payload/`. The website and accessible Guardian/storage
source match recovered deployed originals. The later approved six-file export closed
all inventoried source gaps;49 original hashes are confirmed across two dated collections.
No endpoint or script below was invoked for this reporting task.

| Operational field | Existing source/input | Interpretation and export constraint |
|---|---|---|
| USB gadget/status | Website `server.py:330` diagnostics reads systemd state/refresh age; storage audit reads image metadata and controller attachment | Export safe enum/capacity only, never image/data paths or contents. Gadget active/exited can be normal; read-only VFAT is not a consistent snapshot |
| Website availability | Diagnostics tests alternate loopback listener, expecting401 on protected8091 and200 on local8092; Guardian checks local site |401 proves challenge reachability, not authenticated download. Service active alone is not availability. Never publish private endpoint |
| Wi-Fi Guardian | Diagnostics reads Guardian/clock timers, Wi-Fi connection and recovery setting; existing Guardian maintains checks | Raw diagnostic `status` may contain Wi-Fi profile/SSID: exclude it. Enabled timer/recovery configuration is not successful failover or captive-portal recovery |
| Tailscale | Diagnostics checks agent/configuration and published public-probe status | Export safe reachability/configuration enum only, never tailnet JSON, addresses, DNS/device identifiers or private Funnel URL |
| Backup/restoration readiness | `storage_manager.py:35` reads existing published backup-status JSON; `audit():85` returns capacity/service/readiness information | Catalog counts are inventory, not independent checksum verification or successful physical restore. Current catalog remains unread; `production_resize_enabled` false and reference activation disabled do not qualify live recovery |
| Storage capacity | Storage audit reads image stat and root disk free; website displays capacity | Export numeric aggregate bytes with units/time, not file inventories, host identifiers or mount detail. Image size and available disk space are different measurements |
| Memory | Website `?cs4=health`, `server.py:635` reads MemAvailable/MemTotal/swap, temperature/Wi-Fi/uptime | Memory fields are MiB in source. Allowlist only required aggregates; do not export Wi-Fi identifiers or raw system files. No fresh memory measurement taken here |
| Service health | Diagnostics checks units; storage audit returns service map | Distinguish service, socket and timer states; inactive oneshot between runs is not failure. No whole-device green status inferred from partial checks |
| Installed version | UI8.2, support7.0 and storage8.3.3-readiness are existing component labels | No verified unified installed Git SHA/build stamp. Source-hash evidence covers49/49 inventoried files across two dated collections; that does not imply an installed release version |

Read-only JSON route candidates are relative paths `/?cs4=health`,
`/?cs4=diagnostics` and `/?cs4=storage-manager`. Public access uses the existing
authentication boundary; port8092 remains local/unauthenticated and must not be
exposed as a reporting bypass. No credentials are provided to GitHub, ChatGPT or bots.

Important current limitations:

- GET opens the mount/shared folder before diagnostics/health dispatch. A missing
  mount can return503 before the diagnostic screen; do not use that response alone
  to distinguish a stopped website from a USB/mount problem.
- Diagnostics execute several bounded commands and network probes; storage audit
  may be relatively expensive. Repeated remote polling can contend on Zero2W with
  downloads/refresh. No polling interval or live collector is approved/installed.
- Public-probe freshness uses local boot identity and monotonic age, max360seconds.
  Validate boot/freshness locally before exporting a safe result; exclude raw boot
  identifier. Exporting a stale `ok` boolean without observation time is unsafe.
- Clock diagnostic freshness uses a separate1200second check. Original observations
  and known clock-status failure limitations remain separate from new source inspection.
- Backup publisher writes local status and clock publisher updates a local file.
  **Do not run publishers for reporting. Never invoke Guardian `--apply`, repair,
  resize, backup, restore or maintenance actions to obtain a health report.** Read
  existing safe snapshots only through a separately approved route.
- Logs/support/search/recent/files routes can reveal confidential logs or USB names/
  contents. They are not public-report sources, even if a UI calls an export sanitized.
- The mtools package query was missing; optional command/dependency availability and
  permission/readability checks need their own approved scope, not an installation.

## Future optional one-way integration — proposal only

If the owner later approves integration, reuse existing snapshots/diagnostics and
the coordinator's existing authorized collection path. A narrowly scoped local
adapter could validate timestamps/units, allowlist aggregate fields, discard all
free-form strings/identifiers and publish only a reviewed snapshot in the existing
JSON. No new Pi service or website change is necessary to propose that path; actual
collection, packaging or website/version changes need their separate exact approval.

Each future metric should include `name`, `value` or null, units, `observed_at`,
evidence class, freshness/unknown status and limitation. Specify stale thresholds,
atomic publication, source permission and resource limits before implementation.
Do not place tokens in source/URLs, enable webhooks to the Pi, create maintenance
commands in JSON, or give an external reviewer a diagnostic control path. The
existing disabled repair/restore boundaries must remain intact.

For now: static GitHub Markdown/JSON reporting is implemented; live diagnostic
integration, installed-version stamping and all device modifications are deferred.
The six protected-source gap is now closed by the later bounded read. Full baseline
acceptance, inherited findings and separate hardware/owner merge boundaries remain.

# CloudStick Direct working rules

## Deployed-source index selection

For deployed-source questions use the separately bound private snapshot/index and
SOURCE-MAP evidence classes described in docs/DEPLOYED-SYSTEM-INTELLIGENCE.md.
Development questions use the development checkout/index. Never silently substitute
public candidate code for a differing deployed hash or historical evidence for current
device state. Require freshness and exact source mapping; disclose parser/relation
gaps. Use DO_NOT_TRACK=1, CI=1, invocation-local TRAIL_HOME and explicit root/cache;
no deep/network summaries, init/hooks, learning writes or cache/source staging.
Unknown source stays excluded pending separate allowlist/privacy approval. This
selection policy grants no SSH, privileged read, source export or device authority.

Resolve each historical file's public_commit override and checksum observation date
from SOURCE-MAP before using its graph answer. The44file historical view includes
an older maintenance version from a different commit; current/development maintenance
code and the five excluded public counterparts are references only. See
docs/COVERAGE-MATRIX.md for parsed/present/excluded layers and explicit limits.

## Existing-agent SSH context readiness

Before an explicitly approved SSH task, run `python3 -B tools/ssh_context.py --check`
and use its importable resolver to obtain private caller context. See
[SSH-READINESS.md](docs/SSH-READINESS.md). Prefer valid inherited SSH_AUTH_SOCK;
when absent recover only existing user-manager registration. Invalid context stops.
Never switch agents, unlock/add keys, edit global configuration or prompt for passwords.
Readiness grants no remote-operation authority: retain exact task/owner/DecisionGate,
package and pinned host-trust approvals. Maximum two failed operations; preserve old
counters. Never blindly reconnect or replay after uncertain remote effects. A reconnect
is a new connection for a newly authorized task, not resumption of unknown effects.
No unattended authentication promise when asleep/offline/locked or agent unavailable.

## Decision Gate continuation limits

Use [DECISION-GATE.md](docs/DECISION-GATE.md) for genuine task-bound approvals.
Keep ask_decision/wait_decision active on the same card while waiting. The installed
plugin cannot awaken an ended coordinator turn; the tested native waiter ended
pending and is not a qualified unattended default. One explicit mobile chat owner
decision is the supported fallback, recorded/mirrored to the exact card when possible.
Never infer approval from pending/history alone. Re-read exact scope/option IDs and
existing one-use receipts before effects; reject/dismiss authorizes no action.
Preserve old retries and claimed/completed receipts across sessions. No new daemon,
bridge, nested worker or promise of offline wake/crash-proof exactly-once effects.


## Automatic local tool selection in approved tasks

At every new task/session read canonical status, approval and changed paths, then
apply [DEVELOPMENT-TOOLS.md](docs/DEVELOPMENT-TOOLS.md#automatic-task-selection)
and tracked tools/dev/policy.json. The existing coordinator automatically invokes
the selected checks during approved sessions, using durable same-content evidence
deduplication; setup/downloads are separate explicit actions. Documentation/status
only: renderer, diff and privacy. Python changes: targeted tests, relevant properties,
read-only Ruff/Bandit and final relevant regressions. UI/public web handlers: also
offline browser smoke. Dependencies/tooling: wheel/license/hash/OSV checks, impacted
smokes and fresh-process persistence. Fixed raspi-agent independent review precedes
authorized sanitized draft publication; skipped/pending review never means approval.
Unknown scope requires classification before execution, never broad/live testing.
Max two workers and persistent two-attempt/approval rules remain authoritative;
this is agent policy, not an OS scheduler, sandbox or resource enforcement boundary.
Ensemble teams are not selected and must not be spawned for this project.

Milestone 0 recovers existing source; it does not authorize a rebuild or deployment.
Read HANDOFF.md and docs/BASELINE.md before work. Preserve existing exports privately.
Use synthetic fixtures, isolated local directories and existing tools. Never import
data archives, images, credentials, private endpoints or raw device logs. Do not
install dependencies or change global configuration without approval.

No Pi changes, live tests, service/network/Funnel/auth changes, image replacement,
scanner connection, force push, merge or release are authorized by this baseline.
Independent review precedes publication. The coordinator owns authorization and
the persistent maximum two attempts; workers do not reset counters or nest agents.
Preserve the existing Pullfrog workflow; do not trigger its optional integration.
Keep caches, .trail, graft and private evidence out of commits.

Local tests: docs/TESTING.md. Root-only tests remain skipped; do not use sudo to
make a test pass. A simulated pass never establishes hardware acceptance.

## Persistent public status reporting — owner approved December 5, 2026

At a new session/task and after compaction, read docs/PROJECT-STATUS.md (especially
“Latest Project Update for ChatGPT”), docs/NEXT-STEPS.md, docs/CHANGELOG.md and
docs/KNOWN-ISSUES.md before acting. Until owner-approved merge, use the authorized
PR branch, not stale main-only documentation. Existing HANDOFF/BASELINE/ROADMAP
remain technical/milestone context, not competing status trackers or approvals.

After meaningful task completion, independent review, milestone, blocker or approval
request, refresh the relevant status documents before the task's final handoff.
The PROJECT-STATUS summary is authoritative public context; NEXT-STEPS holds exact
priority/action/owner prompt, CHANGELOG completed chronology, KNOWN-ISSUES unresolved
defects and blockers. Include UTC update time, milestone, active/completed/remaining
tasks, verified commit and PR/branch, test counts/commands/evidence limits, CodeRabbit,
Pullfrog and independent results with reviewed SHA, outstanding defects, Pi-change
state, approval decisions and exact next action/suggested prompt. Link stable evidence.
Label historical physical observations, simulations and unverified claims separately.
Never turn a successful review-run check into code approval or a prior-SHA review
into current-head approval. Report failed/skipped/pending checks honestly.

Automatically include these reports in the currently authorized branch/PR; batch
with the meaningful task commit, or one reporting-only commit when warranted. Do
not commit routine worker polling/activity. Verify facts, links, diff and privacy;
reporting-only updates do not require new application test runs or a repetitive
independent-review cycle. Substantive application/installer changes retain existing
validation/review requirements. Do not merge without explicit owner approval.

Record the last verified project SHA at report preparation; readers can resolve the
reporting commit from GitHub file history/PR head. Record its actual publication SHA
in PR metadata/coordination state afterward. Do not make a second commit merely to
embed a report's own SHA. Recheck remote state before claiming publication success.

This is coordinator-driven workflow during approved runs, not an installed daemon,
cross-conversation bridge, schedule, hook or paid integration. No Pi access/change
is required for reporting. Do not publish credentials/private addresses, endpoint
details, patient information, confidential logs, private device state or raw chats.
When publication authority/capability is missing, retain safe local evidence and
report the publication blocker without bypass. Status maintenance grants no new
execution scope, permission, retry reset, hardware acceptance, auto-fix or merge.
Continue only explicitly approved dependency-ready work; stop at genuine blockers.

The owner's unified reporting amendment uses docs/PROJECT-STATUS.json as the
structured public report and docs/STATUS-INTEGRATION.md for contributor/diagnostic
boundaries. Keep development state separate from device health; every observation
needs its own time, evidence class, units/unknowns and limits. Report-time is not a
measurement-time. Current health is unknown after a dated snapshot; never turn an
old successful observation into a live green state or infer installed Git version
from UI labels. No new Pi or website change/live export is authorized for reporting.

Edit JSON, then run `python3 tools/render_project_status.py --write` and `--check`
to synchronize the marked Markdown summary. The helper is local/standard-library
only; it collects no facts and contacts no host. Update NEXT-STEPS/CHANGELOG/
KNOWN-ISSUES as relevant. GitHub is the portable development-status source of truth;
native receipts and the private authorization ledger still prove execution and
approval. Reconcile contradictions, never publish raw private records. External
review tools and ChatGPT receive sanitized status, never Pi credentials/control.


CD-PDI tooling selection: shell language/shebang changes, including extensionless installer, recovery and service setup, select pinned ShellCheck and relevant synthetic Bats via tools/dev/check.sh; Python installer scripts retain Python checks. Native bindings and fresh-process verification are in tools/dev/native-tools.lock.json and native_persistence.py. Owner removed unaccepted Gitleaks from active roadmap; no Gitleaks precommit/publication gate. Manual privacy and fixed review boundaries remain, with no hooks or daemon.

## Development priority — owner authorized December 10, 2026

The objective is a functional unified CloudStick Direct installer and management
application. The unified installer is the highest remaining development priority.
Prioritize essential functionality; reuse accepted working code and maintained
software. Avoid optional enhancements, unnecessary redesigns, duplicate testing,
excessive documentation and intermediate milestones that do not serve that goal.

Allow at most two corrective attempts per issue, preserving counters. Do not
reopen accepted milestones without a concrete relevant defect. Noncritical
limitations must not block subsequent approved milestones. After bounded attempts,
document and defer optional partially qualified features; move forward unless a
critical application, security or data-integrity defect is established.

Continue only within approved roadmap scope. Existing host verification,
authentication, protected-storage/data-integrity, dependency, live-action and merge
approval boundaries remain in force. This priority does not authorize unrelated
hardware/configuration changes or a new development milestone by itself.

## Public installer verification — owner authorized December 11, 2026

The owner explicitly selected GitHub release plus SHA-256 verification instead of
mandatory custom publisher signatures for the normal public installer, after the
reduced independent publisher assurance was explained. Normal users must not need
publisher signing keys, signing passphrases or Filen publisher-key backup. A
checksum receipt establishes byte integrity against the selected manifest, not
independent publisher authentication; never label it publisher-authenticated or
admit it through a signed privileged-agent interface. Preserve the existing strict
signed path as an advanced option and all signed-agent trust requirements.

The native Filen automatic-backup feature on the Pi remains part of installation:
account authentication, validated destination, activation and honest verification
states, independent of the website. Keep its protected read-only storage source.
Publisher backup and the Pi's actual Filen backup are separate operations.

This policy change does not waive SSH identity checks, root approval, physical
console, fresh-host, detached-USB, checkpoint/recovery, protected-storage, dependency,
live-action or publication boundaries. Do not claim a guided preparation screen
has executed installation. A broader graphical privilege/console integration needs
its own explicit approval. No GitHub Release is published merely by committing
source. Preserve the existing v1 encrypted publisher key and backup; the proposed
v2 replacement remains unapproved and is not a normal-install prerequisite.


## GUI-first product operations

Make supported routine operations available through real Manager buttons.
Use the existing protected helpers for discovery, installation, account setup,
backup, website configuration, diagnostics, repairs, settings, updates, recovery
and report export. Keep slow work off the GUI thread. Bind approval to the exact
action and device, show meaningful progress, support safe cancellation, then
verify the outcome independently of process exit. Keep commands and detailed
output in Advanced details. Require the standard administrator prompt and retain
host trust, storage safeguards, and separate account or public exposure approval.

Use the provider's browser flow or protected graphical authentication where
supported. Keep necessary native password and MFA prompts inside the Manager.
Never record credentials or submit them based on guessed terminal prompts.
Offer repair only for a diagnosed issue with an established bounded correction.
Every visible action must work, navigate to the intended page, or explicitly
explain its unavailability. Verify ordinary workflows without manual commands.

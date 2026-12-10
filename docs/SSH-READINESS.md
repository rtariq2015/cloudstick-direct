# Existing-agent SSH readiness

## Explicit Manager password sign-in

The [Manager password option](MANAGER-PASSWORD-LOGIN.md) is a separate, owner-requested manual graphical login path. It uses the existing OpenSSH client and a bounded ASKPASS dialog when the user explicitly requests a read-only check; it does not require a loaded SSH agent. The enrolled host identity remains mandatory, and no password is saved.

The existing-agent readiness rules below still govern assistant-run key-based SSH tasks. Password mode does not authorize an agent to collect real passwords, bypass host verification, repeat exhausted target operations or change the Pi. Its local synthetic validation is recorded in [the feature report](MANAGER-SSH-PASSWORD-LOGIN.json).

## Actual Orca restart verified — 2026-12-07 03:31 UTC

The owner quit/reopened Orca normally. Both application process identity/start time
and runtime ID changed. Before editing status, all11checkpointed source/configuration
and consumed-receipt hashes/modes/owners matched. A process with no inherited agent,
runtime or bus variables recovered the existing user-manager agent and reported
ready with the same six identities. No password, terminal or credential change was
needed. Local existing-agent recovery across a real Orca restart is verified.

No new post-restart Pi connection was authorized or performed. The earlier fresh
passwordless SSH true probe remains the network evidence; this restart test confirms
local context persistence, not a new network login or full OS-reboot/locked-keyring
guarantee. Future remote actions still require their own exact approvals and receipts.
The Decision Gate ended-turn wake limitation is unchanged and remains a separate
issue; do not promise button-only unattended continuation.

The older untested-restart statements below are historical preparation records.

## Latest verified result — 2026-12-07 03:11 UTC

The exact owner-approved one-shot standard SSH probe succeeded, exit0, in1.23seconds.
A clean environment recovered the existing registered user-manager agent and opened
a fresh connection with strict known-host verification, BatchMode/no passwords, no
agent forwarding and no multiplexed terminal reuse. The only remote command was
`/usr/bin/true`; no terminal needed to be opened manually. The receipt is consumed:
no automatic reconnect/replay or additional task permission follows from success.
No keys, authentication settings, permissions, Tailscale, services or Pi files changed.

The resolver's9offline tests and fresh native/minimal-process recovery are retained.
Independent review found no confirmed resolver security defect and requested two
stale report fields, corrected by the coordinator without source changes or a new
review claim. Four style/four low static findings remain disclosed below.

Actual Orca restart/reboot/locked-keyring persistence is **not verified**. The
installed CLI offers plugin-worker restart, but no supported application-restart
command was found. No process kill, forced restart, updater or new startup service
was used. Existing agent lifetime is independent of Orca, but that architectural
property is not a substitute for a real restart test.

Decision Gate recorded approval before the coordinator resumed. The subsequent
owner chat message woke the ended turn; only then was the approval consumed and
the probe run. This is **not** a passed button-only automatic-continuation test.
Use a live active decision wait, or one explicit mobile chat approval as the
supported fallback. An idle/offline coordinator cannot be awakened by the installed
Decision Gate0.1.0 alone. No password or laptop terminal interaction is needed for
the verified SSH path while the existing agent/session/network are available.

The following preparation details and proposed-probe wording are historical where
they conflict with the verified result above.

CD-SSH-AUTH-20261207 is local development-computer preparation only. The standard
library resolver `tools/ssh_context.py` returns a private socket path to its caller;
its sole CLI `--check` prints allowlisted status/source/identity count. It cannot
execute SSH, supplied commands or remote tasks. It neither reads private keys nor
starts agents, buses or services, changes permissions, registers environment or
adds/unlocks keys. No new installation or global Codex/Orca/systemd change.

Valid inherited context wins. Missing context queries only SSH_AUTH_SOCK from
`systemctl --user show-environment`, captured privately and discarded. The fixed
current-UID runtime directory and existing local bus must have private owned parent
and socket ownership. Socket paths must be absolute, socket type, not symlinks,
with private owned immediate parents and no symlink ancestor. A local connect
without protocol data rejects stale sockets. Missing, invalid, ambiguous or failed
registration stops; no directory scanning or alternate-agent fallback. Explicit
invalid inherited values also stop rather than selecting another agent.

Read-only `ssh-add -l` is captured privately for a count; identifiers are never
printed. Validation has current-user path replacement races and cannot isolate
credentials from other processes under the same UID. A loaded identity count does
not establish target authentication, unlocked future credentials or operation approval.

An authorized caller imports `resolve_context`, keeps the result private, and sets
only SSH_AUTH_SOCK for its separately approved invocation. Existing standard SSH
policy requires BatchMode=yes, StrictHostKeyChecking=yes, PasswordAuthentication=no,
KbdInteractiveAuthentication=no, ForwardAgent=no, UpdateHostKeys=no, the existing
trusted known-hosts configuration and exact approved alias/package. Private operation
records hold the alias and proposed exact harmless `/usr/bin/true` probe; that probe
was NOT executed. Do not substitute a null configuration, new host alias or scanned key.

Before every approved SSH operation perform the automatic context check. Each command
still needs exact task/owner/DecisionGate and host-trust authorization. Two failed
operations stop; all old counters persist. Never blindly reconnect/replay an action
with unknown effects. Reconnect means a new connection for a new authorized task.

At 2026-12-07T02:44:51Z one fresh minimal-environment process recovered the registered
agent and reported six identities; private comparisons matched inherited/manager
selection. All three native worker context-presence booleans were true. Nine offline
tests passed using owned temporary sockets and mock manager responses. Initial test
collection had a syntax error corrected before those passes. Read-only Ruff reported
four style findings; Bandit reported four low subprocess findings (fixed argv, no
shell); neither scan is described as clean. No application suite rerun or live SSH.
Retain the separately accepted 02:24:21Z PDI noninteractive SSH observation; its
original exit255 cause remains unproven. No network evidence was repeated here.

The existing agent is a separate process registered with the user manager, so its
lifetime is independent of Orca. Fresh process is NOT an actual Orca restart test.
Controlled restart is deferred until pending waiters settle and owner approves
disruption. Reboot/login/passphrase persistence is untested. Sleep, offline state,
locked keyring or missing agent may block authentication; unattended access is not
guaranteed. Independent review and bounded probe/restart package remain coordinator
work; no commit, push, review launch, Pi change or live connection in preparation.

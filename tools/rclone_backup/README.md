# Direct ordinary-file backup qualification

Developer-only local fixture proof for CD-DIRECT-RCLONE-LOCAL-20261207-R1.
Run `python3 tools/rclone_backup/qualification.py`; it accepts no source/remote
arguments. Run the existing pytest environment against `tests/test_rclone_backup.py`.
It creates its own temporary source, destination and per-job history, then removes
that fixture. No ZIP, staging/extraction copy, catalogue, database, scheduler,
website endpoint, installer or production adapter is implemented.

Selected semantics: native Rclone `copy`, checksum comparison, one transfer and
one checker, one whole-command pass and one low-level retry. Same-path unchanged
files skip copying; new paths can duplicate identical content. Source deletion
retains destination files. Native `--backup-dir` displaces changed old bytes into
unique job history; unchanged files do not form full snapshots. This is not
global cross-path deduplication. Native local hash checking and separate SHA256
fixture comparisons have distinct evidence; MD5 or size alone is not SHA256 proof.

The observed laptop binary is `/usr/bin/rclone`, v1.60.1-DEV, amd64, existing distro
build. Actual offline help and fixture executions qualify those flags only for
this build/local backend. Neither a production release nor a Pi version is selected.
Google hash availability, fallback, versioning and provider error behavior remain
unqualified; there are no ready-to-run Google commands or credential configuration.

## Required source admission before any future production transfer

An already separately authorized stable read-only source view must cover the
**entire transfer**, with exclusive acquisition and overlap admission established
outside this prototype. The legacy backup executor lines137–220 controls locks,
detach, service masks/recovery and a read-only mount before ZIP creation; Stage04
offline_gate around line545 requires persistent masks, gadget/controller/image
release and no website mount. These source references were supplied in task scope;
neither entrypoint is imported or executed here. They are not direct upload APIs.
Scanner-attached continuous reads, idle/midnight/mtime heuristics and a simultaneous
host-writable filesystem are not qualified stable views. If admission is unavailable,
defer: no ZIP, second full copy, USB-image read or concurrent scanner-read fallback.
No mount, eject, detach, lease or service implementation is included.

Only one qualification process owns each fixture. Admission rejects symbolic and
hard links, special files, overlapping roles and noncanonical traversal before
native invocation; no test reads rejected targets. Bounds: 100 entries, 64KiB total,
eight directory levels, 20 invocations per fixture, 15 seconds per native command.
Native output is small under these fixtures/log settings and checked against32KiB
after capture; this is not a hard streaming-output quota for arbitrary commands.
`subprocess.run` kills and reaps the direct native child on timeout; no child-spawning
hooks are configured. Timeout test is modeled, not provider fault injection. An actual
same-size destination corruption produces a native check error. No automatic retry
wrapper or third attempt is present. Future production retry accounting must retain
attempt/uncertainty records, reconcile uncertain effects before retry and stop at the
authorized limit; this document does not implement that engine.

The minimal child environment allowlists PATH/LANG; config is `/dev/null`, stdin
closed, argv lists and no shell. All native data arguments are absolute owned local
paths. Fixture timing is laptop wall time only, not Zero2W throughput/RAM acceptance.
CloudStick settings/status/source-admission integration remains proposed. The custom
catalogue candidate and its consumed failures remain preserved unused. Current-device
maintenance stays on hold. Independent review and coordinator publication are next;
this proof grants no SSH, Pi, scanner, cloud, merge, deployment or release authority.

## Settings integration prerequisite (historical stop, 2026-12-07)

The next source-only settings increment stopped before application edits. The
existing maintenance unit runs as `cloudstick-maint` with `ProtectSystem=strict`
and only a transient `/run` RuntimeDirectory. It cannot access the proposed
root-owned `0700` `/var/lib/cloudstick-maintenance` parent, and has no persistent
writable service path. Adding only a root-owned tmpfiles entry cannot enable
save/reopen. A separately scoped source amendment must resolve service persistence
and the directory/file ownership contract before implementation resumes. No
settings UI, persistence, timer or upload dispatch is delivered by this report.
Accepted native fixture evidence and the harness/test bytes remain unchanged.

## Local settings/status source candidate

The coordinator resolved that source dependency with exactly
`StateDirectory=cloudstick-maintenance` and `StateDirectoryMode=0700` in the
existing nonroot maintenance unit. All other unit directives remain unchanged;
tmpfiles has no competing entry. Under the supplied upstream
[systemd contract](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#StateDirectory=),
the service owns that specific persistent directory and it is writable within
`ProtectSystem=strict`. This is static/local fixture evidence, not runtime systemd
or Pi acceptance. StateDirectory support requires systemd234 or later.

The existing unlocked maintenance session protects `cloud-backup-settings`,
`cloud-backup-status` and `cloud-backup-save`. Existing same-origin/header/body
limits, public authentication, socket forwarding and repair allowlists remain.
No new HTTP endpoint or upload action exists. Public remote maintenance remains
disabled; the remote panel explains the local-access requirement. The Backup & Recovery panel reads
and saves only while unlocked; tokens remain in memory and are not stored in
browser persistence. Loading, errors, expiration and stale revisions require
reload/reconciliation. The backup button stays disabled even if an API response
claims ready/connected. No timezone/time is implicitly selected.

Preferences contain exactly `destination_alias`, `destination_folder`, `timezone`
(explicit IANA zone), `daily_time` (HH:MM) and boolean `schedule_requested`.
Alias/folder are restricted nonsecret future preferences, not a verified account
binding or remote configuration. Stored JSON has integer `schema_version:1`,
positive integer `revision` and `preferences`, capped at2048bytes. Missing file
means not configured/revision0; malformed, unreadable or unsafe state returns an
error without resetting it. Save requires the current integer `expected_revision`.
New fields, credentials, URLs, command syntax and arbitrary source paths are
rejected. Copy-not-sync and proposed previous-version history are fixed policy.

The fixed path is `/var/lib/cloudstick-maintenance/cloud-backup.json`:
service-owned0700parent, service-owned0600regular single-link file. Helpers check
UID/GID against the process effective identity, bound reads, reject links/special
files, use a parent directory FD and exclusive private temp file, flush/fsync,
atomic replace and directory fsync under the existing state lock. Parent `/var/lib`
ancestry, kernel and unit are trusted; one service process serializes cooperating
writers. This is not a hostile-root or cross-process transaction framework. A
directory-sync error after replacement can mean a new revision exists without
durability confirmation: errors never claim save success; reload before retrying.
Tests use owned temporary paths/current test identity and modeled metadata/errors;
they do not create real root state or prove service sandbox behavior.

Readiness is deliberately static: destination not connected, source admission
unqualified, scheduler neither installed nor active, uploads disabled, last
verified upload/count unknown. “Preferences saved; automatic uploads not activated”
does not claim a successful backup. No provider/OAuth, Rclone invocation, source
acquisition, timer, queue, credential store or ZIP/staging fallback is added.

Future deployment must first verify target systemd version/capability, effective
unit/drop-ins and an absent or expected service-owned state directory/file with
safe contents/metadata. StateDirectory can recursively change ownership when an
existing directory owner differs. Unexpected contents, owners or symlinks must
stop deployment; no recursive chown/chmod/migration is authorized here. Actual Pi
state is unknown; current-device maintenance remains on hold. This source-only
candidate needs fixed independent review before updating existing draftPR8.


## Independent acceptance

Fixed independent review1/2 accepted exact candidate tree9880f40897a8039c36683e8ba903dfff12c37e18. Seventeen independent in-memory checks plus identity/renderer/diff inspection passed; twelve worker pytest cases and three native demo commands are retained separate evidence, not rerun by reviewer. Only bounded local qualification and authorized sanitized draft publication are accepted. Subsequent coordinator edits are factual receipts/status corrections; native harness and tests remain byte-identical. Production safe source, Drive/OAuth, service/timer/website integration and hardware remain unqualified.


## Settings source independent acceptance

Primary fixed Sol high read-only review1/2 ACCEPTED exact tree42612636eb7091bf9c6d000e6db6859e274ff2ab for same-draftPR8 update. Independent60helper/request+18SCRIPT assertions and14path/hash/AST/unit/49originalfacts/3candidatehash checks pass; worker88cases/86subtests/25property examples and3overlapping rechecks retained. Ruff28/Bandit12 inherited/test-context findings remain. Only factual receipt docs changed after review. Preferences/local-only maintenance panel do not connect Drive or activate uploads/timer. No phone remote maintenance, source acquisition, systemd/Pi/provider/hardware acceptance. Future deployment refuses unexpected path metadata/content and needs separate authorization.

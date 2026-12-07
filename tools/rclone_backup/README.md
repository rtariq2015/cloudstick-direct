# Direct ordinary-file backup qualification

## Manual-first selected-file candidate (2026-12-07)

The owner selected manual uploads first; scheduling is deferred. This increment
qualifies selection in developer-owned synthetic trees and adds a client-only
Files selection preview. It does not implement an upload API or connect a provider.
The owner requires USB to remain connected and usable, without eject or release,
while website downloads continue. Release is not the selected route or an
unanswered choice. Source assurance under this requirement remains unproven.

`Fixture.select(["relative/file.txt"])` captures exact regular-file identities and
SHA256 bytes inside the fixture. Pass its returned snapshot to
`Fixture.run("copy", selection)` or `Fixture.run("check", selection)`. The actual
existing laptop binary supports `--files-from-raw`; only that native list flag is
used, with the same fixed local source/destination, empty config, minimal child
environment, single transfer/checker, retry settings and timeout. Whole-fixture
`run(operation)` semantics remain available and its original12cases were rerun
once because the harness API changed.

Selection is bounded to32unique exact names,2048encoded list bytes,256bytes per
name,eight relative components and16KiB selected contents within the existing
64KiB/100entry fixture budget. Projected destination growth, worst-case history
parents/files, metadata and one native temporary entry are reserved before execution.
Copy also reserves the per-job history nesting within the eight-directory depth
budget, so a source at that limit can be refused before any native invocation.
Empty, absolute, traversal, glob, drive/remote syntax,
control/newline names, folders, symlinks/hardlinks/special files and stale source
identities are refused. Leading/trailing whitespace, `#` and `;` are literal
filenames, not shell instructions or list comments. No selection expansion or
include/exclude filter is added. The sole extra local file is a private0600bounded
name list outside the source tree, removed after the command; no data staging.

Actual native Rclone can return exit0 when a listed source disappears. The test
suite reproduces this behavior, then rejects it: every requested source must
exist and retain its captured identity/bytes before and after the command, and
every requested destination must match SHA256 before an exit0 result is reported
as selection-verified. A command may already have copied bytes before a postflight
rejection; no success receipt, rollback or blind retry is invented. This is a
single-owner fixture contract, not a live filesystem lease or transaction engine.
Native local MD5 check and independent fixture SHA256 comparisons are distinct;
Google missing-hash/fallback behavior remains unqualified. Unselected corruption
does not fail a selected-only check and is never reported as verified. Native
history retains only displaced selected bytes; destination-only files remain.

Files checkboxes feed a bounded, memory-only draft preview. File rows show
“Not checked”; folders are excluded. Preview uses safe text construction, clears
on selection/metadata changes and refresh, and does not store filenames/tokens,
log them, call bulk ZIP export or create a job. The existing ZIP download control
remains separate. “Upload selected” stays disabled even with injected ready
booleans. Ordinary authenticated remote read-only browsing may preview the draft;
public maintenance remains disabled and no upload privilege is added. Mocked
browser coverage is not phone remote-control or live source acceptance.

Stable separate report storage and coherent no-eject source access have not been
established. A read-only mount does not exclude host writes, and midnight/mtime
is no authority. The latest coordinator-supplied synthetic evidence demonstrates
regular-file byte streaming and separate-listener servicing locally, with observed
mutations/truncation rejected. Directory HTML and an unchanged-metadata changed-stream
MODEL can nevertheless yield native success. This is not real scanner/provider
coherence, no-eject readiness or hardware acceptance, and does not authorize a
weaker real-data backup contract. No no-eject uploader is promised or implemented.
No source acquisition, ZIP, second data copy, provider/OAuth, service, mount,
schedule or Pi operation occurs in this candidate. Accepted maintenance persistence,
settings schema and stored preferences remain unchanged. Fixed independent review2/2 accepted corrected tree db3fc883 for the local-only
candidate and authorized draft publication; this is not real-upload acceptance.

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

Source assurance must cover the **entire transfer** while USB remains connected
and usable without eject/release and website downloads continue. That assurance
has not been established. The legacy backup executor lines137–220 controls locks,
detach, service masks/recovery and a read-only mount before ZIP creation; Stage04
offline_gate around line545 requires persistent masks, gadget/controller/image
release and no website mount. These source references were supplied in task scope;
neither entrypoint is imported or executed here. These historical offline ZIP-path
requirements are not the owner's selected manual-upload route or direct upload APIs.
Scanner-attached continuous reads, idle/midnight/mtime heuristics and a simultaneous
host-writable filesystem are not qualified stable views. If admission is unavailable,
defer: no ZIP, second full copy, USB-image read or concurrent scanner-read fallback.
No mount, eject, detach, lease or service implementation is included.

Only one qualification process owns each fixture. Admission rejects symbolic and
hard links, special files, overlapping roles and noncanonical traversal before
native invocation; no test reads rejected targets. Bounds: 100 entries, 64KiB total,
eight directory levels, 20 invocations per fixture, 15 seconds per native command.
Command admission enforces the20-effect limit separately from full read-only
fixture/selection verification: command20 can complete postflight, while21 is
refused before effects. Failure cleanup does not reset or increase the counter.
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

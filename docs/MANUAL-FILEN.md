# Experimental manual Filen integration

Current automatic USB backup uses the independent native service described in
[FILEN-AUTOMATIC-BACKUP.md](FILEN-AUTOMATIC-BACKUP.md). This document covers the
separate manual website connector source candidate, which was not deployed as
part of the automatic-service setup. Its disabled/runtime statements apply to
that candidate, not to the owner-enabled native service.

This source candidate connects **Back up selected** to a dedicated authenticated
API and one asynchronous maintenance worker. It is tested with synthetic trees,
an intercepted browser API and actual stub-provider child pipes. It is not enabled
on a device and establishes no native Filen stdin, account or hardware acceptance.

Select up to 32 regular files and assert that the reports have finished saving,
then preview and start. Recursive folder expansion is deferred. Admission bounds
include the preserved USB-relative shared-folder prefix: eight components,
256 UTF-8 bytes per path, 2,048 aggregate filename bytes including separators,
128 MiB of content. Hidden, traversal, control, duplicate/casefold, linked and
special files are rejected. Descriptor observations and final-chunk guards detect
some changes; operator confirmation does not prove producer flush or a coherent
snapshot. Ordinary downloads retain their existing guards. No eject, mount,
storage-image or service transition occurs.

Every public request uses existing website authentication and exact Origin/Host,
JSON and dedicated-header checks. Backup-only capabilities live in browser memory;
only their hashes are retained server-side. Capabilities expire after 15 minutes
without activity; previews expire after two minutes. A lost start response can be
retried with the same request key. Polling and cancellation are bound to the issuing
capability. An expired session requires a fresh preview; it never replays a job.
The public maintenance endpoint remains denied. Neither backup capabilities nor
Google destination preferences grant administration or Filen readiness.

The private fixed `manual-filen.json` reference under the maintenance StateDirectory
has exactly `schema_version` (1), `enabled` (boolean), `binary_sha256` (64 lowercase
hex digits) and `destination` (one relative root). Browser input cannot edit it.
Fixed binary/config/auth/cwd references are source constants, never request fields.
Private files require owner-only modes, one regular-file link, bounded size and
no-follow traversal. Python checks auth-file metadata only; native Filen alone
would read its contents. No provisioning or live configuration reads occurred in
the synthetic tests.

**Production execution remains unavailable.** The source-controlled runtime gate
defaults false and cannot be changed by configuration or browser preferences.
The unchanged maintenance systemd unit is the design boundary, with ProtectHome,
ProtectSystem=strict, PrivateTmp and MemoryMax=64M. It is not the laptop sandbox
and has not qualified native resources, credentials or isolation. No bwrap dependency
or unit change is introduced. Native relevant-parent listing/new-folder semantics
also remain unqualified: the production parent-check adapter fails closed. Tests
inject a labelled trusted fixture metadata adapter; this is not native-listing
evidence. These gaps require a separately authorized qualification slice.

The fixed native adapter disables prompts, updates and log files, supplies explicit
config/auth references, uses an empty environment and a controlled private cwd.
HOME is deliberately absent from that empty environment; fixed-HOME equivalence
and absence of legacy native credential fallback remain target qualification limits.
Children own process groups and are killed/reaped on timeout, failure or cancellation.
Upload uses streamed loopback bytes, bounded nonblocking stdin and SHA-256; readback
uses the same exact destination path, bounded stdout, exact length/hash and exit zero.
No whole-content staging, ZIP fallback, sync, delete, share or recursive account
download is used. The whole job has a 600-second cooperative budget plus bounded
cleanup; no native operation is automatically retried.

Durable private receipts are separate from maintenance `job.json`: exclusive temp,
file fsync, atomic replace and directory fsync precede worker effects. They contain
selection/configuration digests and request bindings, without source filenames or
capability tokens. At most 32 records are retained; capacity exhaustion refuses new
work rather than discarding verified receipts. Interrupted active records become
unknown on the next authenticated access and never replay. Only all-file readback
verification permits completion; partial counts remain explicit. Cancellation does
not remove cloud data. Remote concurrent changes, casefold detection limitations,
native overwrite/version behavior, rollback and unchanged-file skipping remain
unqualified. Verification covers the received byte generation only.

Focused synthetic checks are in `tests/test_manual_filen_integration.py`,
`tests/test_manual_filen_properties.py` and `tests/test_rclone_manual_browser.py`.
Embedded HTML/JavaScript API relationships are not fully represented by Trail's
Python structural parser; browser and handler tests supply separate evidence.
Independent source review is pending; prior CodeRabbit/draft skips and Pullfrog
non-invocation do not approve this candidate. No commit, push, merge or deployment
is included in this worker task.

## Source finalization and cancellation correction

Review1 blocked the initial candidate on two reproduced races. The corrected
source observation window ends after defined EOF and final metadata checks, before
releasing the final bounded chunk; empty files finalize before response headers.
This finite window does not prove future immutability, producer flush or snapshots.
A detected final failure yields a preheader error or an incomplete HTTP body.
Completion and cancellation now linearize under the same state lock; accepted
cancellation cannot become completed, and cancellation after completion explicitly
returns cancel_accepted=false. Five actual-API regressions and seven impacted cases
pass; final independent review2/2 is pending. No production gate changed.

## Receipt publication uncertainty

The separately owner-authorized successor adds a process-lifetime uncertainty
latch set inside the receipt storage lock for any failed write, including
post-replace directory fsync or cleanup. Polling and admission fail closed while
latched; even successful recovery writes do not clear it. There is no reset/admin
endpoint. Job state is copied and published only after a successful store.
This closes the running-process visibility gap; it is not a crash transaction.
The in-memory latch is lost at process restart, and receipts cannot prove earlier
directory-fsync success after restart/crash/power loss. No durable uncertainty
marker or hardware qualification is added; previous verified receipt facts remain
unchanged. One independent confirmation is pending; production remains disabled.


## Isolated Filen state correction (local candidate)

Owner-approved CD-FILEN-STATE-ISOLATION-20261208-R1 isolates all new Filen/manual preferences, jobs, policy, config and HOME under /var/lib/cloudstick-filen. Existing root-owned maintenance state is outside this installation: no read, migration or permission change. Only the four path constants and StateDirectory name change; schema, ownership checks, sandbox and64MiB limit remain. A new manual package corrects the exact historical maintenance baseline to PR4 and reuses the staged native asset. Independent confirmation is pending; no source/service install, credentials or target qualification occurred. Uploads remain disabled.

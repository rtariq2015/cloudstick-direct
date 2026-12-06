# Deployed reference versus distributable baseline

## 2026-12-06T19:16:00.905458Z — Audit fixes installed and verified

Both audit fixes are merged and installed on the working Pi. Separate read-only verification at 2026-12-06T19:14:28.276619Z matched all four installed hashes to the validated success receipt; website/coordinator syntax and both dependency pin mappings passed. Website active/running with expected unauthenticated HEAD 401 and authentication challenge. Private website configuration and restore-pin formatting were preserved by anchored transformations; protected originals were backed up before replacement. Only the website service restarted. No USB/image/mount/network/authentication changes or backup/restoration operation. No new authenticated download, fault injection or full hardware qualification.

Worker/reviewer results remain separate: A-02 worker41 passes; A-01 worker38 passes/one root skip; R3 launcher worker36 passes and independent28 passes/eight read-only fixture errors. Earlier failed package reviews and consumed attempts remain historical; owner explicitly approved one cleanup exception and one replacement authentication attempt. No additional application tests were rerun for this factual report.

Earlier dated pending/draft/blocked/not-installed statements below are historical records.

Two owner-authorized dated collections recovered **all49 inventoried payload files
and five rollback references** from the dedicated working device:43 files at
2026-12-05T21:53:37.290749Z and the remaining six at2026-12-06T01:47:22.858787Z.
All49 file SHA256 values exactly match the selected **original export** hashes already recorded
in [SOURCE-INVENTORY.json](SOURCE-INVENTORY.json), including the latest website and
Guardian from Final Update. This establishes those source bytes' deployed provenance;
it does not establish every feature's behavior or hardware qualification.

[DEPLOYED-INVENTORY.json](DEPLOYED-INVENTORY.json) records all 49 payload paths and
five requested rollback paths, collection status, source hashes and original export
matches. Sanitized candidate hashes remain separate from deployed source hashes:
endpoint/shared-folder generalization and the probe-permission installer correction
mean the distributable tree is not a byte-for-byte deployment image. Private source
copies and raw configuration responses stay outside Git. No image bytes, USB files,
credentials, authentication data, private endpoint or deployment folder value were
read into the distributable baseline.

## Six-file access gap closed

The owner explicitly approved the [R1 administrator-read package](PROTECTED-SOURCE-ACQUISITION.md).
One fixed-path sudo export recovered the following six files, totaling27200bytes.
Each exactly matches both its selected original export and current public candidate.
No application source, installer, test logic, manifest or engine pin changed.

Earlier ordinary reads had exhausted2/2 and left these paths unknown. That counter
was preserved; the owner approved a distinct, one-time administrator read, not a
silent retry, permission change or bypass. The exception is consumed and grants no
further privileged access. Raw bytes remain private and were never executed.

- `opt/cloudstick/desktop_mode.py`
- `usr/local/sbin/cloudstick-direct-refresh`
- `opt/cloudstick-maintenance/server.py`
- `usr/local/lib/cloudstick/clock_recovery.py`
- `usr/local/lib/cloudstick/publish_clock.py`
- `etc/systemd/system/cloudstick-gadget.service.d/desktop-pause.conf`

There are now **zero unreadable paths within the49-file payload inventory**. This is
coverage across two dated observations, not an atomic filesystem snapshot or proof
that every source/dependency anywhere on the host was inventoried. Private transport,
credentials, configuration stores, USB data/image contents and backups were excluded.
O_NOATIME source reads changed no application/configuration/permission/service/network/
image state; normal SSH/sudo authentication and audit records may still be written.
Original handoff/start/import material, uncaptured legacy helper dependencies and a
nested historical archive remain explicit limitations, not fabricated source.

## Earlier runtime metadata — December5; not refreshed by the six-file export

These are collection-time metadata observations, separate from historical handoff
claims. They are not functional, destructive or hardware acceptance tests.

| Component | Deployed observation | Candidate / evidence distinction |
|---|---|---|
| Website | UI service enabled and running; source matches Final Update | Historical browser verification remains historical; new authenticated downloads were not exercised |
| Gadget | Service enabled, active/exited; backing image metadata reports 17,179,869,184 bytes | Image contents were not opened or hashed; loaded drop-in source hash is now confirmed separately |
| Read-only view | Mount metadata reports VFAT, `ro`, `noatime` | Does not establish a snapshot or safe concurrent host writes; refresh script hash is now confirmed separately |
| Refresh | Timer enabled/listed, service oneshot inactive at snapshot | Inactive oneshot is not proof of failure; timer metadata is not refresh behavior verification |
| Guardian / Wi-Fi | Guardian source and Wi-Fi modules match selected exports; timer enabled/listed | Failover is therefore not safely dismissed as absent from this working setup; physical recovery behavior remains untested |
| Clock | Timer enabled/listed; service definition and publisher drop-in recovered | Clock/publisher source now matches selected export; source match is not correction/recovery qualification |
| Backup status | Timer enabled/listed, publisher source matches export | No real backup/catalog contents read; actual successful production backup remains unverified |
| Maintenance | Socket enabled/listening; unit runs under dedicated maintenance account | Server source now confirmed; candidate's missing repair authorization still does not prove deployed policy is absent |
| Funnel | Read-only configuration reports proxy to loopback port 8091 | Actual public endpoint omitted; no external connectivity/authenticated access request performed |
| Storage / backup / restoration | Accessible modules/tests/pins match selected export bytes | Presence is not automatic execution; physical-console gates and missing live qualification remain |

The deployed Guardian, clock, refresh and backup-status timers are enabled. This is
distinct from fresh-installer defaults: commissioning leaves Guardian/clock timers
disabled unless separately opted in. Do not apply fresh-default assumptions to the
running reference device or automatically enable anything on it.

## Dependencies and configuration requirements

Collected package metadata includes Python 3.13, requests, curl, dosfstools,
util-linux, kmod, systemd, NetworkManager, rsync, zstd and Tailscale. The `mtools`
package query found no installed matching package. This is a package-inventory gap,
not proof every optional command is unavailable; no installation or tool execution
was attempted. Keep the existing explicit per-component prerequisites and validate
them on separately approved fresh hardware. Installed rclone alone does not make
cloud synchronization a CloudStick Direct component.

Current UI/Guardian service accounts and unit/drop-in dependencies were collected.
Authentication files, Wi-Fi profiles and private state were excluded. Their values
must be provisioned privately, not copied into templates. Public Funnel routing must
target the protected loopback listener on port 8091; port 8092 is an unauthenticated
local file listener and must not be exposed as a replacement. Configuration presence
is not a connectivity/login/download test.

## Active source, retained references and obsolete material

Unit entry points map to the website, Guardian, refresh, clock, backup-status and
maintenance components. The storage executor imports Stage04/07/09 as dependencies;
their historical names do not make them obsolete or another project's code.
Five named rollback files were recovered privately; two match prior exported
variants and three have distinct hashes. They are references, not replacement
current source. Their private bytes are not published and timestamps are not used
as sole version authority.

The masked `cloudstick.service` is a retained legacy unit, not an active service.
Older directories and duplicate archives have not been deleted or categorically
assigned to another project merely from their names. Unmapped contents remain
unknown/outside the distributable candidate. No unrelated repository or host was
accessed.

## Review and acceptance

The existing baseline underwent full independent source/privacy review, CodeRabbit
and Pullfrog review. New collection closes the remaining six hash gaps, so the
unchanged bytes are not being repeatedly audited as new implementation. Review
findings and the failed Pullfrog approval check remain outstanding; successful review
runs and 35 passing/one skipped synthetic tests are not deployment approval.

The evidence-only update changes documentation/inventories, not payload, installer
logic, manifests, engine pins or test code. It requires a bounded independent check
of the new mappings and claims before publication. Full baseline acceptance remains
provisional because of missing historical/helper evidence, known defects and separate
physical qualification. The inventoried source-access blocker is closed. The working
application/configuration remains unchanged; source capture is not deployment approval.

## Final independent evidence acceptance — 2026-12-06T02:06:52Z

The configured fixed consultation reviewer completed at2026-12-06T02:02:58.171891Z:
gpt-6.1-sol high, read-only sandbox, approval never, exit0. It accepted exact tree
7b02d25c0b5ee1cbd2c8835d54e3ea0467801e1b, committed as
388746c2b87ae64dbf8fc73e27c826c6e864a680, for sanitized provisional source-evidence
publication, with no blockers. It checked all49 original hashes, the six new exact
candidate files/27200bytes, both collection dates, private metadata mapping, scope,
unchanged payload, verifier/provenance results, report consistency, links and privacy.

Acceptance is narrower than full Milestone0, behavior, installed-release, hardware,
deployment or merge acceptance. This final coordinator receipt/current status is
added after that review and is not another independent code-review pass. The
reviewed source inventories and payload remain unchanged. No repeat review loop.
The source-access gap is closed; historical/helper gaps and inherited defects remain.

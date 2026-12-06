# Deployed reference versus distributable baseline

Read-only collection on December 5, 2026 recovered **43 current payload files and
five rollback references** from the dedicated working device. All 43 current file
SHA256 values exactly match the selected **original export** hashes already recorded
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

## Remaining access gaps

Update: the owner requested acquisition; [R1 administrator-read package](PROTECTED-SOURCE-ACQUISITION.md) is prepared and awaits its exact privilege exception. No new read occurred and the six equivalence states below remain unknown.

The following six payload files were not read. Four were skipped because earlier
collection established denied parent directories; two were newly denied. No sudo,
permission changes, service restart or access bypass was attempted.

- `opt/cloudstick/desktop_mode.py`
- `usr/local/sbin/cloudstick-direct-refresh`
- `opt/cloudstick-maintenance/server.py`
- `usr/local/lib/cloudstick/clock_recovery.py`
- `usr/local/lib/cloudstick/publish_clock.py`
- `etc/systemd/system/cloudstick-gadget.service.d/desktop-pause.conf`

Their candidate bytes still have export provenance, but current deployed equivalence
is **unknown**. Recover readable copies through an approved export/access package
before declaring full source equivalence. No broader collection attempt is implied;
the persistent logical source-collection budget is now two attempts including the
earlier enumeration. Original handoff/start/import materials and a nested historical
archive also remain unresolved evidence, not invented or silently imported.

## What was observed now

These are collection-time metadata observations, separate from historical handoff
claims. They are not functional, destructive or hardware acceptance tests.

| Component | Deployed observation | Candidate / evidence distinction |
|---|---|---|
| Website | UI service enabled and running; source matches Final Update | Historical browser verification remains historical; new authenticated downloads were not exercised |
| Gadget | Service enabled, active/exited; backing image metadata reports 17,179,869,184 bytes | Image contents were not opened or hashed; one loaded drop-in remains unreadable |
| Read-only view | Mount metadata reports VFAT, `ro`, `noatime` | Does not establish a snapshot or safe concurrent host writes; refresh script remains unreadable |
| Refresh | Timer enabled/listed, service oneshot inactive at snapshot | Inactive oneshot is not proof of failure; timer metadata is not refresh behavior verification |
| Guardian / Wi-Fi | Guardian source and Wi-Fi modules match selected exports; timer enabled/listed | Failover is therefore not safely dismissed as absent from this working setup; physical recovery behavior remains untested |
| Clock | Timer enabled/listed; service definition and publisher drop-in recovered | Actual clock/publisher source unreadable; do not substitute installer source as confirmed deployment |
| Backup status | Timer enabled/listed, publisher source matches export | No real backup/catalog contents read; actual successful production backup remains unverified |
| Maintenance | Socket enabled/listening; unit runs under dedicated maintenance account | Server unreadable. Candidate's missing repair authorization does not prove the deployed device lacks a separately installed policy |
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
and Pullfrog review. New collection establishes 43 original source matches, so those
unchanged bytes are not being repeatedly audited as new implementation. Review
findings and the failed Pullfrog approval check remain outstanding; successful review
runs and 35 passing/one skipped synthetic tests are not deployment approval.

The evidence-only update changes documentation/inventories, not payload, installer
logic, manifests, engine pins or test code. It requires a bounded independent check
of the new mappings and claims before publication. Full baseline acceptance remains
provisional because of six source gaps, missing historical evidence, known defects
and separate physical qualification. The working device is preserved.

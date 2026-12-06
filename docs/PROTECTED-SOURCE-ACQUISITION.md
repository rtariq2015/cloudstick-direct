# Six protected source files: bounded acquisition approval

Updated: **2026-12-06T01:44:45Z (UTC)**. Milestone0; no new device measurement.

The owner approved **CD-PROTECTED-SIX-20261206-R1**, and its one-time administrator
read-only export completed at **2026-12-06T01:47:22.858787Z**. All six files were
recovered, totaling27200bytes, and exactly match their selected original exports
and public candidate. The exception is consumed; no further privileged execution
is authorized. Ordinary collection remains2/2 and was not repeated or reset.

The exact private package, command argv and SHA256-pinned programs are retained in
the project's coordination sidecar. They are not published here because transport
details are private. The approved source allowlist would be:

- `opt/cloudstick/desktop_mode.py`
- `usr/local/sbin/cloudstick-direct-refresh`
- `opt/cloudstick-maintenance/server.py`
- `usr/local/lib/cloudstick/clock_recovery.py`
- `usr/local/lib/cloudstick/publish_clock.py`
- `etc/systemd/system/cloudstick-gadget.service.d/desktop-pause.conf`

One fixed sudo Python invocation read those six files as bytes, never imported or
executed application source, and retained all raw bytes privately. Its boundaries reject path
symlinks, nonregular/empty/changing files, source over256KiB/file or1MiB total,
transport over2MiB, hash/response mismatches and elapsed time over180seconds. No
automatic retry. Existing trusted SSH identity remains pinned. Any sudo password
is entered privately by the owner in the existing terminal route, never in chat,
argv, source or password-input automation.

No application/configuration/permission/service/network/image changes are proposed.
Source reads require O_NOATIME; ordinary SSH/sudo audit/authentication records may
still be written by the OS. Raw source may contain private literals and must not
be staged or shared before sanitation. No credential stores, USB files/images,
confidential backups or unrelated paths are export targets.

**Local validation before execution:12/12 synthetic fixture tests passed.** These
validate exporter boundaries, separate from application tests and hardware
qualification. Actual recovery is evidenced by six fixed-path records,stable source
metadata,byte counts and verified SHA256 values; source bytes remain private.

One approved actual attempt was recorded before launch. Successful bytes were
compared against preserved original exports and the sanitized candidate; all six
are unchanged and need provenance verification, not another full code audit.
Genuine deltas require sanitation, relevant existing isolated validation and the
configured independent review before ordinary publication to existing draft PR#2.
Any unexpected failure or privacy issue stops dependent work. Earlier attempts,
source/full-acceptance gate and inherited findings are retained. No merge, live
deployment, unrelated fixes or hardware qualification is implied.

The source-access decision is complete; no repeated access approval is needed or
requested. Focused independent evidence review accepted tree7b02d25c; final publication and
owner review of draftPR#2 close this bounded scope.
Acquiring six files does not establish production readiness or erase known defects.

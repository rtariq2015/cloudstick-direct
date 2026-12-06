# Six protected source files: bounded acquisition approval

Updated: **2026-12-06T01:44:45Z (UTC)**. Milestone0; no new device measurement.

The owner requested recovery of the remaining six files to finish baseline work.
Ordinary unprivileged collection remains exhausted at2/2; it has not been repeated.
The coordinator prepared **CD-PROTECTED-SIX-20261206-R1**, a one-time administrator
read-only export, pending an explicit exception to the saved no-sudo restriction.
No new Pi connection or privileged command has run for this request.

The exact private package, command argv and SHA256-pinned programs are retained in
the project's coordination sidecar. They are not published here because transport
details are private. The approved source allowlist would be:

- `opt/cloudstick/desktop_mode.py`
- `usr/local/sbin/cloudstick-direct-refresh`
- `opt/cloudstick-maintenance/server.py`
- `usr/local/lib/cloudstick/clock_recovery.py`
- `usr/local/lib/cloudstick/publish_clock.py`
- `etc/systemd/system/cloudstick-gadget.service.d/desktop-pause.conf`

One fixed sudo Python invocation reads those six files as bytes, never imports or
executes application source, and retains all raw bytes privately. It rejects path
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

**Local validation:12/12 synthetic fixture tests passed.** These validate the
exporter's boundaries and are separate from application tests, device tests or
hardware qualification. This package has not been independently reviewed or run
on the device; tests do not establish successful remote execution.

After explicit package approval, one actual attempt is recorded before launch.
Successful bytes are compared against preserved original exports and the sanitized
candidate; unchanged bytes need provenance verification, not another full audit.
Genuine deltas require sanitation, relevant existing isolated validation and the
configured independent review before ordinary publication to existing draft PR#2.
Any unexpected failure or privacy issue stops dependent work. Earlier attempts,
source/full-acceptance gate and inherited findings are retained. No merge, live
deployment, unrelated fixes or hardware qualification is implied.

Next owner decision: approve exact **R1 one-time administrator source export**, or
provide the six readable source copies through an approved route. Acquiring six
files alone does not establish production readiness or erase known defects.

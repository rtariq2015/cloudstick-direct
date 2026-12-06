# Existing component interactions

## Installed safeguard receipt — 2026-12-06T15:00:12.957896Z

Accepted source commitdd17fb4 is installed. Separate read-only verification at 2026-12-06T14:53:13.373751+00:00 confirms exact expected source SHA25682a10da761ae485d529cc70141f1b3223bced223f878c099fbf8d33e1ca88a6f, syntax, active/running website and expected unauthenticated HEAD401/authentication challenge. Deployment terminal exited0; retained output unavailable, mutation not replayed, protected backup not directly rechecked. USB remains connected/writable; no extra image/engine, gadget/refresh/network/auth changes. Individual downloads use one100ms selected-file sample and bounded read/change checks; finalchunk withheld on detectedfailure. Bulk keeps existingchecks and gives503 on detectedchange; no bulk quietwindow. Worker36tests passed; independent22methods+30memoryscenarios passed,4originalcases reproduced,14methodsblocked/28sandboxerrors. No actual USB-file download/live write/timing/hardware test. This reduces risk but gives no hostbusy/completion/snapshot guarantee. Main14closed2open; historicalbots not freshapproval; PR2draft/provisional/unmerged.

## Observed-change safeguard candidate — 2026-12-06T14:43:49.053852Z

Owner resolved the operating requirement: conventional USB stays connected and writable during normal operation. Local observed-change safeguards candidate (attempt1/2) adds one 100ms selected-file metadata observation and bounded individual reads, withholding the final advertised chunk on detected change. Pre-header failures return503; failures after headers abort without an appended error. Bulk retains existing traversal/ZIP staging/length/growth/size-time/CRC checks, returning503 for detected file changes, with no sampling wait. This is risk reduction only: unseen host buffering and cached/same-size changes remain possible; no quiet/completion/snapshot/integrity guarantee or USB-wide busy detector. Main board remains14 closed/2 open (writable-FAT consistency and whole-request HTTP duration). Candidate only, pending separate fixed independent review and deployment; no Pi/network/service/auth change, commit or push. Existing bot reviews remain prior-SHA evidence; no new CodeRabbit/Pullfrog acceptance.

Available signals are descriptor device/inode/type/mode/link/owner/size/mtime_ns/ctime_ns. Atime and wall-clock timestamp age are excluded. Individual sample waits once for100ms; metadata failure is unavailable, never verified quiet. Transfer uses at most64KiB chunk memory plus existing buffered file I/O, caps bytes at original Content-Length, checks metadata after each read and checks growth before final chunk. No image read, extra root, cache, monitor, daemon, detach or refresh change. Bulk keeps its existing single bounded traversal without an extra admission walk or per-entry wait. The assessment below is historical; its proposed exclusive window was not selected by the owner.

Next: Coordinator obtains separate fixed independent review of the exact staged tree; no worker publication or deployment. Preserve previous exhausted HTTP2/2 and completed input-only1/1 budgets; this mitigation uses implementation attempt1of2.

## USB consistency assessment — 2026-12-06T14:28:21.694021Z

This assessment inspected the existing source at commit
`adeef119ac3aaa925195af868f43ed8ba763f60c`. It made no application changes,
ran no tests and accessed no device. It identifies a consistency risk; it is not
evidence that files have actually been corrupted.

The [gadget service](../installer/payload/etc/systemd/system/cloudstick-gadget.service)
presents the FAT image writable (`ro=0`). The
[refresh script](../installer/payload/usr/local/sbin/cloudstick-direct-refresh)
takes a Pi-local lock, defers if the local mount is busy, then remounts the same
image read-only. The [timer](../installer/payload/etc/systemd/system/cloudstick-direct-refresh.timer)
starts after five seconds and schedules ten seconds after refresh becomes inactive.
None of these steps tells the USB host to finish saving or prevents it from writing.

Open website descriptors can defer an ordinary unmount. This avoids that local
disruption but does not freeze the backing blocks. A remount may still encounter
a host update in progress. Directory entries, allocation metadata and file bytes
can represent different moments.

| Existing check | What it does | What it cannot establish |
|---|---|---|
| Single-download source preparation and connection abort | Avoids a second error response corrupting a started download | That the file is a completed, coherent host version |
| Bulk expected-length, growth and before/after metadata checks | Rejects some observable file changes | A dataset-wide snapshot; cached or same-size changes can escape detection |
| ZIP CRC verification | Validates the captured archive bytes | Agreement with the host's completed original dataset |
| Descriptor-relative traversal and listing/search limits | Restricts access and resource use | One consistent generation across enumeration and later download |
| Mount-presence check and GET retry | Helps tolerate temporary unavailable mounts | Freshness, host completion or snapshot consistency |

These checks are in the existing [website source](../installer/payload/home/pi/cloudstick-direct-v2/server.py).
Pi flock, extra refreshes, repeated hashes, idle-time guesses and copying a changing
image do not supply the missing exclusion guarantee.

### Smallest practical direction and owner decision

For trustworthy acquisition, require the host to finish and safely release the
drive, exclude further host writes, release the old Pi view and acquire a fresh
read-only view for a controlled read window. End that window before allowing host
writes again. This is a proposed operating contract, not implemented behavior.
Target-host Safe Eject/completion support is unknown. Abruptly disconnecting an
active writer does not prove its earlier writes completed.

The USB cable could remain plugged in while the medium is logically released or
unavailable, if host/gadget behavior supports that reliably. **Physically connected
does not mean continuously available for writing.** The existing source does not
establish that supported exclusive-window workflow.

Existing [maintenance admission](../installer/payload/opt/cloudstick-storage/coordinator.py)
and [backup orchestration](../installer/payload/opt/cloudstick-storage/backup-release-v1/backup_executor.py)
provide offline-operation precedent: locks, detached-controller admission and
service/mount coordination. They are not a drop-in website fix; UDC detachment
alone does not establish completed host flushing. Their live operations remain gated.

Recommended decision: **allow host completion plus an exclusive reading window
as a requirement**. If continuous writable, no-eject operation is mandatory, retain
this issue as unresolved; a small refresh patch cannot meet that guarantee.

The requirement choice does not authorize implementation, automatic detach/rebind,
active-image changes, service changes or hardware/host tests. Once the requirement
and supported host procedure are known, prepare one bounded proposal with explicit
preconditions, restoration/rollback, fail-closed behavior and synthetic acceptance
checks before requesting any live authorization.

Fixed read-only architecture assessment: gpt-6-astra/high, approval never,
exit0, finished 2026-12-06T14:25:43.568668Z. The assessment accepted no implementation
or physical behavior. Dated deployed-source inventories are historical evidence,
not a new live-state measurement. Main findings remain **14 closed / 2 open**.


The USB host writes a conventional FAT image through g_mass_storage. A Linux
read-only loop view at `/mnt/cloudstick_ro` exposes a configured folder to the
Python website. Refresh uses the original locking/remount mechanism. Locks among
Pi programs do not coordinate writes from the USB host. A read-only mount is not a
consistent snapshot; cached metadata or incomplete host writes can yield stale or
incomplete downloads. Safe Eject and exclusive offline acquisition remain required
for trustworthy backup/restoration work.

The UI service runs as pi. Loopback 8091 wraps GET and bulk POST in Basic auth;
loopback 8092 supplies local UI/control. Funnel terminates external TLS and points
at the protected listener. Remote maintenance POST is refused. Local maintenance
requires exact Host/Origin/custom header and uses a bounded Unix socket request to
a separate account. Its allowlist and systemd authorization must remain narrow.

The provisioner does not enable Funnel and refuses pre-existing routes during
commissioning. Any separately approved Funnel setup must proxy to protected
loopback port 8091; port 8092 is unauthenticated and must remain local. Read-only
configuration metadata now confirms the reference device targets 8091; no private
endpoint is published and no authenticated request was exercised.

Guardian checks local health, Wi-Fi, clock, Tailscale and Funnel configuration.
Its independent public probe expects 401 and publishes boot/monotonic freshness.
This is challenge reachability, not a successful login/download. Clock recovery
uses independent HTTPS observations when NTP is unavailable. Wi-Fi selection uses
existing saved profiles; no credentials are shipped. Captive portal and automatic
recovery claims remain partial.

Storage coordination writes durable transaction state, holds existing locks,
captures service definitions and refuses unknown recovery state. Backup creates
bounded streamed ZIP data and verification receipts; catalog/status publishing
only describes inventory, not an independent integrity check. Restoration builds
a separate candidate after checksum/capacity/identity checks. Atomic exchange and
interruption recovery remain an offline reference, not a live activation feature.

Zero 2 W has limited RAM and I/O. Single-threaded public HTTP handling, expensive
PBKDF2, ZIP staging and external diagnostics can compete with refresh and Guardian.
Bulk export caps are 128 MiB / 500 entries, with bounded traversal/time. These
limits reduce pressure but do not establish production concurrency performance.

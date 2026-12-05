# Existing component interactions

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

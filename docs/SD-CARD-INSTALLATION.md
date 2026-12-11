# SD-card installation mode — proposed

The owner requested this workflow: install and initially set up Raspberry Pi OS,
shut down the fresh test Pi, move its SD card into the Linux laptop reader, and
use Manager to install/configure CloudStick directly onto that card. This is not
merely copying an installer. The mode is **not implemented or qualified yet**.

Reuse the existing payload, release verification, configuration/image primitives,
Qt preferences, checkpoints and postconditions. One bounded static architecture
assessment inspected19relevant files. It confirms that existing live Pi functions
cannot safely be redirected to a mounted directory: they inspect the running host,
install packages, create accounts and start services. No rewrite of the application
payload is proposed.

The required addition is a dedicated administrator card writer. Qt remains
unprivileged. A reviewed plan must bind one confirmed disk, paired root/boot
partitions, mounts, package hashes/settings and exact destinations. Reject laptop
root disks, working/original cards, existing CloudStick state, unsafe links and
changed targets. Preserve exclusive configuration backups and durable single-use
recovery state; never retry uncertain writes automatically.

Proposed offline work installs actual application files/configuration and prepares
a NEW blank16GiB virtual-USB image using existing image checks. It must never format
SD partitions or replace an existing image. It must not fabricate configured Debian
package records. Missing ARM package configuration, real hardware/service verification
and account sign-ins cannot be claimed complete from an x86 laptop. A narrowly
bounded one-use completion path after Pi boot is a proposed new permission model,
not an accepted implementation. Filen/Tailscale account login, cloud uploads and
public Funnel activation remain explicit separate actions.

**Approval boundary:** current privileged installation is Pi-physical-console-only.
The owner requested local development of the SD workflow; explicit approval of the
new laptop-writer/one-use-completion permission model is pending. The prepared
approval covers source development, disposable root/boot-tree tests, independent
code/security and visual review, package integration and sanitized development-branch
publication. It grants no actual card writes, privileged helper installation, Pi
connection, account/cloud operation, new laptop dependency installation or main merge.
A later exact device-bound approval is required before hardware execution.

Tests must cover wrong/swapped disks/partitions, target replacement, traversal and
links, protected existing installations, dependency gaps, ownership/hash changes,
disk-full/interruption/recovery, stale UI state and absence of laptop service or ARM
execution. Synthetic tests will not establish real-card durability or physical success.

Current candidate remains `v0.6.0+candidate3`. Its inert package was installed on
the fresh test card; boot preparation stopped before writes with `REVIEW_REQUIRED`.
That route is not being retried while the requested SD workflow is resolved. The
original working card remains protected. [Actual evidence](FRESH-INSTALL-QUALIFICATION.json).

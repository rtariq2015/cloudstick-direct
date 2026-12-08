# Installation candidate

Do not install this provisional baseline on the working device. Fresh provisioning
is separate from an upgrade and remains unqualified on fresh hardware. Inspect
`installer/provision.py` and its complete host/console/detachment gates first.

Safe laptop verification: `PYTHONDONTWRITEBYTECODE=1 python3 installer/install.py verify`.
`install.py stage` copies a verified payload into a new private home directory; it
does not activate services. It stages the baseline verifier, manifest and README.
Fresh provisioner and tests remain in this repository and are not an upgrade path.

The candidate targets Debian 13 aarch64, Pi Zero 2 W, pi UID/GID 1000, an existing
dwc2 boot declaration, no existing CloudStick installation, and sufficient space
for a new 16 GiB image plus protected reserve. It requires a physical console,
detached controller and explicit local confirmation before prepare/commission.
Never execute those actions on a laptop or deployed installation.

Review required packages before an approved fresh-device install: Python 3,
python3-requests, dosfstools, mtools, util-linux, kmod, systemd, NetworkManager,
curl, Tailscale, zstd, rsync and account-management tools. Storage candidate copying
invokes rsync (`storage_core.py:298`); the provisioner's command preflight does not
check every component prerequisite, so its success is not a complete dependency audit.
Existing packages are reused;
no dependency installer or fabricated version lock is supplied. Existing Pi package
metadata was historical evidence only; compatibility must be rechecked locally.

Prepare generates distinct salted website and maintenance password verifiers,
private registry/journal state, a dedicated maintenance account and blank image.
Credentials stay 0640 with intended reader groups; auth directory stays 0750.
Public probe storage is 0700, owned by pi to match both Guardian and the UI;
its atomic status file remains 0600. Never make authentication files world readable.

`--origin` substitutes the invalid endpoint template only after strict HTTPS
Tailscale-name validation. It does not register DNS, log in or enable Funnel.
Set `CLOUDSTICK_SHARED_FOLDER` using an approved UI service override to the chosen
single folder name; the shipped `qualification` value is synthetic. No deployment
specific folder label is a universal default. Origin and folder changes must be
reviewed against both source and service configuration.

Commission starts only local services after checksum/image/identity gates and
explicit console confirmation. Clock/Wi-Fi timers are opt-in. Funnel, remote
authorization, desktop switching and production restoration remain separate work.
Preserve incomplete preparation journals rather than rerunning blindly.

Default commissioning leaves Guardian and clock timers disabled. Backup readiness
requires those timers and Tailscale, so local commissioning success does not mean
backup readiness. The explicit network-maintenance option is an opt-in, not an
authorization to enable it during this baseline task.

Browser repair authorization is deliberately **unprovisioned**: no sealed root
approval or polkit policy is installed. Maintenance can authenticate while systemd
repair actions are denied. Do not add permissions to make those actions work.

The maintained installer retains the USB gadget startup
safety guard. Unsupported automatic desktop switching
and its obsolete backup-service dependencies have been retired.

The Linux graphical desktop is unaffected.
Automatic USB role switching is not provided by this installer.
Historical implementations remain available in Git history.

See [review disposition](REVIEW.md) and [inherited blockers](KNOWN-ISSUES.md).

# Milestone 0 baseline — provisional

## 2026-12-06T02:25:35Z — Candidate divergence after source reconciliation

The newly edited individual-download website candidate is NOT deployed. The dated 49-file selected-original reconciliation below describes the recovered reference, not this edited website version. SOURCE-INVENTORY.json preserves original hashes and updates only the website candidate hash; DEPLOYED-INVENTORY.json remains unchanged.

Recovered December 5, 2026, from 203 privately extracted regular export files.
Fresh_Installer_V1 supplies the canonical `installer/payload` layout (49 files).
Final_Update supplies website and Guardian. Atomic activation review remains
outside the installed payload under `reference/activation`. Older development
stages and duplicate exports remain private, rather than becoming parallel products.

[SOURCE-INVENTORY.json](SOURCE-INVENTORY.json) records selected source family,
original archive-member mtime/hash, candidate hash and variant count. `source_mtime`
is seconds since Unix epoch (UTC), explicitly sourced from the original tar member
inventory; extraction filesystem times are not used. All 49 mappings are checked
against the sanitized [export inventory](EXPORT-INVENTORY.json).
[Provisioner provenance](INSTALLER-PROVENANCE.json) separately records its unchanged
source hash and corrected candidate hash outside the payload. Timestamps are provenance,
not version authority. First-party engine pins and the payload manifest are rebuilt
from selected bytes; these are not third-party dependency locks.

Private inventory preserves all exported member hashes and mtimes. Initial remote
enumeration stopped at access denials. A later owner-authorized, bounded read-only
collection recovered 43 current payload files and five rollback references. A separately
approved one-time administrator export recovered the remaining six at
2026-12-06T01:47:22.858787Z. All49 inventoried file hashes match their selected
original exports across these dated collections, including Final Update website/Guardian.
The new six also exactly match the sanitized candidate, so no payload changed.
This is not a simultaneous/full-host snapshot or a release qualification. See the per-file
[deployed inventory](DEPLOYED-INVENTORY.json) and [runtime versus installer matrix](DEPLOYED-BASELINE.md).
Sanitized candidate hashes remain distinct from original deployed hashes. This is
source provenance and configuration evidence, not behavioral or deployment acceptance.

Consolidation changes: generalized private endpoint literals to `cloudstick.invalid`;
shared folder selected by `CLOUDSTICK_SHARED_FOLDER`, default synthetic
`qualification`, validated as one directory component; retained GET's two-second
mount retry and bulk's immediate failure behavior. Probe status retains expected
401, boot ID and 360-second monotonic freshness. The 0700 probe directory is owned by the existing pi service account, allowing
Guardian to publish and the pi website to read without weakening credential permissions. This publication correction is laptop tested,
not deployed or physically qualified.

| Component / source | Dependencies and installation | Evidence classification | Limitation / next work |
|---|---|---|---|
| Website / Final_Update | stdlib, web_auth; UI service | Implemented, historical physical user verification; local regression tests | Concurrent FAT reads lack snapshot guarantee; public authenticated download qualification pending |
| Gadget/refresh / Fresh Installer | g_mass_storage, mount, flock; gadget service/refresh timer | Implemented, historical 4→16 GiB/reboot claims | Host coordination, interrupted refresh qualification pending |
| Guardian/Wi-Fi/clock / Fresh + Final | curl, nmcli, timedatectl, Tailscale, Python requests; timers | Implemented, partial historical physical evidence | Captive portal recovery and complete failover remain unverified |
| Public probe / Final | curl, atomic JSON publication | Implemented, local simulation tested | 401 tests reachability/auth challenge, not authenticated data access |
| Maintenance / Fresh | Unix socket, separate account, systemd permissions | Implemented, partially audited | Credential/session and privileged integration need independent review |
| Storage coordinator/core / Fresh | FAT/mtools, loop tools, locks, systemd | Implemented, simulation tested | Local passes are not live consistency qualification |
| Backup executor/catalog/status / Fresh | stdlib ZIP/hash, storage engine, timer | Implemented, simulation tested | Historical actual backup count zero; browser inventory display pending |
| Restoration candidate / Fresh | pinned engine, FAT tools, detached candidate | Implemented, six simulation tests | Full 16 GiB physical reconstruction pending |
| Atomic activation / separate review export | Linux renameat2, journal | Disabled reference, six disposable tests | No production activation entry point installed |
| Fresh installer / Fresh | Debian packages and local console | Implemented candidate, seven local passes, one privileged fixture skipped | Fresh hardware commissioning unverified |
| Desktop switch / Fresh | retained desktop/session manager | Partial, historical desktop retained | Complete transition not requalified |

Capability caveats: storage copying requires rsync; default commissioning leaves
Guardian/clock timers disabled although backup readiness requires them and
Tailscale; the current reference device has both enabled. Candidate browser repair
authorization is deliberately unprovisioned; deployed authorization was not inspected. Full desktop
transition imports an uncaptured legacy installer module; its independent startup
guard remains present. These are known gaps, not merely missing hardware tests.
See [installation prerequisites](INSTALLATION.md) and [review record](REVIEW.md).

Historical 30.76 GiB free disk, 187 MiB available RAM, 12 GiB cleanup and zero failed
services are observations from prior reports, not current measurements. Historical
backup8/restoration6/activation6/installer8 claims total 28 tests; this run records
27 passing and one skipped across those groups. Source presence is not completion.

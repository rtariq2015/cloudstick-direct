# Milestone 0 baseline — provisional

## Owner-accepted provisional baseline — 2026-12-06T16:03:36.907218Z

The owner accepted the documented **provisional source baseline** and authorized
merging PR2. GitHub confirms [PR2](https://github.com/rtariq2015/cloudstick-direct/pull/2)
merged at 2026-12-06T16:02:06Z with merge commit
`3a3de898bb0e833a4635b32f47b51fab8bb66bd4`, preserving the topic commit history.
The accepted PR head was `8cd1a5981062d1c154c53e620f74ad9e77088cc8`.
`main` is now the portable source/status baseline.

Acceptance retains14closed/twoopen main findings, partial safeguards and all
hardware/capability qualification limits in the summary below. It does not establish
complete production qualification, a successful real backup/restoration or fresh
installation, or elimination of concurrent-write/overall-HTTP limitations.
No Pi operation, branch deletion, force push, protection bypass or release occurred
as part of this merge. No current-head automated checks existed at the merge
precheck; recorded scoped local/independent evidence and historical bot-review scope
are unchanged. Further work requires a new bounded owner instruction.


## Historical preparation and evidence

## Owner baseline acceptance summary — 2026-12-06T15:26:02.151688Z

**The approved source corrections and safeguards are complete.** The proposal is
to accept this as a **provisional source baseline with known limitations**, not
as complete production or hardware qualification. Nothing is merged.

| Area | Verified outcome | Evidence limit |
|---|---|---|
| Source recovery | All49 selected original payload paths reconciled across two dated collections; sanitized source and installer preserved in PR2 | Not a simultaneous whole-device snapshot |
| Main issue board | 14 closed:13 Pi-installed source corrections and1 local installer correction | FAT consistency and overall HTTP lifetime remain open |
| Additional safeguards | Public header/body input protection and observed-change download checks reviewed and installed | Partial risk reduction; no snapshot/completion or whole-request guarantee |
| Latest scoped local validation | 36 selected tests passed, payload/status/provenance/diff checks passed | Not a fresh rerun of every historical test group |
| Latest independent code review | Exact guarded-download tree accepted;22 methods and30 supplemental memory scenarios passed;4 original behaviors reproduced |14 methods blocked by sandbox temporary-fixture restrictions,28 environment-error records; worker36pass separate |
| Normal device/browser checks | Website navigation, one individual PDF and one-file ZIP passed; ZIP bytes matched individual, PDF byte count matched listing | No host-original byte comparison, semantic PDF page rendering, concurrent-write or interruption test |
| Publication | Existing draft [PR2](https://github.com/rtariq2015/cloudstick-direct/pull/2), source change `dd17fb4`, reporting head `06d8ea1` at preparation | Current default branch stays unchanged until an owner-approved merge |

### Two remaining source-level limitations

1. **Reading while the host writes:** the owner requires continuously connected,
   writable USB. New checks reject some detectable changes; cached/hidden host
   writes and last-check races can still produce an inconsistent view. The
   operating requirement is recorded; this risk remains open, not fixed.
2. **Overall HTTP request duration:** input phases have15-second absolute limits,
   but authentication/handler/individual-transfer lifetime has no global cap.
   Two full-scope attempts stopped without a safe implementation; their budgets
   remain exhausted.

### Qualification and capability limits

Real backup, reconstruction/restoration, activation, fresh-device installation
and interrupted-operation hardware qualification remain separate. Offline atomic
activation is a disabled reference. Some installed backend source corrections take
effect on a natural future invocation/start; installation receipts alone do not
prove their running process versions or real operations. Installation prerequisites
and capability caveats remain in [INSTALLATION.md](INSTALLATION.md) and
[KNOWN-ISSUES.md](KNOWN-ISSUES.md), including captured-source gaps, rsync and
commissioning defaults.

Fixed independent reviews accepted the scoped candidates. CodeRabbit and Pullfrog
results are dated to earlier commits; there is no new current-head bot approval.
Successful review execution is not approval. No confidential file names, contents,
private endpoints, credentials or raw logs belong in this baseline.

### Decision ready for the owner

Approve this provisional source baseline **with the stated limitations**, or name a
specific acceptance blocker. Acceptance and permission to merge are separate.
No new code, device operation, retry-budget reset, merge or production release is
authorized by preparation of this summary.


## Historical baseline record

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

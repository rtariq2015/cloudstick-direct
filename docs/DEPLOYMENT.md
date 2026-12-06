# Deployment gate and operations

## Mode admission and HTTP-check fixes installed — 2026-12-06T11:08:05.412910+00:00

Reviewed1279bbe/843 mode guard and prior47dc HTTP fix installed with coherent five-file source/pin delta. SourceStage07=1248e6f0, Stage09=268c7d77, coordinator=6945bb27, backup pins=caaca89f; actual restore pins=9a90e745 (same reviewed JSON values, existing formatting retained). Pre/post all code-pin hashes and syntax PASS; protected originals retained. Zero service/import/journal/USB/network/backup/restore actions; restoration NOT activated. Worker34passes/1rootskip+9disposables; independent memory6groups+9virtual cases and provenance1/checks passed, focused filesystemfixtures temp-blocked. Main16:6installed,10open; next observation-only Wi-Fi candidate eligibility.


## Backup ownership guard installed — 2026-12-06T10:13:23.909904+00:00

Reviewed3c977a2/tree329cc989 installed as executorSHA256 `6d56d94eed3044ddea928a29002c425a67a2bb430cc64fcf2499a3ae30d937a8`; actual live pin manifest `3861e5c39b66ef2c121111365201434afcb44acce640c084ce7d2461d50c93c0` changes only matching executor entry, preserving other live dependencies. Protected original pair retained; syntax/JSON/hash verified. Zero service actions/imports/backup/restore/journal or image operations.36selected local passes; independent acceptance with memory-fixture6 and supplemental4 plusdiagnostics3/provenance1 passes, normalownership fixtures temp-blocked. Diagnostics auth fixture now intercepts actualread_bytes, runtimewebsiteunchanged. Main16:4installed,1candidate-only,11open; nextsourceissue Stage07 mode admission.


## Diagnostics fix applied to running website — 2026-12-06T10:00:55.286123+00:00

Reviewed1eebc00/f504tree installed as websiteSHA256 `398d9ec64c490822873a48c5694cf66ac835c9f1b5cf9b3b9f5179a85a635db7`; private settings/downloadfix retained, originalcodebackedup. Website-only restart verifiedactive/running and expectedunauthenticatedHEAD401; no rollback.16selectedlocaltests and4independentpasses; original3outagefailures reproduced synthetically. NoactualUSBoutage/full diagnosticssuite/filedownload orhardwaretest. Three main fixes installed; onecandidate-only and12open of16mainitems. Nonblockingtestauth read_bytes isolation cleanup queued with next scopedbackuptransactionownership fix.


## Catalog atime fix installed — 2026-12-06T09:47:57.087595+00:00

Reviewed code commit65b21f8 (exact tree501e425) is installed on Pi as catalogSHA256 `6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24`.27selected local tests passed; fixed reviewer accepted with no blockers, independently mocked core behavior (5tests passed/22temp-environment errors in readonlysandbox). Original code backed up; syntax/hash and owner/mode verified. Zero service actions, module import or real backup/restoration; original/deployed inventory remains dated history. Access-time changes no longer falsely reject unchanged archives; real identity/content-metadata checks retained. Continue next recorded diagnostics mount-gate issue using synthetic tests.


## Download fix applied to running website — 2026-12-06T09:37:04.750818+00:00

Applied independently reviewed083be6d individual-download block to Pi. Installed file SHA256 `a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da`; private settings/all other bytes preserved, original code backup protected on device. Website service alone restarted: active/running and expected unauthenticated loopback HEAD401 verified, no rollback. No real USB file download, image/network/auth/Guardian/recovery change or hardware qualification. Download response-corruption issue closed live; concurrent FAT consistency remains. Owner requests continued confirmed software fixes.


No deployment is authorized by Milestone 0. Preserve the existing working system,
image identity, trusted SSH identity, credentials, saved network profiles and
rollback resources. Independent review and source reconciliation precede any
separately approved rollout. A PR/local test pass is not hardware acceptance.

For an approved operational investigation, start with source hashes and narrowly
scoped service metadata. Stop on permission or identity failures; do not repin keys,
use sudo or restart services to obtain evidence. Never retrieve actual USB files,
images, backups, credentials or raw private logs for routine diagnostics.

Normal user flow is browse/download after the host finishes saving. Use Safe Eject
and approved exclusive acquisition for consistent backup. Refresh availability may
be transient: GET retries for two seconds; bulk export can immediately fail and
must be retried by the user. A successful download does not prove concurrent-write
consistency. Local control is distinct from remotely exposed browsing.

Troubleshoot by layer: USB/readonly-view availability, local listener health,
authentication challenge, Tailscale agent, Funnel configuration, then public probe
freshness. A stale probe from another boot must not be trusted. A 401 is expected
without credentials; it does not verify file access. Timer inactivity between runs
can be normal for oneshot services. Do not treat every inactive service as failure.

Any live service, USB, network, cloud destination, authorization, image, scanner
or deployment change needs its own exact explicit owner approval and recovery plan.

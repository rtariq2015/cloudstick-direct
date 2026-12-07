# Physical device intelligence preparation

## Latest baseline — 2026-12-07 02:24:21 UTC

The approved read-only SSH collection **succeeded** in 2.18 seconds using the
existing trusted connection. The earlier SSH255 attempt below is historical.
No retry, privilege elevation or production change followed this successful run.
The [structured baseline](DEVICE-BASELINE.json) records per-file hashes,
observation times, service counters, reference classifications and limitations.

| Selected application-file result | Count |
| --- | ---: |
| Exact verified GitHub main match | 38 |
| Known original/deployed reference or installation receipt, differing from main | 5 |
| Protected and not read | 6 |
| Missing among selected paths | 0 |
| Readable differences not accounted for by retained evidence | 0 |

The development reference is GitHub main
`d5923fce98144333bfbabea52fdefd039aaac335`. All49 reference blobs were checked
against GitHub tree object IDs and SHA-256 calculated from those matching bytes.
This does not identify the complete installed Git version or prove behavior.

Five known variants are the UI service, tmpfiles configuration, website server,
Guardian source and restore-release pins. The last file initially lacked a match
in the comparison helper's limited historical set; its hash was then found in the
retained accepted installation receipt/status. No new Pi read was needed. These
differences are not automatically defects or outdated code, and no replacement
is proposed from hash differences alone.

Protected paths remain desktop-pause.conf, maintenance/server.py, desktop_mode.py,
clock_recovery.py, publish_clock.py and cloudstick-direct-refresh. The exact known
paths and statuses are in the JSON. Access protections were preserved. Shallow
discovery found28regular entries and6directories outside the known list, with names
and contents withheld. Their purpose and tracking status are unclassified; this
is a bounded application baseline, not an inventory of every installed file.

| Snapshot measurement | Value |
| --- | --- |
| Available memory | 196.1 MiB |
| Available root filesystem space | 30.8 GiB |
| CPU temperature | 38.6 °C |
| Load averages, 1/5/15 minutes | 0.18 / 0.19 / 0.18 |
| CPU count | 4 |
| Selected systemd units in failed state | 0 of12 |

The website unit was active/running, timers were active/waiting, and the
maintenance socket was listening. Successful inactive timer/socket-triggered
services are not necessarily faults. Service memory accounting was unavailable.
This is a dated resource snapshot, not a stress benchmark, functional USB check,
backup/restore test or current continuously monitored health.

Trail structural freshness, categorization scope (installer/tools/tests), skeleton
retrieval and consistency were verified for the development checkout. No deployed
or private contents were indexed. Fleet1.5.1 cannot provide the required restricted
standalone Pi integration; no pairing/settings changes were made and no snapshot
import is claimed. The sanitized JSON/Markdown snapshot is the supported fallback.

ShellCheck0.12.0/Bats-core1.14.0 configuration is independently accepted; retained
functional and fresh-process evidence is preserved. Gitleaks is inactive and off
the active roadmap. Collection method and guards were independently reviewed;
live results were schema-validated and compared by the coordinator, without an
additional review run or a claim of complete security/hardware acceptance.

Next: prepare the existing installer scope for a spare SD card using this baseline.
Retain six protected files and opaque discovery gaps as explicit limitations. No
production installer execution, release or new feature implementation is implied.

### Historical preparation and blocked-attempt records

## Verified outcome — 2026-12-07 UTC

Independent review accepted the scoped ShellCheck/Bats configuration and the
bounded, unprivileged collection package. The reviewed staged tree was
`957d837ee8f6416d9d7b7b57420d46bcf9b46ffc`; later factual reporting edits do not
represent another source review. Gitleaks remains inactive and outside the active
roadmap. No security-coverage claim is made.

GitHub main was verified as `d5923fce98144333bfbabea52fdefd039aaac335`.
All 49 selected source references were verified against GitHub tree blob IDs,
then SHA-256 calculated from the matching local Git blobs. These are development
references, not evidence of installed bytes.

The approved one-shot SSH collection exited **255** after **0.514832 seconds** and
returned no validated device report. Its sanitized receipt does not identify the
underlying SSH cause. No replay, privileged fallback or configuration change was
attempted. The installed-file inventory, unknown-file identification, comparison,
hardware measurements and service-health baseline remain **not observed**.
Historical device observations must not fill these gaps or become current green
status. Local Tailscale reported running; that does not prove Pi reachability.

Next dependency is access through the existing trusted SSH connection. Preserve
the consumed receipt; a replacement collection requires its own recorded bounded
invocation. Do not change keys, host trust, Tailscale or production settings.
Fleet integration remains unsupported as described below. Installer development
is the subsequent roadmap item, not automatically started by partial preparation.

The remaining paragraphs describe the reviewed package and its original
preparation state; they are not claims that a live device report was obtained.

CD-PDI-20261207 prepares read-only evidence collection on the development computer; no live device or website calls occurred. Exact code, transport argv, file/unit allowlists, SHA256 pins and synthetic tests stay in the private milestone sidecar for independent review. No application source changed.

The package hashes49known installed regular source paths from the installer/source inventory, up to2MiB each, with nofollow directory descriptors and before/open/after/name identity checks. Missing, protected, symlink, unstable, size-limit and unknown observations remain explicit. Unknown app directory children receive bounded shallow type metadata and ordinal IDs only (128entries per directory); no unknown contents/names or recursive traversal. This is not full filesystem inventory. No protected-root exception is reused.

Health fields: uptime seconds, load1/5/15, CPU count, MemAvailable KiB, root capacity/available bytes, accessible temperature Celsius; selected cloudstick service ActiveState/SubState/Result/NRestarts/MemoryCurrent bytes/CPUUsageNSec nanoseconds only. Every observation carries UTC, duration and evidence class. Reads may affect atime and kernel accounting. Per-file2MiB, remote90seconds, local100seconds, stdout128KiB; each service command4seconds/4KiB. No stress, journal, environment, commandline, credential, network-profile or private-config dumps.

Proposed sanitized report: schema_version, report_generated_utc, local_verified_commit, github_main_sha (null until independently obtained), observation UTC/duration/evidence_class, known path/hash classification, explicit coverage gaps, health with units/unknowns, opaque unknown-entry types, limitations and reviewed package digest. Source equality, original equality and dated known-deployed equality remain separate. Known historical divergence from exact main is evidence for review, not automatic outdatedness/fault; private variants can be intentional. Never infer installed Git commit from UI or selected hashes. A dated snapshot gives no current green state.

Coordinator must obtain exact GitHub main SHA/per-file hashes via existing authorized read connector or gh and record it separately from local base and Pi observations. Strict trusted known_hosts, existing identity, BatchMode and zero retries are pinned privately; unavailable authentication blocks dependent collection, with no password harvesting, key/network changes or bypass. No remote files intentionally changed; stop on error, no recovery mutation. Current package awaits independent review before collection.

Fixed architecture assessment of Fleet1.5.1 found only Orca-paired environments, with no supported bounded standalone SSH/Tailscale/manual snapshot/privacy integration. Do not register/pair Pi or change Fleet settings. Existing development-computer monitoring remains separate. Use the independently reviewed manual collector and sanitized JSON/Markdown fallback. Trail maps this public development checkout only; device/private source is never indexed. Installer work resumes only under its separate approved scope.

# CloudStick To Go and CloudStick Link refinement report

**Local development candidate · 1 January 2027 · No live changes**

The public website setup now stops counting when the protected page responds. Setup still checks the address, routing and password protection before offering a link. Home and Link explain more of what they know, and quieter background work leaves more room for actual incidents. **The next release still needs a combined image and a separate hardware check.**

## What changed

| Area | What the user sees | What was checked |
| --- | --- | --- |
| [Website setup](../device/cloudstick-os/firstboot/setup_ui.py) | One publishing timer. After the sign-in page responds, a separate final check appears. The finished screen offers the verified address and explains monitoring. | The simulated stage sequence used to leave five callbacks pending until their next tick. Now at most one runs, and none remain during final verification or completion. Failure still withholds the link. |
| [Website files](../device/website/files.js) | Faster search and filtering in large folders. | The candidate skips unnecessary sorting and moving rows. Refresh recognizes a new set of files even with an identical count. Sorting, selection, clearing filters, favorites and repeated empty refreshes passed. The server outside the script literal is byte-identical. |
| [Pi Home](../device/cloudstick-os/firstboot/dashboard_ui.py) | More legible status cards, a Guardian schedule in the footer, and separate groups for connections and storage or software. | Failed observations clear old values and allow the next reading. An active service alone cannot prove a transfer succeeded. Home was checked at 800 × 480 and 900 × 560. |
| [Link](../device/cloudstick-os/laptop/start.py) | Wi-Fi, USB and backup status together, a count of services needing attention, the last reported backup activity when available, and a retry button after a failed connection. | Only known activity labels from a recent collector report are shown. Old, malformed or unavailable reports clear the activity. Retrying is explicit. A retry never resends a maintenance command. Checked at 770 × 550 and 1040 × 686. |
| [Setup](../device/cloudstick-os/firstboot/setup_ui.py) | The real step and time observed on that step replace a percentage that could sit unchanged. | Status reads run on the existing worker. Only one can be outstanding. A response for an old screen cannot replace the current one. An interrupted installation remains guarded. Actions still check readiness immediately. |
| [Diagnostics](../device/cloudstick-os/firstboot/event_history.py) | An old Guardian result cannot become a new success just because the collector ran. Long periods of quiet do not fill history with identical messages. | The one-minute Guardian schedule has a five-minute result age limit at collection. Link separately requires a collector sample under 20 minutes old. Heartbeats preserve the initial failure time, even across 519 quiet intervals. The 512-entry bound still applies. |
| [Backup](../device/cloudstick-os/backup/worker.py) | Fewer repeated progress writes without changing how a file is queued, sent or verified. | Consecutive unchanged readings within five seconds are combined. Changes and failed writes are retried without suppressing the next distinct update. The long-transfer heartbeat remains. |

The prior automatic Wi-Fi recovery and clock setup task finished first. Its [separate dev21 evidence](PROJECT-STATUS.json) recorded 184 checks, an offline ARM64 guest install and normal startup, and preservation of the off switches. That image predates the refinements here. Those results are excluded from the counts below.

## Measurements

Same laptop, saved working-tree baseline versus local candidate. Times are milliseconds. CPU is process time, memory is peak process resident memory in MiB. The first-window tests end after the first display update, before background checks finish. Nine alternating pairs used isolated homes and a virtual display. The setup style was measured again in nine pairs at 1024 × 720. Differences of a few milliseconds can be normal variation.

| Workload | Elapsed before → after | CPU before → after | Peak memory before → after |
| --- | ---: | ---: | ---: |
| Link first window | 167.27 → 161.00 | 153.87 → 148.74 | 41.95 → 40.97 |
| Pi Home first window | 236.16 → 225.56 | 256.69 → 248.51 | 116.43 → 111.03 |
| Setup first window | 231.36 → 234.08 | 251.53 → 254.34 | 114.45 → 114.48 |
| Five-file queue and verification using a fake remote | 222.89 → 225.18 | 26.28 → 27.36 | 27.78 → 27.81 |
| 80 repeated backup progress reports | 10.53 → 0.31 | 10.45 → 0.31 | 14.69 → 14.75 |

- **File filtering** on 300 synthetic rows fell from 12.75 to 2.65 ms on a 390-pixel display and from 16.05 to 2.40 ms at 1366 pixels. Each median covers 20 filter events in Chromium. Five-load medians were 66.96 → 66.05 ms and 73.85 → 71.62 ms respectively. Load times varied between runs. There is no reliable page-load speed claim.
- **Background activity** fell from 80 file replacements to one for an unchanged burst. Ready-screen polling fell from 20 to four checks per simulated minute. The diagnostic collector and Accounts skip address, SSH startup and public-key lookups they do not display. The full connection screen still collects those details.
- **Installation** showed 41.07 → 40.95 ms median to extract the desktop package on the laptop. Each extraction matched the reference tree. Four simulated stage changes with 50 ms reads took 407 → 287 ms in one trace. Time spent blocking the interface fell from 407 to 0.31 ms and status calls fell from nine to five including initialization. This measures presentation and unpacking only. End-to-end installation time on a Zero 2 W remains unmeasured.
- **Interpretation** is limited to these workloads. Website data and cloud replies were simulated. Transfer time and Setup startup stayed roughly flat with a small increase. No real Filen speed, internet latency, battery life, continuous device CPU use or SD wear result can be inferred.

## Verification and recovery

**653 automated checks passed** in the final component suites. No skips in this total. The [structured report](PROJECT-STATUS.json) records suite counts, timestamps, exact input hashes and the development base. Local changes started from the existing uncommitted work. No new PR, GitHub Actions, CodeRabbit or Pullfrog result applies.

| Suite | Passed |
| --- | ---: |
| Pi desktop, setup, publishing and status | 106 |
| Extracted Link package, pairing, login, updates and USB | 169 |
| Backup queue, integrity, corruption and recovery | 117 |
| Wi-Fi, restart and storage guards | 70 |
| Timer installation, setup and card layout | 30 |
| Reporting, simulated devices and website build | 66 |
| HTTP request handling and concurrency | 57 |
| Virtual Pi fixtures using the checked fresh14 core | 38 |

**Additional checks.** The [offline listing test](../device/website/check_listing.py) and browser smoke passed at desktop and mobile widths. Browser smoke reported zero horizontal overflow, unexpected requests or page errors. All 16 tooling cases passed across separate runs. The combined tooling command initially lacked the expected environment path, then its isolated copy lacked the browser location. The two browser guards passed separately with the existing browser path. Ruff found no issues on changed Python files. Bandit retained the same 18 low-severity subprocess notices, with no additions or medium or high findings. No dependency, daemon or permission was added.

**Corrections during testing.** The first Link runs used a source-only layout and then a non-isolated interpreter. The installed connector requires the extracted layout and isolated Python. The full package suite passed with both. A test loading an existing GTK module instead of the mock event loop was isolated and the combined desktop suite passed. The first virtual fixture selected helper templates, then the documented historical fresh11 package lacked the newer repair-status operation. The [corrected instructions](../device/cloudstick-os/image/virtual-pi/README.md) now identify fresh14 and compare all four relevant inputs before testing. The earlier fixture failures remain recorded. The checks do not establish compatibility with fresh11.

**Independent review.** A read-only audit examined backup, logging and service interactions. A second pass identified loss of the original outage time and possible stale status after a failed Home reading. Both have regression tests. The follow-up reviewer confirmed the corrections and found no additional material problem in the reviewed paths. This source review covered selected paths and provides no security certification. The final progress-bar contrast adjustment and test-only changes were verified locally afterward.

**Rollback.** The pre-change working tree, file digests and separate test artifacts were kept privately. The older event-history reader still reproduces its expected digest. No device, installed Link, public website, trust key, login, user file, shared drive, GitHub release or card was changed. The signed or pinned release inputs stay intact. The rebuilt desktop package is an isolated test fixture. Do not distribute it under an old version number.

## Findings to carry forward

See the [2 January service recovery review](SERVICE-RECOVERY.md) for the follow-up on duplicate checks, status freshness and safe recovery.

1. **Release assembly.** Link dev20.13 was built and extracted locally. The Pi UI, backup worker and generated website are separate tested components. The website builder recognizes the exact existing styled source and the older approved input and refuses unknown inputs. The released installer and previously tested card still contain their previous versions. Assemble a uniquely versioned candidate, verify all hashes, run fresh install, upgrade and rollback together in an isolated ARM64 guest, then use a spare card for physical acceptance.
2. **Physical testing.** Measure cold startup, steady-state memory and CPU, installation time and actual five-file throughput on a Zero 2 W. Confirm the protected public link and failure cleanup from a separate network, USB reconnect, a clock reading and a safe Wi-Fi failure test. No live service was contacted to reproduce the user's original publishing event.
3. **Backup evidence.** The queue repairs a damaged copy by replacing it and unlinking the previous damaged bytes. That limits later forensic inspection. Leaving unknown blobs behind could interfere with queue safety. Review a bounded, separate quarantine policy before changing retention. No data migration or retention change was made.
4. **Service overlap.** The Wi-Fi controller and Guardian use different network probes. Preserve their distinct interface checks until an offline comparison demonstrates the same safety behavior. No working service, dependency or recovery feature was shown safe to delete. History is bounded and a last observed activity can be older than the latest collector run.

## Proposed next release for multiple devices

**Recommendation for review only.** Keep a single local owner profile in Link. For one person and several Pis, a new internet account system adds a password reset service, user database and maintenance burden without solving a current need. Keep the public website password-protected. Keep management private and separate from public file access.

1. **Start read-only in the lab.** Give each paired Pi its own stable random identifier and verified identity. Keep editable names and changing network addresses separate. Show each device's online, offline or unknown state, time last seen, and last verified synchronization separately. A missing result stays unknown. The current two-slot lab demonstrated independent names, offline metrics, removal without disk erasure and an unaffected online neighbor. The lab slot is not a production identity.
2. **Separate access.** If approved, store each Pi's credentials as a separate entry in the laptop password manager. Keep tokens out of settings, logs and lookup attributes. The [Secret Service guidance](https://specifications.freedesktop.org/secret-service/latest/lookup-attributes.html) explains why lookup labels may be readable. Require a fresh pairing when the device identity changes. Allow independent revocation and never replay a failed maintenance request on another Pi.
3. **Plan for replacement.** Retire a Pi by revoking its access and preserving its file history, archive reference and last verified synchronization as read-only information. Removing its name from a dashboard must not delete files. A replacement gets a new identity and new secrets. Preview which settings will be copied before restoring them. Export only non-secret configuration by default, encrypt private backups and practice an isolated restore as recommended by [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html#29-downtime-break-glass-backup-and-restore).
4. **Add a private dashboard only after review.** Use the same per-device state in Link and a private website view. Test duplicate names, mismatched credentials, an offline Pi, stale readings, a replaced card and a retired device before enabling actions. Consider a shared account service only when different people need separately revocable access. No account or multi-device architecture was implemented.

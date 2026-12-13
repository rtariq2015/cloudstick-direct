# Known issues and evidence gaps

## 2026-12-13T18:14:44Z — Preview 13 · stopped backup comparison traced to Manager

The exact rejected step in the 2026-12-13T18:00Z sample check is unknown. The candidates are the device or route consistency check at sample-token, a closed session, or an out-of-order event. Manager reports every local event rejection as "Filen asked an unfamiliar question", which is misleading. The Pi system log was unreadable without elevated access. Backup comparison 1/2 used; it remains unverified.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T18:09:20Z — Preview 13 · website sign-in passed, backup comparison stopped

The backup comparison is unverified. The Pi-to-Manager sample-check event sequence did not match the installed Manager, and the exact event is unknown. Diagnosing it needs read-only Pi helper version and log evidence under separate approval. The generic error text is misleading. Website sign-in rests on the owner's report from 2026-12-13 on this computer only; remote and Tailscale browsing were not tested.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T17:59:01Z — Preview 13 · first Home check on the installed desktop

This is an observation at 17:57:44Z, not current device health. The four unavailable or untested diagnostics, website sign-in, file transfer, private-route browsing and a downloaded backup comparison remain unverified. Manager was already showing a local website link during the check; its use was not verified.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T17:54:26Z — Preview 13 · desktop upgrade verified

This was an existing desktop upgrade only. Manager was not launched after the upgrade. A clean installation, in-app update, physical Home checks, browser authentication and a downloaded backup comparison remain separate. Graphical Zorin Software authorization timed out twice at five minutes.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T17:12:29Z — Preview 13 · graphical desktop upgrade cancelled by installer

Existing desktop only. A clean installation, in-app update, physical Home checks, browser authentication and a downloaded backup comparison remain separate.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T16:59:18Z — Preview 13 · graphical desktop upgrade awaiting Zorin confirmation

Existing desktop only. A clean installation, in-app update, physical Home checks, browser authentication and a downloaded backup comparison remain separate.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T16:44:53Z — Preview 13 · one device check on Home

Live desktop interaction and the corrected health result remain unverified. A service check does not establish browser sign-in, remote reachability or the integrity of a downloaded Filen backup. An offline Zorin image may lack python3-tk, libxcb-cursor0 and libxcb-xinerama0.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/65b1a0069676a52ce87a9de935316c17a3bae716) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T16:31:10Z — Preview 12 · corrected Pi health check

The corrected health report passed synthetic tests. Physical confirmation is pending. Browser login and the actual downloaded Filen sample comparison remain unverified. Preserve the card and sample.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/325b5b19e91c25d7ce095cb9f721dcb04f0a4252) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T15:23:18Z — Preview 11 · graphical desktop upgrade verified

Existing laptop upgrade only. The first file handoff showed the old package. Explicit local file selection exposed Preview 11. The exact confirmation interaction was not observed. No clean desktop, production in-app update, real browser sign-in or new end-to-end backup test was established. The prior sample comparison remains open.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/933071b9e2397f15fda824631c7d528c218fa195) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T14:55:39Z — Preview 11 · larger text, one setup guide and website access

The new browser button requires a verified connection and Pi support for forwarding to its password-protected website. Real browser login and remote reachability await qualification. The temporary link works on the current computer only. Raspberry Pi Imager, supported first boot and trusted identity are still required. Password prompts may repeat without an existing usable key. No key enrollment or password storage added. The prior USB sample comparison and device health check remain open. No in-place Pi update was built or applied.

The shortcut correction retained the prior acceptance assertion. After the first successful website run, a test-only path change triggered the dedicated trust check. A disposable directory with the required prefix passed that unit case again. Trust checks remained intact. Combined Qt suites logged style reinitialization warnings.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/933071b9e2397f15fda824631c7d528c218fa195) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T14:11:42Z — Preview 11 · guided setup and connection checks, first candidate

The OS still needs Raspberry Pi Imager and initial preparation. A missing card identity requires a trusted import. Password-only users may see repeated prompts. The saved-key check does not create or install keys. Automatic status requires opt-in, a key and an idle Manager. No automatic cable manipulation or external account actions. The website listens on Pi loopback. The summary offers local Manager file access and can display configured Tailscale website links after a device check. No direct LAN browser URL, end-to-end remote browser proof or guaranteed private website. New USB error details require the updated Pi helper. The prior physical sample comparison and health response remain unresolved. A fresh kit is not an in-place Pi upgrade.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/bbcf31d70ad39598fb2a942066e45851565ba2ec) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T13:35:32Z — Preview 10 · USB sample matched on phone, graphical verification blocked

Manager did not identify the specific failed prerequisite. A screenshot alone cannot establish the source of the displayed copy or verify every byte. Backup failure is also unconfirmed. This test covers one small file only. It does not qualify large files, recovery after interruption, other files, a private network route, a reboot or website login. The previously reported health URL mismatch is unresolved.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/8ffcbc28e75ac6c5a884d20cc6da9b44b9cfc4c5) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T13:17:10Z — Preview 10 · pairing, local installation and guided accounts verified

Diagnostics received HTTP 503 for the local administration check. The Manager probe requests /health, while the verified fresh1 package serves a file browser on that port and the commissioning check requests the root page. The incorrect path can cause a false alarm. Current root response remains unverified. Do not restart services based solely on this result. The backup service is installed during activation, so its absence does not establish whether the Filen client is ready. Account access and a running backup service do not establish successful delivery. Private route reachability, a physical USB round trip, comparison with a fresh download, website login and persistence still need separate checks.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/8ffcbc28e75ac6c5a884d20cc6da9b44b9cfc4c5) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T12:58:21Z — Preview 10 · offline preparation and safe eject confirmed

Offline preparation does not establish a successful Pi boot. The receipt showed boot and commissioning unverified and account setup pending. The actual preparation clicks and administrator prompt were not observed. No independent post-eject content read or live Pi check was performed. The previously saved device must not be assumed to be the new installation.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/8ffcbc28e75ac6c5a884d20cc6da9b44b9cfc4c5) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T12:54:54Z — Preview 10 · existing graphical readiness result confirmed

Readiness does not verify installation, native dependencies, boot, network, cloud or USB operation. The selection requires revalidation before writing. The user must set local credentials in the app. The previous physical observations are historical.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/8ffcbc28e75ac6c5a884d20cc6da9b44b9cfc4c5) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T12:51:34Z — Preview 10 · graphical upgrade and setup folder verified

The upgrade used an existing Zorin desktop. The previous review and new setup screens were observed, but the intervening confirmation clicks were not observed. The isolated UI test covers those controls. New setup is hard to find under previous installation review. Proposed only: show Set up a new Pi and Check an existing Pi on entry while keeping uncertain preparations locked. Clean installation, production updating, media preparation, first boot and account flows remain unqualified.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/8ffcbc28e75ac6c5a884d20cc6da9b44b9cfc4c5) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T12:41:57Z — Preview 10 · prepare another card after a completed setup

Preview 10 is a local candidate. The regular desktop upgrade and previous-record workflow still need approval and observation. A receipt cannot prove physical card identity after remount. Confirm separation and use the protected inspection. History stops at 128 records. The 20 declared dependencies had local package candidates. Three may need downloading on a clean guest. Clean desktop, production updater, actual media, Pi boot and account workflows remain unqualified. Ruff reported 52 findings against 42 earlier, with ten additional dictionary style hints. Bandit retained four prior findings.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/8ffcbc28e75ac6c5a884d20cc6da9b44b9cfc4c5) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T12:18:17Z — Preview 9 · graphical desktop upgrade verified

This was an existing desktop upgrade through Zorin Software. Clean installation, fresh runtime setup and production in-app updating remain unqualified. The cause of the earlier desktop session crash is unresolved. The installed launcher process was observed but automation did not expose the main Wayland window. Only the isolated graphical session verified folder selection. No SD write or native boot qualification.

[Installed source](https://github.com/rtariq2015/cloudstick-direct/commit/372feede98ef7255195f002eebcedfb088b2d798) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T11:24:05Z — Fresh installation qualification · read-only card preflight

The protected card inspection supports planning only. Preview 8 lacks the local setup folder action. Preview 9 still needs a graphical installation test, a full device-bound review, and separate permission before any card write. Clean Zorin acceptance requires the disposable guest, snapshot and isolated network. The production update case still needs a genuine published release pair.

[Candidate](https://github.com/rtariq2015/cloudstick-direct/commit/372feede98ef7255195f002eebcedfb088b2d798) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T04:01:43Z — Fresh installation qualification · Preview 9 local setup kit

The working Preview 8 installation cannot select the new local kit. A clean Zorin 18.2 guest still needs a snapshot, isolated internet, normal installer and runtime setup. The public updater still lacks a qualifying release chain. An unverified network listing cannot establish first-boot completion or device identity. A headless Pi without an existing trusted graphical session needs a safe shutdown path. No new card binding, protected inspection, preparation, Pi qualification, account session or USB-to-cloud verification has occurred.

[Candidate](https://github.com/rtariq2015/cloudstick-direct/commit/372feede98ef7255195f002eebcedfb088b2d798) · [Fixture](https://github.com/rtariq2015/cloudstick-direct/commit/7ff0806d12629a7be305afd2738face63fd6c864) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T03:43:12Z — Preview 8 · existing Zorin laptop upgrade verified

This manual upgrade used an existing runtime and local package. Clean guest installation, first-run setup and a public in-app update remain unqualified. Z18-Q2 case results are unchanged. Preview 7 is still the latest published release.

[Candidate source](https://github.com/rtariq2015/cloudstick-direct/commit/ed2f4637519a73d12457167fee74d7fa7c16a369) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T03:28:23Z — Z18-Q2 · Preview 8 desktop qualification preparation

Z18-Q2 has six passes (A01 and F01–F05), 21 unrun cases, three blocked public update cases and one inapplicable same-version test. Clean C0, C1 and C2 snapshots and native acceptance are outstanding. The offline guest needs isolated internet for OS dependencies and first-run components. U01–U03 require a genuine prior installed release and a newer public pair. The local development installation cannot stand in for a public release. Pi and Guardian qualification remain separate. The live image lacks python3-tk and libxcb-cursor0. Its removal list includes libxcb-xinerama0. Confirm graphical dependency resolution in the guest.

[Candidate](https://github.com/rtariq2015/cloudstick-direct/commit/ed2f4637519a73d12457167fee74d7fa7c16a369) · [Fixture correction](https://github.com/rtariq2015/cloudstick-direct/commit/cdd560b54f66490e95c4cbea47a6f7a1f54872a0) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T03:07:42Z — Existing Zorin laptop · repaired Manager installation verified

This local development build lacks a matching public update and guided card preparation package. Keep the separate amd64 qualification archive off the working installation. Z18-Q1 remains at one offline pass, 26 unrun and four blocked. Device helpers, Guardian, Filen and USB transfers still require separate qualification. [Reporting baseline](https://github.com/rtariq2015/cloudstick-direct/commit/9c092a3344d91d98cb1dfb22301613690414d1f4) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T01:47:28Z — Zorin desktop preparation · A01 and separate existing-laptop update

No clean Zorin installation or graphical first-run result. The development version does not satisfy the current public updater or paired card preparation contract. A genuine production update still requires a compatible release, a verified previous package and a newer version. Pi and Guardian qualification remain separate. [Reporting baseline](https://github.com/rtariq2015/cloudstick-direct/commit/a4b458ff7d21ceeff45a2ce02afe2e6ba9cc62ed) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T01:16:20Z — Audit b8f25df · Bounded SSH and Accounts deadlines (F7–F8)

Source and isolated fixtures only. Guardian development changes are excluded from the frozen inert Pi payload. A qualified new core and separately authorized installation are needed for live Wi-Fi changes. Desktop relaunch confirms process creation only. The combined read-only scans over 36 changed Python files reported 101 Ruff findings and 85 Bandit findings (69 low, 16 medium, zero high, zero scan errors). Medium findings concern temporary paths and execution of test fixture code. Scans are not clean. [Source 5db0393](https://github.com/rtariq2015/cloudstick-direct/commit/5db0393113e32873b88772804c247c972fc23903) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T01:11:49Z — Audit b8f25df · Wi-Fi, Guardian and Filen folders (F4–F6)

The revised Guardian needs a separately qualified Pi core and deployment before it can change a running device. Tests used synthetic nmcli responses. Candidate package build and Qt runtime checks remain separate. [Source 39471b7](https://github.com/rtariq2015/cloudstick-direct/commit/39471b72305d52c5d147c635c8a30fa3f4c8c52f) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T01:07:37Z — Audit b8f25df · Filen recovery, Automatic routing and desktop relaunch (F1–F3)

No desktop install or live service recovery tested. A dual-route password check can prompt again for the actual connection. Starting a replacement process does not verify that its window opened. [Source c9981eb](https://github.com/rtariq2015/cloudstick-direct/commit/c9981ebc9edbca799e462c88654ad05b1579cf26) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T00:39:10Z — Phase 5 · Supported settings and maintenance

The latest published release remains Preview 7. The draft is source-only. Existing profiles retain their account and destination. Backup uses the supported fixed continuous schedule. New cards use Imager for Wi-Fi. No qualified remote Wi-Fi switch, active Pi update or Windows build exists. Existing sites retain older labels. A successful sample check cannot certify other files. [Source ad8789a](https://github.com/rtariq2015/cloudstick-direct/commit/ad8789a938e828d38507fb48d6d5a6e1a52dc946) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T00:32:19Z — Phase 4 · First launch and guided setup

The desktop package targets Zorin OS 18 x86-64. Its first-run network download, native package installation, menu launch and hardware acceptance remain unverified. The basic runtime omits the optional terminal renderer. Windows packaging is unavailable. Raspberry Pi OS must already be on the card. [Source e927886](https://github.com/rtariq2015/cloudstick-direct/commit/e927886189855d60152273a1938a9a3dcc913e41) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T00:25:07Z — Phase 3 · Everyday files and backup checks

USB tests require choosing the correct FAT USB test drive. No hardware, cloud or scanner was used. Only the sample is verified. The native client supplies no reliable last scan, pending count or last upload here. Mount checks do not provide a snapshot. Cloud checks require matching Pi helpers and detached USB data. [Source 1ae370f](https://github.com/rtariq2015/cloudstick-direct/commit/1ae370f1d1206ce5ff4c46be37dbcef784eb1add) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T00:18:26Z — Phase 2 · Discovery and pairing

Discovery may query all local links and shows only matching main-link results. No publisher installation or hardware discovery was tested. Pairing needs independently trusted media or an administrator public key. The new export depends on an existing unique OS key at first boot. Previously prepared cards need the trusted import path. [Source 303d562](https://github.com/rtariq2015/cloudstick-direct/commit/303d5629180cc891b769b7521d4517b5f1f66f05) · [Draft #12](https://github.com/rtariq2015/cloudstick-direct/pull/12)

## 2026-12-13T00:09:20Z — Account setup boundaries

Matching Pi helper required. Legacy expired profiles without prior verified account binding stop safely. Folder choice is bounded to the configured destination or supported top-level names. Actual ARM login, MFA, upload, USB comparison and Tailscale access have not been qualified. [Source a6b02c7](https://github.com/rtariq2015/cloudstick-direct/commit/a6b02c7746d23d18de181d31a4161db2dae19c78) · [Account guide](GUI-INTEGRATION.md#manager-account-setup)

## 2026-12-12T21:29:45Z — Preview 7 enrollment qualification boundary

A new Pi requires an independently confirmed fingerprint. The Connect and save workflow requires a local address and accepts an optional distinct Tailscale address. The revised flow passed disposable SSH and Qt tests. Live qualification of this build is pending. [Preview 7 qualification](UI-STABILIZATION.md#preview-7-connect-and-save)

## 2026-12-12T20:21:55Z — Preview 5 Tailscale enrollment

Using a Tailscale discovery result can copy the same address into both fields. Put the Pi’s local address in the local field and its Tailscale address in the optional private field. The local correction fills only the private route and keeps validation feedback beside the button. The Qt form now saves and closes in one click after the independent identity check. These changes await release qualification.

## 2026-12-12T19:53:20Z — Discovery and touchscreen evidence

The local list can omit a Pi until its address enters the laptop’s neighbor cache. The existing Tailscale peer list and manual entry are available. Candidate discovery leaves SSH identity verification pending. Physical touchscreen testing also remains open. [Installed qualification](UI-STABILIZATION.md#installed-laptop-qualification)

## 2026-12-12T19:42:48.026267Z — Preview 5 qualification limits

Local discovery reads recent neighbors. A Pi absent from the neighbor cache may still be reachable by manual address entry. Active service-advertisement testing and physical touchscreen testing remain open. Fully graphical Filen sign-in, remote configuration changes, in-place Pi updates and rollback, and standalone desktop runtime packaging are separate work. [Scope and evidence](UI-STABILIZATION.md)

## 2026-12-12T18:32:49.460239Z — Preview 4 remaining qualification

A fully graphical Filen sign-in, remote settings changes, in-place Pi software update and rollback, and standalone Manager runtime packaging remain open. The available backup status cannot independently confirm a transfer. Fresh-card and account verification on actual hardware remain separate. [Release evidence](REFERENCE-OVERHAUL.md)

## 2026-12-12T17:59:20.389643Z — Remaining Preview 3 qualification

The laptop now runs the verified published Preview 3 build. Fresh Pi setup, live Filen account and backup checks, standalone runtime packaging and in-place Pi upgrades remain separate work.

## 2026-12-12T17:55:46.164680Z — Preview 3 qualification limits

Filen continues to use its protected native prompts. Normal backup status does not establish the cloud account, folder or destination transfer. Physical Preview 3 setup, standalone runtime packaging and in-place Pi updates remain open. The latest public release and the installed laptop build have separate identities. [Qualification](UX-REFINEMENT.md)

## 2026-12-12T17:02:13.761602Z — What remains after laptop installation

The new Manager preview is installed on the laptop. Live first-boot progress, the test-Pi account helper, standalone laptop runtime, graphical Filen sign-in and safe in-place Pi updates remain open.

## 2026-12-12T16:56:56.947904Z — Remaining GUI-first qualification

Live first-boot progress, real account workflows with the new helper and laptop deployment remain pending approval. Filen still requires its protected native authentication prompt. A standalone laptop runtime, supported remote settings changes and an independently qualified Pi update/recovery path remain open. Older cards without a status record can still use device diagnostics. A clean local installation receipt establishes local setup. Functional website access, USB and backup require separate observations. The earlier public Preview 2 and prior installed laptop build have their original evidence. [Current qualification](GUI-INTEGRATION.md)

## 2026-12-12T16:25:07.916348Z — GUI-first completion gaps

Filen remains on its protected native prompts. New graphical Tailscale and public website setup are local test candidates. Actual Pi runtime, fresh boot progress, desktop runtime packaging and existing-device upgrades remain unqualified. See [evidence and remaining work](GUI-INTEGRATION.md).

## 2026-12-12T15:29:37.403704Z — GUI-first limits

Native Filen password and MFA prompts still run inside Manager. Only the guarded website restart has a direct service control. Unknown storage and operation outcomes require review. The GUI-first source update has synthetic validation and needs separate live qualification.

## 2026-12-12T15:19:26.540755Z — Preview2 qualification limits

Coherent0.7.0-preview.2 published at5c75d28 with213verifiedfiles/47unchangedpayloads. Actual productionclient independently downloaded/verified bothpackages and6publicassetdigests matched. Comprehensive/delta reviews and bounded corrections recorded in [qualification](PRODUCT-QUALIFICATION.md). No current-head bot approval; no attestations/immutability or new hardware acceptance. Candidate7 and bothPis unchanged. Exact laptop-only administrator installation needs owner approval; no SD/Pi/account change included.

## 2026-12-12T15:15:38.089233Z — Actual GitHub download compatibility correction

Preview1 published with valid bytes but GitHub normalized its asset filename; actual production download correctly stopped. Preview2 uses a strictly bound normalized asset name while preserving canonical staged identity, checksums and original core pins.31product/GitHub tests+21subtests pass. Corrected final package/review/public download pending; no new installation. Prior recovery review passed at81f2e38.

## 2026-12-12T15:09:27.820041Z — Recovery review corrections

Comprehensive review found two P2 laptop update recovery defects. Exclusive per-attempt backup records and recovery operation exclusion now pass focused regressions; final rebuilt package/delta review is pending. Current33Files tests pass after bounded popup-lookup harness correction. No privileged/live change or publication yet.

## 2026-12-12T14:54:48.755040Z — Preview deployment boundaries

Current new UI/account/update source has not been installed or physically qualified. Existing Qt runtime is required and remembered after successful launch; fresh-laptop runtime deployment is not yet qualified. Explicit OS installer/administrator interaction remains. Historical queued-offline/mount-loss/power-loss/large-data and optional Files limitations remain. No unattended privileged updater or complete hardware acceptance is claimed.


## 2026-12-12T13:30:09.877831Z — Consolidation limits after B

Unified product compatibility/update integration remains C work: current SD core pin is still exact candidate3, while new account helpers need a qualified component deployment. The new interface is not installed. Public-origin recovery bypass identified by independent review is fixed in source (attempt1/2); no live qualification. Diagnostics deliberately leave cloud transfer, USB roundtrip and remote/browser checks not tested. Existing historical physical limitations remain.

## 2026-12-12T13:02:56.893237Z — Fluent product increment A

Increment A adds the shared Fluent design system, action-oriented Home, Advanced navigation and consistent existing pages. Existing actions/guards remain; unavailable update controls are identified honestly. Focused synthetic results:20Manager,33Files,62wizard,4Fluent and4actual sandboxed Qt account tests passed; the same4Fluent tests passed at150% scaling. One early visual review QUALIFIED with4essential findings, corrected and coordinator-verified; final fixed source review QUALIFIED with no material finding on21pins. Non-clean scans:Ruff15vs14baseline, Bandit3both. Local internal validation package0.7.0~alpha1 verified204files/47unchangedpayloads; not installed/released. Actual corrected Light/Dark captures are in docs/screenshots/fluent-preview. These are synthetic UI evidence, not physical acceptance. Last verified publication9298ba66bd78ad38f7c8b7ebdfd97a6ab6a4b630; PR12 draft; fresh-head CI/CodeRabbit follow in metadata; Pullfrog not invoked.

Next: Continue already-authorized B account/summary work, then C coherent release/update experience. No Pi, account, SD or privileged deployment is performed by A. Remaining deferred Files dialog/history/physical limitations are preserved.

## 2026-12-12T12:11:20.147691Z — Candidate7 laptop update installed and verified

Owner-approved laptop-only Candidate7 update completed with dpkg exit0. All164 installed file hashes, root ownership and modes matched the verified package; private test-device settings backup and preservation passed. The installed Manager reopened and its new resume-after-boot entry was observed. Original working CloudStick and test Pi were not contacted or changed. Published application source630bbe5f25533ddb08fbdfb6f84d27dedb39cc66; PR12 remains draft; current source head has zero check runs/status contexts/current-head reviews, combined status pending, only a historical CodeRabbit draft skip. Pullfrog not invoked. No Release or merge.

Next: Use the installed Manager for the existing test Pi; do not reprepare its SD card or repeat completed sign-in. Remaining GUI Tailscale/Funnel, cloud-folder creation and final diagnostic summary require further scoped work; no new live operation is approved by this installation.

## 2026-12-12T12:03:06.670873Z — Candidate7 usability update reviewed and package-verified

Candidate7 simplifies the existing wizard into five SD stages, adds resume-after-boot navigation, explains separate passwords and guides the existing laptop Filen actions while preserving target/authentication and explicit consents. No backend privilege or storage guard changed. Local62 wizard tests and four actual sandboxed Qt synthetic-transport tests passed; fixed independent static review PASS on all six source/test pins. Exact164-file package and47 original payloads verified. Candidate7 is379420bytes, SHA-256 91105ad0a9f81827bdc406974d965fbb8f616df3a256912a272fb55da4809dcd. Built locally only: not installed or published as a Release. Last verified publication8bfa41a8feccd52860644384f2d5a2d9853a1873; PR12 draft; fresh-head CI/CodeRabbit not yet observed; Pullfrog not invoked.

Remaining: laptop administrator approval for installation; graphical Tailscale/Funnel setup, automatic cloud-folder creation and final diagnostic summary are still pending. No new Pi actions, full hardware acceptance or background auto-update is claimed. Prior queued-offline/mount-loss/power-loss/large-data limits remain. Original working CloudStick untouched.

## 2026-12-12T11:48:00.681996Z — Reboot backup download integrity passed

Both fresh synthetic backup files uploaded after the tested reboot and after Wi-Fi restoration independently download with the original 58 bytes and exact SHA-256. Bounded backup qualification is complete for these cases. Reconnection file was created after restoration: offline queued-file recovery, live mount-loss, power loss and large-data behavior remain unqualified. Original working CloudStick untouched. The reboot-file download matches SHA-256 e45fb66444ced01db0617ed2c4bbd0c06516e38b1ebc4872f8b8a3310b2a4112. Candidate6 product code unchanged; no new release. Last verified publication: 8099c824072278a8cce5bd59b88a83d4cff024c8.

Next: Consolidate actual installation lessons into essential Manager/SD-installer usability improvements within approved scope; prioritize clear progress, account setup, folder selection, plain-English errors and final verified summary. Preserve existing security and explicit live-action approvals. No further duplicate backup tests are needed for the completed cases.

## 2026-12-12T11:46:04.447924Z — Post-reconnection cloud download integrity passed

The owner-designated independent Filen download of CloudStick-Offline-Test.txt matches the original synthetic file: 58 bytes, SHA-256 e45fb66444ced01db0617ed2c4bbd0c06516e38b1ebc4872f8b8a3310b2a4112. Fresh upload after Wi-Fi restoration and downloaded byte integrity are verified. This file was created after reconnection; offline queued-file recovery remains unqualified. No Pi changes or service restart were performed. Candidate6 product code is unchanged; no new release. Last verified publication: 87ff268b458bf677b774fe02ff9ac965f19477c0.

Next: Download CloudStick-Reboot-Test.txt from the dedicated Filen qualification folder and identify the saved file for independent checksum comparison. Reconnection-file integrity passed; reboot-file download integrity remains pending.

## 2026-12-12T11:40:35.738012Z — Actual fresh upload after Wi-Fi restoration observed

After owner-reported manual Wi-Fi off/on and restored reachability, the exact known16GiB gadget was reidentified; one new58byte synthetic fixture was exclusively created, readback hash passed and normal safe unmount verified. Independent authenticated cloud listing now shows CloudStick-Offline-Test.txt at58bytes in the dedicated folder. Despite the filename, it was created after reconnection: this demonstrates a fresh upload after the temporary interruption, not an offline-queued-file test. No manual backup-service restart or new authentication was used. Optional post-reconnection SSH status returned255 with no measurements; no retry or resource conclusion. Downloaded checksums for fresh reboot/reconnect files remain pending; original-file roundtrip SHA PASS is separate. Original working CloudStick untouched.

Next: Owner downloads CloudStick-Reboot-Test.txt and CloudStick-Offline-Test.txt from dedicated cloud qualification folder and identifies saved files; coordinator compares58bytes and retained expectedSHA. Automatic browser download methods remain exhausted. Do not claim offline queue, arbitrary outage, mountloss, powerloss or large-data qualification. Last verified publicationa0559156f3fb66431f4a0ebf56671af41f51abb6; no new Candidate6 source/tests or release, no general recovery guarantee.

## 2026-12-12T11:31:12.328215Z — Owner Wi-Fi cycle complete; fresh transfer pending

Owner reports completion of the instructed30second testPi Wi-Fi off/on cycle with working OTG controls retained. One fixed-target reachability probe received a reply after restoration. Exact outage duration and kernel transition were not instrumented; owner observation and reachability are separate evidence classes. No coordinator Wi-Fi/service commands or additional reboot performed. Fresh post-reconnection upload is still pending, so backup recovery is not yet accepted. The laptop does not currently see the known test volume while owner OTG adapter remains attached. Original working CloudStick untouched.

Next: After Wi-Fi restoration, owner replaces only testPi keyboard/mouse OTG adapter with laptop data cable, retains separate power and Wi-Fi, and reports CLOUDSTICK visible. Then reidentify exact known gadget and execute one unchanged guarded58byte synthetic fixture write/safe unmount; verify new cloud appearance and independent downloaded checksum. This tests fresh transfer after reconnection, not offline queued-file recovery. Last verified publication0b44d268a547374844e4bb4a12fc1495c887b420; unchanged Candidate6 implementation/tests, no new release or general outage-recovery acceptance.

## 2026-12-12T11:25:15.755255Z — Owner input test passed after boot with OTG adapter

Owner reports the testPi returned after the approved normal restart with OTG keyboard/mouse attached, and both controls now work. This is actual owner physical input-use evidence for one boot-with-adapter case. No USB driver program, boot configuration or USB-mode change was installed; normal restart only. Earlier no-HID hotplug observation remains historical and unexplained; automatic adapter switching without reboot is not qualified. No fresh postboot HID enumeration or backup-health collection from this restart has occurred. Original working CloudStick untouched.

Next: Use the now-working testPi desktop for the already authorized manual Wi-Fi off/on qualification only when owner stays present and can restore it. USB source-write stage requires laptop data cable, so resolve the physical sequence before any interruption; do not assume keyboard can remain wired while data cable occupies the same port. Fresh reboot-cloud-file checksum still pending owner Save. Last verified publication3035fcaf74e0dfd4079ed3d9d278d9d013157755; Candidate6 source/tests unchanged, no new release or general hotplug acceptance.

## 2026-12-12T11:23:53.745043Z — Approved OTG-attached restart requested

Owner explicitly approved one normal testPi restart with OTG keyboard/mouse adapter attached. Exact completed-install/one-use startup unit/four bootstrap/package and active native-backup guards passed; reboot was requested and SSH ended255. Reboot completion remains unconfirmed until owner return observation and changed boot ID. No boot/driver/USB-mode/configuration change or repeat reboot. Prior adapter-attached snapshot detected zero USB HID; no repair or role-switch success claimed.

Next: Owner confirms testPi desktop/login returned and whether keyboard/mouse respond; then one bounded unprivileged postboot role/HID and backup check. Keep OTG adapter/separate power attached. Do not repeat restart if outcome uncertain. Last verified publication157bb117e15fe1e7fffaf1bfb6c4913c0d2bc273; original working CloudStick untouched, Candidate6 product code unchanged, no new release or input-device acceptance.

## 2026-12-12T11:21:37.712368Z — Adapter-attached USB HID not detected

Actual second unprivileged observation after owner reported OTG keyboard/mouse adapter connected returned0: live DT mode otg, controller function mass storage/state configured, one enumerated USB device and zero USB HID interfaces/drivers. No USB keyboard/mouse detection is established. Native Filen backup remains active/running/enabled, restart count1; this is service metadata only. Adapter wiring/power and actual role transition cause remain unproven; configured controller state alone does not prove a laptop is still attached. No USB-mode, module, boot, network or service change performed. Both read-only observations retained; no automatic hotplug qualification or repair claimed.

Next: Obtain a photo or clear physical wiring description of testPi data port, OTG adapter, hub and keyboard/mouse connections; do not expose credentials or change USB drivers/configuration. Connection-interruption test stays paused. Fresh postboot cloud download still needs owner Save for independent checksum. Last verified publication4947c6007ff816c7d2bc61f6e389afce8e4fd477; Candidate6 product code/testing unchanged, no new release, USB repair or general hardware acceptance.

## 2026-12-12T04:02:03.968586Z — Live OTG configuration measured; safe physical swap ready

Actual unprivileged testPi observation with owner-confirmed laptop data cable reports live device-tree USB mode otg, mass-storage controller configured and zero USB HID interfaces. Native Filen backup remains active/running/enabled with restart count1. This shows the live configuration is dual-role, not an explicitly peripheral-only device-tree setting; it does not prove successful keyboard/mouse hotplug. Owner clarified controls failed after replacing laptop cable with OTG keyboard/mouse adapter, so simultaneous-use guidance alone did not diagnose that case. Exact known16GiB gadget was normally unmounted and verified unmounted on laptop before a physical cable swap. No Pi USB-mode, network, service or boot configuration changed. Adapter-attached observation remains pending.

Next: Owner may disconnect only the safely unmounted laptop data cable and attach keyboard/mouse OTG adapter to testPi USB data port, retaining separate power and Wi-Fi. Then one unprivileged adapter-attached role/HID observation; no reboot or software role switch. Cloud reboot-file download checksum and connection-interruption qualification remain pending separately. Last verified publicationc884e0f4ec0b8b81b1ce1a6b3f159e4c073743c0; no new product source or release, no general USB-mode-switch acceptance.

## 2026-12-12T03:41:31.983456Z — Download Save boundary and USB-role guidance

Fresh postboot cloud file remains visible but automatic download has not produced a saved file: ordinary download hit save-picker handling, purpose-built browser download returned not-started. Two automated browser methods consumed; no checksum result for the new reboot fixture. Existing original-file round-trip checksum PASS remains separate. Official RaspberryPi guidance explains that a Zero2W USB data port in device/gadget mode cannot also host USB peripherals; this is consistent with owner-reported Pi-control loss, but exact peripheral wiring/type is uninspected. No USB-mode, account, backup or network changes. Interruption remains blocked by unavailable physical controls; owner manual Save is needed for the remaining independent reboot-file checksum. [Official RaspberryPi guidance](https://www.raspberrypi.com/news/usb-gadget-mode-in-raspberry-pi-os-ssh-over-usb/) supports the hardware-role explanation. Last verified publication18149ddecdbe929f2fba64a484c7f57576b7abd0; no new product source, release or hardware acceptance.

## 2026-12-12T03:31:02.564354Z — Interruption paused: physical controls unavailable

The manual interruption test is paused: owner reports unavailable mouse/keyboard control while test USB is connected, so physical Wi-Fi restoration readiness is not established. Exact affected controls remain to be clarified; no hardware-role defect is diagnosed. One bounded fixed-target reachability probe received a reply; that is not backup or host-identity verification. No Wi-Fi interruption, offline fixture write, temporary privileged service or superseded automated procedure executed. Prior measured reboot autostart and fresh postboot cloud upload remain valid dated observations; fresh cloud-download checksum remains pending. Original working CloudStick untouched.

Next: Clarify whether Pi controls, laptop controls or both are unavailable. Leave network unchanged until recovery is available; no third review or automated-disconnect revival. Independently finish fresh postboot cloud-download checksum if laptop controls work. Last verified publication323b40fc7cc1bb520e0e2ef63b47503e512d172d; unchanged Candidate6 implementation/testing, no new release or full hardware acceptance.

## 2026-12-12T03:25:31.072935Z — Fresh postboot upload seen; manual interruption ready

Actual known16GiB test gadget was reidentified before exclusive58byte CloudStick-Reboot-Test.txt write/readback and normal safe unmount. The exact new object was independently observed in the dedicated cloud folder after reboot without forced client restart/rescan; downloaded checksum pending. Automated NetworkManager interruption proposal was BLOCK and wholly unexecuted. Final static manual-procedure review was QUALIFIED; its two prescribed corrections (all subprocess timeouts and unoptimized isolated Python) were applied/repinned and locally verified, with no third review/new-revision PASS claimed. Ready for owner physical testPi Wi-Fi off/on and one exact no-clobber offline fixture write with failure cleanup. No network interruption, temporary privileged service or original-device action occurred.

Next: At physical testPi, turn Wi-Fi off using desktop network control; do not forget/delete the saved network. Keep separate power and test USB data connected, stay present and report Wi-Fi off. Owner may restore Wi-Fi at any point. Coordinator then makes one exact58byte synthetic offline fixture, safely unmounts, checks cloud absence and immediately requests Wi-Fi restoration before later cloud/download verification. Last verified publication93618eef27ff4b811c80695a0f188340ac34f740; unchanged Candidate6 code/tests, no new release or full hardware acceptance.

## 2026-12-12T03:07:29.911708Z — Reboot autostart measured; fresh transfers pending

Actual postboot read-only collection confirms changed boot ID, native Filen service active/running and enabled, unchanged backup-unit SHA256, read-only vfat source, website challenge401/maintenance200 and intact original synthetic file. Service NRestarts=1 was observed after boot; cause is unknown and no crash-free startup claim is made. This verifies automatic service startup/preserved settings, not fresh postboot upload or connectivity recovery. Next: two bounded fresh synthetic file transfers using actual test USB interface and protected temporary network checkpoint. No interruption, new source writes or original-device action yet. Last verified publication3d7dbef32457f9e64fce38bc3696a07825d240aa; unchanged Candidate6 implementation/tests/review, no new release or full hardware acceptance.

## 2026-12-12T02:55:30.101005Z — Actual Filen cloud-download integrity passed

Actual owner-designated Filen cloud download is58bytes and matches retained source SHA256 e45fb66444ced01db0617ed2c4bbd0c06516e38b1ebc4872f8b8a3310b2a4112. Combined with independent cloud-folder/file observation and owner native service/autostart markers, this verifies one synthetic USB-source-to-Filen-to-independent-download round trip. Native sign-in and activation were completed from laptop Manager, with passwords entered privately. No website dependency is required by the existing backup service, but independent live website-stop testing was not performed. Reboot persistence after activation, connectivity interruption/recovery, recurring file changes, larger datasets and resource qualification remain unverified. Original working CloudStick untouched. Last verified publicationac7cfa5426c3542ba738e86ef8b2402a7fa08301; Candidate6 source/package and scoped tests/review unchanged, no new release, main merge or full hardware acceptance. Essential UX findings retained: repeated password/session handoffs and exact lowercase consent traceback; no source corrections performed during this verification.

## 2026-12-12T02:50:28.685547Z — Native backup active; real cloud upload observed

Owner supplied exact native output reports backup service active and automatic startup enabled after lowercase consent. Independent authenticated cloud browser observation found qualification/CloudStick-Test.txt (58bytes) under the newly created separate test folder. This establishes actual upload visibility, not byte integrity or interruption/reboot recovery. One cloud-download action was blocked by Orca intercepting Filen save picker; no checksum collected. Owner independent download with unique local filename is the remaining integrity check. No service replay, original-device action or other cloud-folder modification. Last verified publication09f48524242f84b51968c91225ea8220fb0fc34a; retained failed uppercase attempt and scoped Candidate6 source review/tests unchanged. No new release or full hardware acceptance.

## 2026-12-12T02:34:20.332215Z — Native activation consent rejected before changes

Owner supplied exact native activation output confirms expected test source/destination and rejection of uppercase YES where lowercase yes is required. Source order shows rejection before service file creation and enable/start; this attempt did not enable backup. Native Filen sign-in remains completed. One exact activation retry with lowercase consent is prepared for owner approval, retaining prior invocation and all guards. No authentication replay, guard change, reboot or original-device action. Cloud transfer/integrity remain unverified. Last verified publication0018614c472671c6064e7325cb1e7e3dba87bf88; existing code/tests/review unchanged. Usability issue: exact lowercase consent produces a confusing traceback; defer source correction until hardware qualification.

## 2026-12-12T02:26:28.941195Z — Empty test cloud folder created; activation pending

Owner authorized creation of a separate test cloud folder and backup activation. Existing authenticated Filen browser account matched the native sign-in account; the exact new test folder was created once and opened with Nothing here yet. Manager Enable Filen backup consent accepted for enrolled test Pi; fixed native activation session opened. Owner must privately enter Pi password and confirm only the approved test destination at native prompt. Activation outcome and cloud transfer remain unverified; no other cloud folder or original working device modified. Last verified publication7e9fa90446a56595753652766a5680e5ea3ba553; prior scoped tests/review unchanged, no new release or full hardware acceptance.

## 2026-12-12T02:21:48.582355Z — Native Filen sign-in passed; backup disabled

Owner supplied final native output reports PASS: Native authentication completed. Native keyring unavailable; owner consented to private on-disk login files and export completed. These files contain sensitive reusable account access, not password hashes; no credentials or raw output published. Backup remains disabled and no file upload authorized by sign-in. Confirm intended account and separate empty approved test cloud folder before the retained single activation, then independently verify the cloud test-file download. No login replay or original-device action. Last verified publication612d8164e1bbf60e8fd1c5c18d8db6587e258662; existing Candidate6 source/testing/review unchanged, no new release or complete hardware acceptance.

## 2026-12-12T02:19:13.232093Z — Postboot safety passed; laptop Filen sign-in open

Actual approved postboot read-only reconnection succeeded. Changed boot ID confirmed; USB controller reports not attached with no configfs bindings, vfat source is read-only, local website challenge401 and maintenance200 returned, Candidate6 remains installed, and the58byte synthetic file matches. These are dated narrow observations, not full hardware acceptance. One conditional fixed native Filen sign-in session is now open in laptop Manager; credentials/account success and cloud transfer remain unverified. No backup activation or second reboot. Original working device untouched. Last verified publication3e02971b969e0f3b7ad6402dc55635c19ea6bc37; prior scoped implementation review/tests unchanged. No fresh bot approval or release publication.

## 2026-12-12T02:14:43.998989Z — Postboot connection closed before measurement

The one approved postboot read-only SSH connection closed with return255 before any measurement JSON returned. Cause is unknown; no password-error diagnosis or remote postcheck success claimed. Prior guarded reboot command completed0 and owner reported desktop returned, but changed boot ID, USB state, website and file integrity remain unmeasured. No second reboot or Filen retry. Exact unchanged read-only reconnection R4 is prepared for owner approval; prior counters retained. Last verified publicationf1f01a1af56588d6fd91aecc35079a5d30b314fc; prior implementation/tests/review unchanged. Original working device untouched.

## 2026-12-12T02:10:25.350443Z — Guarded restart command completed; postboot pending

Owner approved exact R3 restart. One guarded test-Pi preflight passed: effective one-use startup unit and four bootstrap hashes, completed checkpoint/commissioning state, retained one-use claim and absence of native Filen operation verified. The normal reboot command returned0 and SSH closed. This proves the guarded command completed, not successful postboot functionality. Await owner confirmation of desktop/login return before the single read-only postcheck. No Filen retry, backup activation, second reboot or original-device action. Last verified publication820df69df1f0e38e487194c882cb9861f2deed40; prior Candidate6 tests/review unchanged, no fresh bot or full hardware acceptance.

## 2026-12-12T02:05:39.653357Z — Exact recovery check corrected; restart approval pending

Owner approved the exact review-prescribed local recovery-check correction. Expected FIRSTBOOT_CLAIMED permission changed from0600 to0400, matching the existing bootstrap; all other preflight bytes and postcheck hash remain unchanged. Syntax and exact one-line delta verified without execution/import. No installed Pi file or safeguard changed, reboot or Filen retry occurred. R2 review was BLOCK for that single mismatch; no third review or R3 independent PASS claimed. Exact R3 one-reboot proposal is ready for separate owner approval.

Next: Approve CS-TEST-PI-USB-STATE-REBOOT-R3: one guarded normal restart of enrolled fresh test Pi only, one owner-confirmed postboot read-only check and one conditional native Filen sign-in from laptop if every guard passes. No backup activation, second reboot, automatic retry, reset, original-device or configuration change. Keep separate power, USB data absent, console/recovery access available and no active transfers. Normal reboot restarts enabled services/network/gadget driver; preserve all installation records and settings. Last verified publication958b4b7d8af14404654f5d84bbbe7e570cc0127b; existing Candidate6 package/source and prior tests unchanged. No new CI/bot or hardware acceptance.

## 2026-12-12T02:01:35.827450Z — USB-state discrepancy confirmed; recovery blocked

Owner reports USB data cable was already absent. One actual unprivileged test-Pi read-only collection reports UDC configured and a read-only vfat view; the laptop exact prior synthetic test-volume lookup is absent. Cause remains unproven. No reboot, controller/service change or new Filen authentication occurred. Second bounded recovery review blocked the proposed preflight because it expects a 0600 claim while the verified bootstrap creates 0400. Review limit reached; reassess the exact minimal correction before protected execution. Candidate6 remains installed and its earlier scoped review/testing is unchanged. Original working CloudStick remains untouched. Reporting-only update; no repeated application tests, fresh bot approval or hardware acceptance claimed. Last verified published commit c7222d7043a00a62fb057ae41f3a2c38822578e6; existing development branch/PR12 retained.

## 2026-12-12T01:45:56.995522Z — Native Filen sign-in stopped at USB detachment guard

First fixed laptop SSH sign-in reached root preconditions, then stopped with USB controller not confirmed detached before native account authentication/export. Physical cable state is not independently observed. No login/upload, source/configuration change, guard bypass or automatic retry from this attempt. Next is owner safe-eject/disconnect of USB data while retaining separate power and one explicitly approved new attempt; if already unplugged, diagnose read-only first. Retain the consumed attempt. Essential usability observations: generic password shell blocks guided sign-in until cleaned up; expected USB precondition failure displays a confusing traceback. Neither is a reason to bypass safety or reopen unrelated accepted milestones. Candidate6 package verification/review remain unchanged; original device untouched.


## 2026-12-12T00:49:07.187338Z — Candidate6 test-Pi package update verified

One approved377628byte Manager upload completed with remote SHA256 readback. Owner authenticated the exact guarded update; fresh target identity and Candidate3 rollback/Candidate6 hashes passed before sudo. The bound native update/readback script exited0 after enforcing installedCandidate6 and all164 file hashes/rootownership/modes. Final terminal history is unavailable; no final stdout quotation or extra verification connection is claimed. Laptop Candidate6 remains independently verified. Running CloudStick service configuration was not changed; no Filen sign-in/upload, public Funnel or original-device action occurred. Next: native Filen prompts inside Manager with USB data disconnected, then separate confirmed synthetic backup/cloud integrity. Implementation baseline abbe80efa28d00b072f84edacca07d268d8a32ae; prior tests/review retained.


## 2026-12-11T22:46:55.160302Z — Actual laptop Candidate6 update verified

Owner approved the reviewed update. Laptop package database reports Candidate6 installed; independent readback matches all164 package files, root ownership and modes. Installed Manager is open with the existing isolated test registry and Filen buttons. HOME and original-device registry unchanged. Terminal screen history was unavailable after exit, so no exit-code claim is made. Test-Pi update and Filen account/upload remain pending manual registered password authentication. Original working device untouched; no new service, networking, USB/image or cloud changes. Source baseline abbe80efa28d00b072f84edacca07d268d8a32ae; existing tests/review retained, no application edits or duplicate tests.


## 2026-12-11T22:22:36.217855Z — Laptop-guided Filen candidate after official-tool research

Candidate6 locally adds **Connect Filen** and **Enable Filen backup** using the existing Manager terminal and installed native client. Users answer private account prompts without typing Linux commands. The fixed SSH-only operations retain root/trust/checkpoint/detachment/readonly-source and credential/service preservation guards; default physical-console/core paths remain. Tailscale browser authorization belongs on the laptop; no Pi browser, SDK, new runtime or server is required. A dedicated graphical credential form is not implemented.

Final64 focused cases plus34subtests and two actual synthetic WebEngine consent-dialog tests passed; installation QML23passed. Broader Qt run21passed/1existing offscreen clipboard assertion failed; browser cache unavailable. Initial sizing and trust-fixture corrections each1/2 are retained in evidence. Final fixed independent review PASS within exact pinned source scope; Candidate6 is built/verified locally, not installed or released. Filen/cloud/remote website/reboot/interruption/resources remain unqualified; original working system untouched. See [current evidence](SD-CARD-INSTALLATION.json).


## 2026-12-11T21:35:38.083036Z — Synthetic website download checksum passed

The owner-designated58byte website download matches the independently prepared
SHA256 after the actual USB write/readback and safe unmount. One synthetic
USB-to-website-download round trip passed; explicit search interaction, bulk,
concurrent-write and recovery behavior are not inferred. Next is approval for
existing protected Filen authentication/new backup service to the separate empty
test cloud folder, followed by independent cloud-copy integrity verification.

## 2026-12-11T21:07:00.600042Z — Website login, Tailscale and USB write/readback passed

Owner verified website401/200login and reported the page/overview visible. The
approved test-node Tailscale sign-in succeeded; one discovery probe and one normal
ICMP packet passed on the same LAN. The actual16GiB USB gadget accepted one58byte
synthetic file with exact readback hash and verified safe unmount. A coordinator
test-procedure location error was corrected1/2 by moving that same file into the
existing qualification folder, no source change or additional file. Website search/
download integrity and Filen/cloud/remote-site/reboot/interruption/resources remain
pending. Optional timers remain intentionally off; original device unchanged.

## 2026-12-11T20:33:49.557287Z — Owner physical first-boot service outcome observed

Two owner-supplied console photos show the prepared test Pi one-use setup
service finished with process exit0/SUCCESS and inactive(dead) afterward.
Maintenance account creation is visible. This is an owner physical observation,
not a fresh remote collection or complete installation/functionality acceptance.
Protected commission receipt remains uninspected; website/authentication, USB,
Filen/Tailscale/account/cloud, reboot persistence and resource qualification remain.
Next: one read-only Pi-local website challenge check; no installer replay/restart.

## 2026-12-11T20:09:02.999069Z — Actual test SD preparation, read-back and safe eject passed

The approved Candidate5 helper prepared the actual test card once through Qt
Manager using SHA256-verified Candidate3 and owner-entered local credentials.
Protected read-only verification confirmed package/four bootstrap files/unit/link,
bound plan/receipt/journals and exact boot backup/delta. All157 Candidate3 files,
OS/account/package/mount-reference hashes and partition identities stayed unchanged.
Both partitions are independently verified unmounted; the card is safe to remove.
The reader remains powered. Owner physical reinsertion and power-on are next;
no native installation, hardware/USB/website or account/cloud success is established.
Original working card excluded; no erase/repartition or automatic retry. Earlier
failed/blocked evidence and non-green regression history remain. Independent supplied-evidence/report accuracy and public privacy review PASS scoped;
review-state placeholders synchronized after completion.

## 2026-12-11T19:58:15.503695Z — Actual updated-helper installation and SD readiness passed

Candidate5 is installed and all164files match reviewed package hashes/modes/owners.
Manager verified Candidate3 and the selected test-card check now reports PASS for
mounted OS/accounts. Physical hardware remains unverified. Approved test preferences
are set; private website credential entry is pending. No card writes, safe ejection,
native boot or account/cloud success. Earlier blocked/authentication results remain
historical evidence; existing R2 preparation scope is approved.

## 2026-12-11T19:29:05.157344Z — Approved upgrade stopped at local authentication

Owner approved Candidate5 and the unchanged test-card preparation scope. The
single pkexec upgrade exited143; owner reports no authentication window appeared.
No installer remains running, and all164 installed files still match Candidate4.
Card writes remain0. One normal visible-terminal sudo/dpkg attempt is proposed
for explicit authorization; no automatic retry, guard bypass or new card scope.

## 2026-12-11T19:09:03.840658Z — Actual inspection found official-keyring compatibility defect

The actual graphical card check stopped before writes. The existing PiOS sources
reference official `.pgp` archive keyrings; Candidate4 admitted only `.gpg` names.
A narrow Candidate5 correction retains the exact source/key allowlist, guarded file
reads, keyring hashes and authenticated-only APT. Targeted51cases:50pass1root/Piskip;
package4pass; actual inert package164files47payloads verified. Updated source passes
the actual card package-source component read-only check, not full preparation.
Independent code/security and correction review ACCEPTED scoped at cb5f456.
No card writes, native boot, Pi connection or cloud
action. Original Candidate4 helper installation authority is consumed; changed helper
and bootstrap require one concrete successor approval.

## 2026-12-11T19:00:58.106582+00:00 — Approved helper installed; card preparation awaiting local input

The owner approved the exact reviewed test-card preparation package. The laptop
helper installed successfully and all 164 installed files matched the reviewed
Candidate4 package. The selected test-card identity and original boot hash matched;
all 157 Candidate3 files remained unchanged. No card writes or safe ejection have
occurred. The updated Manager is open; local release selection and private website
credential entry are necessary before the approved staging can proceed. No Pi
connection, native boot or account/cloud operation occurred.

## 2026-12-11T18:45:10.035778Z — Native Pi staging candidate4 published

Manager now stages the unchanged verified candidate3 package, preferences and an
admitted one-use startup runtime. The Pi performs native setup using existing
provisioning/checkpoints/postconditions. Existing OS initialization, network/accounts
and exact inert candidate3 remain preserved during staging. No custom archive
repair, laptop image allocation or application overlay.

Reviewed source `4b3069decda3dd3728cade14d33187963bd0f9e6`: code/security and
installation-correctness confirmation PASS scoped. Final targeted 61 cases: 60 pass
and 1 root/Pi skip; Qt 60 pass;12 synthetic screenshots independently passed visual/privacy.
Actual 376024-byte helper verified 164 files and 47 original payloads. All three public
[release assets](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.6.0%2Bcandidate4)
were independently downloaded and matched. Earlier grouped regression 1137 cases:
1129 pass, 3 fail/error, 5 skip remains non-green with explicit fixture/Files limitations;
no duplicate broad suite or clean-scan claim. [Evidence and limits](SD-CARD-INSTALLATION.json).

Next: one exact test-card/admin approval, actual GUI staging/eject, owner physical
boot, then real functionality and separately approved account/cloud qualification.
No actual helper install/card write/Pi boot/cloud operation occurred. Original
working card remains excluded. [Graphical walkthrough](SD-CARD-INSTALLATION.md).

## 2026-12-11T17:25:58.155415Z — Offline SD prototype remains unaccepted

The owner approved local SD-workflow development. The Qt flow has 50 passing focused
synthetic tests. Backend qualification remains non-green: 55 cases, 49 passes,
5 archive errors and 1 root-only skip. Ordinary GNU long-filename package records
are rejected; the issue has exhausted 2/2 corrections. One additional bounded
correction requires owner approval; no guard bypass or counter reset.

Independent static security review verified 17 source and 4 report pins and found
five P1 blockers: staged artifact naming, trust validation before elevated imports,
dpkg hook admission, existing Tailscale state preservation and image filesystem
identity. Source is not accepted. Privacy review viewed all 20 synthetic images
and passed scoped; one misleading review-state capture and an embedded manifest
digest qualification remain. No actual media/root/Pi/cloud effect or accepted SD
package. Candidate3 remains the published download. The prototype also rejects
the test card's known inert installer path; no overwrite exception is implemented.
[Current scope and limits](SD-CARD-INSTALLATION.md).

## 2026-12-11T16:19:25.984433Z — Owner requested direct offline SD installation

Prepare/configure the Pi OS test card from Linux Manager, not merely copy an
installer. A bounded19-file static assessment identified reusable components and
a necessary new selected-card administrator writer/completion permission model.
Concrete local-development approval is pending; no implementation, media access,
privileged installation, Pi connection or new dependency. Do not repeat the old
boot command. [Proposed scope](SD-CARD-INSTALLATION.md).

## 2026-12-11T16:06:00.444033Z — Protected boot preparation stopped

Owner boot preparation stopped at `REVIEW_REQUIRED`; a second attempt stopped at
the earlier safety confirmation. Both precede boot writes. No reboot or core setup
accepted. Stop retries; diagnose a narrow read-only existing boot-setting excerpt.
The omitted earlier prompt is a guidance issue; no guard bypass or source fix.
[Evidence](FRESH-INSTALL-QUALIFICATION.json).

## 2026-12-11T15:59:01.733967Z — Physical fresh-card installer bootstrap observed

Owner terminal output reports both candidate3 checksum entries OK. A physical tty3
photo shows the inert installer package unpacked and set up. This qualifies package
bootstrap only, not CloudStick core, USB storage, services or cloud backup. The
previous private copy-helper receipt/cleanup limitations remain retained. Next is
the already-approved protected USB boot backup/configuration and one manual reboot,
then one bounded readiness check. No optional development or original-card action.
[Evidence](FRESH-INSTALL-QUALIFICATION.json).

## 2026-12-11T15:44:20.848133Z — Approved fresh bootstrap; copy outcome uncertain

Owner approved the exact fresh test-card bootstrap scope. One existing-backend SFTP
copy helper stopped while recording cleanup: its group check ran after the SSH
leader had been reaped. Transfer events were not persisted, so copied-file outcome
and complete cleanup are unverified. No retry/reconnect, root/boot/core installation,
service activation or account/cloud operation was issued by the coordinator.
This establishes a private qualification-helper reporting defect, not a product
defect. Preserve the claim and stop replay. Next: the owner runs the already-approved
physical-console folder change and checksum check before any privileged step.
The wizard's manual acknowledgements remain guidance, not installation proof.
[Evidence and limits](FRESH-INSTALL-QUALIFICATION.json).

## 2026-12-11T15:07:20.827427Z — Candidate3 published; actual fresh-card readiness passed

The corrected candidate3 download is live and matches the348340-byte reviewed
package. Actual password-based SSH readiness passed, then the actual Manager
recorded successful connection and compatibility checks. All preliminary checks
passed on the fresh Zero2W; USB controller is not enabled yet. These are dated
snapshots, not installed-system/full-hardware acceptance. The original working
card remains separate; no Pi configuration, bootstrap or cloud operation occurred.
The real Qt plan is prepared. Its manual acknowledgements do not execute commands.
Next is exact approval for package copy, inert root bootstrap, protected USB boot
backup/configuration and one manual reboot; core image/service/account/cloud effects
remain later approvals. [Evidence](FRESH-INSTALL-QUALIFICATION.json).

## 2026-12-11T14:40:26.819229Z — Real readiness found a packaged password-helper defect

Actual candidate2 Qt download and checksum staging succeeded. The first fresh-device
password compatibility request then stopped locally: the package made the existing
ASKPASS helper0644, so no SSH process, remote command or Pi modification occurred.
Candidate3 corrects only that executable mode via an exact allowlist, retaining all
host/authentication/root/storage guards and47original payloads. Thirty targeted
package/build/composed synthetic SSH/Tk cases passed; fixed code/security/evidence/privacy reviews passed scoped; publication is
pending. The full historical1040-case suite remains non-green and was not repeated.
Further desktop-control troubleshooting is deferred; no optional development.
[Actual evidence and limits](FRESH-INSTALL-QUALIFICATION.json).

## 2026-12-11T13:54:27.092214+00:00 — GitHub/checksum installer candidate and Filen guidance

Owner selected normal GitHub release plus SHA256 verification and requested a public download. The six-page Qt flow now guides package selection, device checks, preferences, protected-console installation, native Pi Filen and final verification. No publisher key or signing passphrase is needed in the normal path. Advanced signing and all SSH/root/storage protections remain.

Actual candidate2 built/verified:157inventory files,47original payloads preserved.60new tests passed. Canonical/continuation1040distinct cases:1038pass,1deferred Files dialog failure,1expected root-only skip; non-green honestly retained.18Bats passed after one synthetic fixture correction; ShellCheck0. Twelve actual synthetic Qt captures cover both themes. Independent code/security, actual visual, evidence and privacy reviews passed scoped. Candidate prerelease and three download assets are published; actual public CLI download matched the built package exactly. No Pi/cloud/key/configuration action.

Fresh physical installation and actual Filen transfer remain unqualified. Qt guides the protected Pi console; it does not run privileged installation from the laptop. See [installation](INSTALLATION.md), [walkthrough](FRESH-PI-WALKTHROUGH.md) and [evidence](SIMPLE-INSTALLER.json). Previous signing/backup entries below are historical and no longer block the normal installer.

## 2026-12-11T12:37:07.519944Z — Fresh test identity recorded; signing prerequisites pending

Owner supplied the test Pi physical-console photo. Its public key matches the
independently displayed fingerprint; private identity evidence stays outside Git.
Approved registered-agent launcher context reports ready with5identities without
agent changes; this does not prove target authentication. No assistant SSH session,
remote command, registry change, card write or install. Publisher encrypted-backup
readback/recovery/trust and signing remain pending; physical qualification is gated.

## 2026-12-11T11:54:13.212317Z — Test SD card identified; erase disposition pending

Connected roughly200GB removable card appears to contain Home Assistant OS; only
hardware/partition/mount metadata read. Existing Imager is available. Await exact
spare-card/erase versus backup confirmation; no card files opened, writing,
formatting or Pi contact. Publisher recovery/signing remains pending separately.

## 2026-12-11T02:46:42.884274Z — Encrypted publisher backup uploaded; recovery pending

One approved dedicated passphrase-encrypted publisher key generated successfully;
bcrypt100 and0600/0700 checks passed. Three intended encrypted-key/public/recovery
files uploaded to the new private Filen folder; actual UI reports finished.
Fresh-tab download hit native destination chooser closed by Orca; no download,
recovery or signature verified. Await native save and independent local public
fingerprint confirmation. No upload retry, Pi/configuration/product/dependency
change or regression rerun. [Evidence](RELEASE-PREPARATION.json).

## 2026-12-11T02:40:32.608545+00:00 — Filen folder ready; local passphrase handoff

Authenticated Filen Cloud Drive observed; separate private CloudStick-Publisher-Backup
folder created with no share/link action. Owner reports two-factor authentication
completed. Reviewed one-use keygen helper is awaiting hidden passphrase entry in
the CloudStick Publisher Key terminal; completion/encryption not yet verified.
No upload, independent download/recovery, signature, Pi operation, dependency
installation or product change. Existing approvals retained, no repeat request.
[Status](RELEASE-PREPARATION.json).

## 2026-12-11T02:06:13.928926Z — Filen selected; local sign-in handoff

Owner selected the private Filen folder CloudStick-Publisher-Backup; no repeated
publisher/destination approval needed. No usable laptop native/rclone connection
found; existing browser login could not be verified. Official Filen tab is prepared
but unloaded/inaccessible. Open it in the Manager workspace and sign in locally;
never send credentials/MFA codes in chat. No folder/key/upload/download/signature,
Pi/Filen configuration operation, dependency installation or app change occurred.
Resume the authorized encrypted-backup/readback/recovery/signing flow after login.
[Status](RELEASE-PREPARATION.json).

## 2026-12-11T01:55:40.184306Z — NAS backup replaces the USB dependency in the proposed workflow

Owner requested no further USB checks. Recommend an existing private personal NAS
folder with authenticated encrypted access; existing secure cloud with HTTPS/MFA is
fallback. Preserve encrypted OpenSSH key/separate passphrase, fresh-download SHA256
and independent fingerprint checks, then restored-key signature and existing installer
validation. No new software, USB check, NAS/cloud connection, export, key or Pi action.
Confirm only the exact existing destination/access method; publisher approval retained.
[Method and limits](PUBLISHER-BACKUP-ALTERNATIVE.md).

## 2026-12-11T00:41:03.960544Z — Backup connected by owner, not yet detected

Local block-device and USB metadata still show no separate backup disk; possible
CloudStick/Pi storage and system disk excluded. Cause unknown. No file browsing,
mount, format, folder, key, signature, backup or Pi change. Approval retained; no
automatic retry. Reconnect only the separate drive directly to the laptop and
report its brand/capacity and whether Zorin Files shows it. Exact destination
confirmation still precedes all writes. [Evidence](RELEASE-PREPARATION.json).

## 2026-12-11T00:34:42.291391Z — Publisher approved; separate backup media unavailable

Exact publisher approval is recorded; no repeat approval needed. Owner authorized
local drive metadata inspection. No suitable separate backup disk found; possible
CloudStick/Pi USB storage and system disk excluded without file access. No mount,
format, backup folder, key generation terminal, key or signature. Reviewed local
keygen helper remains unexecuted. Accepted package/manifest unchanged; no app/Files
retest or Pi network operation/modification.
Next physical action: connect a separate already-formatted USB flash drive/external
SSD. Coordinator will identify it and ask exact destination confirmation before any
backup-folder creation; then local passphrase/backup/fingerprint/signing can proceed.
[Sanitized result](RELEASE-PREPARATION.json). Do not bypass the backup requirement.

## 2026-12-11T00:17:29.634679Z — Accepted package release-signing preparation

Owner accepted9534366. Existing package/hash reused without rebuild; canonical
unsigned manifest prepared.151source-backed entries compared: only the historical
bundled PROGRESS.md differs, no executable/payload mismatch. Current-source verifier
correctly stops at that document; unchanged verifier passes recorded build inputs.
Dedicated encrypted Ed25519 publisher storage/backup/independent-trust proposal and
exact Qt/physical-console walkthrough prepared. Independent scoped security, evidence
and privacy/usability reviews passed. No permanent key,
signature, authenticated artifact or Pi operation. Stop before publisher approval;
fresh-target identification/physical qualification remain separately gated.
[Approval proposal](RELEASE-SIGNING-APPROVAL.md) · [Walkthrough](FRESH-PI-WALKTHROUGH.md) ·
[Evidence](RELEASE-PREPARATION.json). No candidate/Files feature changes or new suite.

## 2026-12-10T23:52:17.507025Z — Unified installer candidate

Existing Direct payload, protected local installation stages, signatures/staging,
checkpoints and recovery reused. Qt Installation now authenticates/stages a release
and generates the real reviewed physical-console plan; headless and Manager entries
are packaged. Actual155-file unsigned candidate built/verified;47original payload
files preserved.48new methods passed. Complete canonical/continuation case coverage
is978pass,1existing Files dialog assertion failure and1root-only skip of980; the
full suite is not green. That noncritical GUI limitation is deferred; no source-proven
installer blocker found. Independent pinned code/security and two actual lower-plan
Light/Dark visual/privacy checks passed. Final report/evidence accuracy and public privacy check passed scoped.
No Pi contact or installation. Production signing/trust and fresh physical Zero2W
qualification remain required. No further optional Manager milestone.
[Candidate evidence](UNIFIED-INSTALLER.json) · [Fresh-install guide](INSTALLATION.md).

## 2026-12-10T22:36:21.512441Z — Bounded SFTP passed; unified installer is next priority

The one additional approved read-only Qt SFTP attempt passed in6.36seconds.
Individual and bulk downloads, all expected hashes and owned cleanup passed;
four actual Light/Dark captures saved. Product source/registry unchanged; no Pi
mutation requested. Earlier partial attempt retained. Independent evidence, actual
visual/privacy and owner-priority review passed; no material corrections.
No further file-manager loop. Noncritical limits are deferred.
Owner priority is persistent in AGENTS and coordination context: essential working
unified installer/Manager, reuse existing code, at most two corrections per issue,
no repeated accepted milestones/optional redesign/duplicate tests. Unified installer
is the highest remaining development priority within approved roadmap scope.
[Evidence](MANAGER-FILE-MANAGER-LIVE-QUALIFICATION.json).

## 2026-12-10T22:08:45.883826Z — Partial live evidence reviewed; reporting corrections applied

Independent evidence, execution-boundary, causality and public-privacy checks passed
within supplied-evidence limits. Two P3 factual corrections were applied: current
status now says R3 approved/consumed/partial, and closure by cleanup is distinguished
from the unexercised normal Disconnect button. No application defect established.
Zero captures: actual visual quality remains unassessed. No additional Pi operation,
source change or repeated application suite. Authorized reporting publication only;
then stop. Any new connection requires new exact approval; no Step148B-3 or merge.
[Actual outcome](MANAGER-FILE-MANAGER-LIVE-QUALIFICATION.json).

## 2026-12-10T22:01:37.089577Z — Actual Qt SFTP qualification partial; no retry

One strict key/Tailscale SFTP connection lasted36.746seconds. Four explicit approved
directory listings, metadata checks and the52byte individual download/SHA256 passed.
Bulk payload262196bytes was acknowledged, but its batch did not complete: the private
harness20second aggregate wait expired during verification and invoked cleanup.
The binary partial was removed locally; earlier completed note/empty entries remain.
Owned process/thread/trust cleanup and unchanged source/registry verified. No remote
mutation or shell command, no fallback/retry. Zero screenshots captured; no visual
qualification or full live PASS. Timing root cause is not established and no Manager
defect is proven. Outcome/privacy review and authorized reporting publication pending.
The one-use connection is consumed; any repeat requires a new exact owner approval.
No Step148B-3 or merge. [Actual outcome](MANAGER-FILE-MANAGER-LIVE-QUALIFICATION.json).

## 2026-12-10T21:44:38.516606Z — Synthetic creation evidence independently accepted

Independent execution-boundary/report-accuracy and public-privacy checks both
passed, with no required correction. All 28 permitted artifact pins matched.
The review relied on supplied receipts and source, without another Pi connection.
Only the authorized three new synthetic files were created; this does not prove
a whole-system unchanged state or current health. No SFTP qualification has run.
The exact read-only live R3 package still requires separate owner approval.
Creation reporting remains local; no new GitHub publication or Step148B-3.
[Creation receipt](MANAGER-FILE-MANAGER-FIXTURE-CREATION.json).

## 2026-12-10T21:38:01.403924Z — Approved synthetic fixture created; SFTP live remains gated

One actual existing-key/Tailscale Qt Terminal connection completed in3.83seconds.
Only the exact approved Python creation command and exit were sent. Three new
synthetic files total262196bytes; each remote readback SHA256 and size matches
expectations fixed before connection. Normal exit0, owned SSH/thread/trust cleanup,
zero QML warnings and unchanged laptop registry verified. No retry, SFTP download
or screenshot qualification. Only approved synthetic Pi data changed; no
configuration/USB/Filen/website/Tailscale/service/key changes requested. This narrow
receipt does not establish current health or a whole-system unchanged comparison.
Independent receipt/privacy check pending. Exact live R3 approval still required;
no Step148B-3 or new GitHub publication.
[Creation receipt](MANAGER-FILE-MANAGER-FIXTURE-CREATION.json).

Earlier dated no-Pi/preparation records retain their original scope.

## 2026-12-10T21:24:21.258670Z — Live preparation refreshed; fixture approval remains gated

Latest local/GitHub baseline is7128da05bef4b59c6682cc3d9c4e864d5a397615, superseding
the repeated request's older c943056. Workspace started clean. Fresh saved-agent
launcher-equivalent check: ready, five loaded identities, stable context. No GUI or
Pi connection. Explicit Start folder/no-home-fallback is already independently
accepted and published; no further Manager improvement is needed. Existing exact
historical audit/proposal evidence reused unchanged, with no new scans/tests/review.
Historical63byte file has unknown current existence/PiSHA; proposed three-file
fixture hashes remain expectations, not Pi observations. Separate creation and
later exact live R2 approvals required. Only local preparation reporting changed;
GitHub/app/Pi/credentials/services/network remain unchanged. No Step148B-3.
[Current preparation](MANAGER-FILE-MANAGER-LIVE-PREPARATION.json).

Earlier dated records retain their original evidence and approval state.

## 2026-12-10T20:41:57.342830Z — Initial-directory correction independently accepted

Start folder is required before connection; chosen first listing is captured and
missing/denied paths never fall back to home/root/parent. Independent code/security,
visible visual and privacy PASS, all eight actual PNGs viewed. Supplied validation:
**932 passed/1 expected root skip of 933 across 83 groups; 10 new methods**.
Only a footer-copy literal changed after that full run; current 33 graphical cases
and eight actual captures passed afterward. Pre-footer actual SFTP10 passed;
counts overlap canonical. A P3 old-behavior label is now historical, with no
source/image change after review. Scoped Ruff17preexisting/Bandit0 retained.
Ordinary authorized branch publication follows; no merge or Pi access. Synthetic
file creation and exact later live qualification remain separately unapproved.
[Accepted evidence](MANAGER-FILE-MANAGER-INITIAL-DIRECTORY.json) ·
[actual screenshots](screenshots/step-148b-2-initial-directory/README.md).

Earlier dated records preserve their original evidence and approval state.

## 2026-12-10T20:36:03.409964Z — Initial-folder correction locally qualified; review pending

The approved Start folder control requires an explicit normalized absolute path
before connection. First listing uses the captured folder; missing/denied paths do
not fall back to home/root/parent. Existing trust/auth/backend/storage/launcher and
other pages remain unchanged. **10newmethods; canonical932pass/1expected root skip
of933 across83groups**. Only a footer-copy literal changed after the full suite;
current33graphical tests and8actual Light/Dark desktop/compact captures passed after
that change. Actual10Qt/OpenSSH/SFTP cases passed; counts overlap canonical.
Independent code/security/visual/privacy review and authorized publication pending.
No Pi connection, synthetic creation, live approval, merge or later milestone.
[Evidence](MANAGER-FILE-MANAGER-INITIAL-DIRECTORY.json) ·
[actual captures](screenshots/step-148b-2-initial-directory/README.md).

Earlier dated records retain their original evidence and approval state.

## 2026-12-10T19:50:41.027784Z — Step148B-2-Live preparation; approval required

Local/GitHub baseline c943056 matches; the workspace started clean. The registered-
agent launcher context is ready with five loaded identities; inherited shell
context remains unavailable. No settings or keys changed. Historical synthetic
usb-test.txt was observed at63bytes on December8, but no independently recorded Pi
SHA256 or current-existence evidence was found. No qualified multi-file set is
established. Initial-folder-only Manager and separate controlled three-file creation
proposals are prepared, not implemented/executed. New fixture hashes are proposed
deterministic expectations, not Pi observations. Later live approval must bind a
reviewed corrected commit, exact files/hashes and one120second read-only session.
Zero Pi connections, source edits, remote creation or service/network/config effects.
Earlier923case results remain historical; no app regressions rerun for preparation.
Preparation reporting remains local; no new GitHub commit or Step148B-3.
[Preparation facts and gates](MANAGER-FILE-MANAGER-LIVE-PREPARATION.json).

Earlier dated records retain their original evidence and approval state.

## 2026-12-10T19:35:00.481968Z — Step148B-2 independently accepted; publication

Functional Qt dual-pane SFTP is locally qualified: **922 passed, one expected root-only
skip of 923 canonical cases across 83 groups**; all 123 new Python methods ran.
Supplemental 192 legacy cases and 18 Bats contracts passed. Actual local key/password
SFTP, interruption/cleanup, protected-path regressions and a 32 MiB + empty-file
roundtrip passed. Independent code/security and privacy PASS; actual visual PASS
for visible states after all 33 images were opened. Three images do not show their
active/cancelled row; appearance of those rows remains unverified. The listing
ceiling description now distinguishes 2,050 accumulated non-dot entries from the
2,048-entry transfer manifest. Only factual reporting changed after review;
source, tests and pixels remain the reviewed bytes. Ruff 36/Bandit 10 contextual
findings remain, no clean-scan claim. Ordinary authorized branch publication follows;
no merge, deployment, Pi contact/change or subsequent milestone.
[Report](MANAGER-FILE-MANAGER.json) · [guide](MANAGER-FILE-MANAGER.md) ·
[actual screenshots](screenshots/step-148b-2/README.md) ·
[separately gated live proposal](MANAGER-FILE-MANAGER-LIVE-PROPOSAL.md).

Earlier dated pending/rejected/failure records remain historical.

## 2026-12-10T19:24:50.362982Z — Step148B-2 local qualification complete; final review pending

Native Qt dual-pane Files and strict OpenSSH/SFTP transfers are implemented. **123 new
Python methods; canonical922 passed/1 expected root-only skip of 923 across 83 groups**,
all optional integrations executed;192supplemental legacy and18 Bats pass. Actual
local key/password SSH/SFTP and Qt tests passed;32 MiB+empty upload/download hashes
match.33 actual Light/Dark screenshots cover desktop/compact/portrait, confirmations,
errors and queue states. Three intermediate security findings were corrected at1/2
each and15 security regressions pass. Final independent exact-candidate code/security,
visual and privacy confirmation/publication remain pending. Ruff 36/Bandit 10 retained
contextually, scans not clean. No Pi contact/modification, merge or next milestone.
[Evidence](MANAGER-FILE-MANAGER.json) · [guide](MANAGER-FILE-MANAGER.md) ·
[screenshots](screenshots/step-148b-2/README.md) ·
[unexecuted read-only live proposal](MANAGER-FILE-MANAGER-LIVE-PROPOSAL.md).

Earlier dated records preserve their original evidence and approval state.

## 2026-12-10T19:02:52.867004Z — Step148B-2 implementation and security correction

The owner-approved isolated SFTP dependencies are installed and backed up. The Qt
Files page and backend are implemented. Initial actual local backend54cases,
including7OpenSSH/SFTP methods, passed. Later source/test revisions retain their
own failures and fixture corrections; no latest-source full pass is claimed.
Independent intermediate code/security review requires three fixes: protected
local application destinations, other-user temporary-file substitution, and write
grant publication after revocation. Each is at correction1/2; no new component or
privilege change. Final actual qualification, screenshots, review and publication
remain pending. Existing192legacy and18shell contracts passed. No Pi contact,
configuration/application-data change, merge or subsequent milestone.
[Current evidence and limits](MANAGER-FILE-MANAGER.json).

Earlier dated records retain their original approval and evidence state.

## 2026-12-10T17:42:23.685281Z — Step148B-2 isolated dependency approval pending

Owner approved the graphical SFTP milestone. Local/GitHub baseline `cb1a6eee357eb56bbeaafa1530e7926d8f1190db`
matches and the initial workspace was clean. Fixed read-only architecture review
recommends a maintained SFTP protocol client over existing strict OpenSSH. Paramiko
5.1.0 and six pinned dependencies (7,247,885 bytes) require explicit approval before
installation into the backed-up isolated Manager runtime. No wheel download,
application edit, new test/capture, actual agent/registry/key access or Pi connection
has occurred. Earlier 799pass/1root skip is historical baseline evidence. Resume
approved implementation/local qualification/review/publication after dependency
approval; do not execute a live test or subsequent milestone.
[Preparation evidence](MANAGER-FILE-MANAGER.json).

Earlier dated records retain their original observations and approvals.

## 2026-12-10T17:21:33.987917Z — Approved Manager launch-context correction

The owner-approved `tools/launch_manager.py` explicitly selects the validated saved user-manager agent, checks readiness in the identical child environment and rechecks the registered socket before fixed Manager exec. Original `tools/ssh_context.py`, SSH identity/authentication and Manager GUI/backends are unchanged. **29new launcher tests,11existing resolver tests, canonical799passed/1expected root-only skip of800, ShellCheck0 and15Bats passed.** Fresh-process tests are explicitly mocked control-flow proofs, not actual current-agent/desktop coverage. No new dependency, agent/global configuration, shortcut installation or Pi connection. Independent review/publication follows; use the new wrapper for subsequent saved-agent launches and stop after this correction. [Evidence](MANAGER-AGENT-LAUNCH.json) · [launch guide](MANAGER-QT.md).

Final independent code/security, supplied evidence/report accuracy and public privacy review PASS; no source correction. One minor archived-log reference is explicitly mapped without changing old receipts. Source/test bytes remain the independently reviewed candidate; publication completes this scope. No Pi operation or next milestone.

Earlier dated records preserve their original observations and approvals.

## 2026-12-10T16:56:59.776317Z — SSH recovery and actual Qt terminal qualification

Owner-approved recovery verified the existing desktop agent and all five loaded public identities, backed up the saved/caller references, and corrected only the saved reference plus explicit Qt child context. Both readiness checks report ready. One actual Qt key/Tailscale session completed all seven allowed commands, one resize with matching `stty size`, normal exit0 and owned SSH/thread/trust cleanup in **6.103seconds**. Two actual Light/Dark post-exit screenshots have visible identity masks; no output was fabricated. No Manager source/registry, Pi configuration/application-data operation, service/network/key change, installation or file transfer. Normal SSH accounting/shell history may occur. Final independent review/publication follows; stop after this qualification. Permanent launcher prevention remains an unimplemented separate approval proposal. [Qualification](MANAGER-TERMINAL-LIVE-QUALIFICATION.json) · [recovery](MANAGER-SSH-AGENT-RECOVERY.json) · [actual screenshots](screenshots/step-148b-1-live/README.md) · [unimplemented launch proposal](MANAGER-SSH-AGENT-LAUNCH-PROPOSAL.md).

Final independent review PASS for live execution evidence/boundary, both actual screenshot visual/privacy checks and reporting accuracy/public privacy. No blocking finding or correction. Original source/PNG bytes unchanged after review; only this factual receipt was added. Publication completes this scope; no further Pi operation or permanent launch change.

Earlier dated entries preserve historical evidence and approvals.

## 2026-12-10T16:19:20.848982Z — Step148B-1-Live stopped before connection

The approved live qualification stopped at the mandatory local check: `python3 -B tools/ssh_context.py --check` returned `{"status":"unavailable"}` with exit1. **Zero Pi connection attempts, sessions, remote commands or live screenshots.** The registry/identity stage and Qt launch were not reached. No alternate agent, new keys, password fallback, network changes or retry was attempted. The precise underlying agent-context cause and Pi reachability/authentication remain unassessed. No Manager defect or correction is established. Existing Step148B-1 synthetic results remain historical, not live acceptance. Restore access to the existing loaded laptop agent under separately directed recovery before resuming; stop after this report, with no Step148B-2. [Sanitized evidence](MANAGER-TERMINAL-LIVE-QUALIFICATION.json).

Independent blocked-report evidence/accuracy and public privacy review PASS, with no required correction. No live, visual or hardware acceptance is claimed; the actual terminal qualification remains unperformed.

Earlier dated entries below preserve historical evidence and approvals.

## 2026-12-10T16:05:10.627811Z — Step148B-1 final independent acceptance

Step148B-1 is implemented, locally qualified and independently accepted. Canonical suite: **770 passed, one expected root-only skip of771**, across74groups;192additional legacy and15Bats passed. Added **58Python +2Bats methods**. Independent code/security, actual visual, supplied evidence/reporting and public privacy reviews PASS; all12actual screenshots viewed. Corrected two stale status descriptions and labeled older counts historical; no source/image correction was required. Scans remain nonclean with reviewed nonblocking findings. No Pi contact or merge. Authorized branch publication is recorded in PR12; stop after this milestone. [Evidence](MANAGER-REMOTE-TERMINAL.json) · [actual screenshots](screenshots/step-148b-1/README.md) · [unexecuted live proposal](MANAGER-TERMINAL-LIVE-PROPOSAL.md).

Remaining limits: authentication status stays unconfirmed; one password session at a time; masked sign-in requires X11/Xwayland. Actual Tailscale/Pi and physical Android qualification remain unperformed.

Earlier dated entries below are historical and preserve their original evidence and approval state.

## 2026-12-10T15:50:33.087522Z — Step148B-1 terminal qualification

Terminal uses local pinned xterm.js/Qt WebEngine and existing OpenSSH, enrolled trust, registry/routes and password helper. Full canonical770pass/1expected root skip of771,192additional legacy and15Bats passed;60new methods across Python/Bats. Twelve actual synthetic frames cover Light/Dark, four sizes, empty states and paste confirmation. Final independent code/security/visual/privacy review pending; no Pi contact, merge or next milestone. [Evidence](MANAGER-REMOTE-TERMINAL.json) · [screenshots](screenshots/step-148b-1/README.md) · [guide](MANAGER-REMOTE-TERMINAL.md).


## 2026-12-10T15:35:21.336699Z — Step148B-1 reviewed layout exception pending

Actual SSH7, Bash/less2, GUI+SSH6 and legacy192 tests passed;10actual candidate frames exist. Canonical run has one confirmed paste-dialog layout failure (762pass/1fail/1root skip of764); the next6GUI cases passed separately. The original2/2 correction cap is reached. Independent review supplies a small exact patch, awaiting one explicit owner exception; no automatic third layout edit, publication or Pi test. [Evidence](MANAGER-REMOTE-TERMINAL.json).


## 2026-12-10T14:54:29.967331Z — Step 148B-1 dependency approval received

TERM-DEPS-01 resolved: owner-approved pinned Qt additions and xterm assets are available, with backup and native renderer/bridge smoke evidence. Final Terminal implementation, actual local transport/GUI qualification and independent review remain pending. [Report](MANAGER-REMOTE-TERMINAL.json).


## 2026-12-10T14:39:25.063886Z — Step 148B-1 dependency approval

TERM-DEPS-01: embedded terminal requires additional Qt renderer packages and pinned xterm assets; owner approval is pending. No terminal code or installation attempted and no technical defect established. Existing external GNOME Terminal is an alternative separate window. [Report](MANAGER-REMOTE-TERMINAL.json).


## 2026-12-10T13:49:26.438177Z — Owner-approved Qt Manager migration

Functional Qt frontend follows the accepted design and reuses the existing security/backend modules. Full canonical712passed/1expected root skip of713;192additional legacy and13Bats passed;24new tests. Thirty actual synthetic Light/Dark frames cover six sizes, Devices and enrollment. Independent code/security, actual visual and supplied test review passed; privacy passed and one minor lint-count phrase was corrected. No Pi/global change or merge. [Evidence](MANAGER-QT-MIGRATION.json) · [Launch guide](MANAGER-QT.md).

## 2026-12-10T12:10:21.464530Z — Manager password sign-in

Password mode requires an already password-enabled server and an authenticated local X11/Xwayland display. It is session-only and does not remember passwords. Working Pi password login has not been tested. Ruff/Bandit findings are disclosed; no clean scan claim. Prior LAN reachability limitation remains historical, with no new probe or repair. [Evidence](MANAGER-SSH-PASSWORD-LOGIN.json) · [Guide](MANAGER-PASSWORD-LOGIN.md).

## 2026-12-10T01:59:22.535529Z — Current live qualification limitations

The broad private-route connectivity blocker is resolved: actual enrollment and Tailscale monitoring succeeded. **LIVE-LAN-01** remains: explicit direct LAN transport unavailable; no Pi-side cause or repair established. The UI correctly reports raw active states but uses the generic label Running for active timers, a listening socket and an exited oneshot. These unit observations do not prove backup, scanner or website functionality. Existing installation compatibility requires review and grants no installation authority. Current health is unknown after the dated snapshots. [Evidence](MANAGER-LIVE-QUALIFICATION.json). Earlier blocker entries are dated history.

## 2026-12-09T23:12:25.221023Z — LIVE-NET-01 — failure layer verified, Pi-side cause unproven

The laptop agent and local routing are available. The recorded Pi LAN address has FAILED neighbor resolution, and the private route has an offline matching peer plus TSMP timeout. Dedicated local hostname lookup also timed out. No new address is established; DHCP change, isolation and Pi link/client conditions remain alternatives requiring router/Pi-local evidence. No SSH-authentication defect or powered-off conclusion follows. See [report](MANAGER-LIVE-QUALIFICATION.json).

## 2026-12-09T22:58:51.613561Z — LIVE-AUTH-01 local resolution; LIVE-NET-01 remains

The stale laptop agent registration is resolved and readiness reports ready. Pi authentication is still untested because the private route timed out and the previously configured local route returned no route to host. No current Pi health, readings or configuration conclusions follow. Two failed target operations are exhausted; no automatic retry or repair. See [report](MANAGER-LIVE-QUALIFICATION.json).

## 2026-12-09T22:36:49.682523Z — LIVE-AUTH-01 — existing laptop agent unavailable

Existing user-manager registration points to an owned socket with a private parent, but it refuses local connections. The user bus is reachable. Historical SSH success does not prove current authentication readiness. No Pi or manager defect established. Actual enrollment, route tests, measurement accuracy and live screenshots remain blocked. See [report](MANAGER-LIVE-QUALIFICATION.json).

## 2026-12-09T21:12:20.584364Z — Step 148A limits

No blocking integration defect found in independent review. SSH key access must already exist; independently trusted host key/fingerprint are supplied by the user. Real discovery/authentication/device and hardware qualification remain unperformed. Multiple rows may be selected, but checks target exactly one. Session test receipts are not live status. Wizard PNGs at 660 × 900 and compact Devices PNGs do not establish compact wizard/result visual qualification. Contextual/inherited scanner findings remain disclosed. Owner accepted Step 147B appearance; older pending design-comparison entries below are historical. See [report](MANAGER-DEVICE-INTEGRATION.json).

## 2026-12-09T20:34:46.266705Z — Step147B evidence limits

Exact concept comparison remains pending because the referenced attachments were not delivered. Follow system reads GNOME preferences at startup/selection/focus regain with Light fallback. Small windows require scrolling; Android RDP, HiDPI and screen-reader certification are unverified. Historical charts/activity and future management sections stay unavailable. One nonblocking C408 and contextual/inherited scanner findings are retained. Review [actual candidate evidence](MANAGER-UI-REFINEMENT.json); no live-device acceptance follows.

## 2026-12-09T19:36:05.396540Z — Step147 UI limits

No blocking Step147 issue found in independent code/visual review. Minor sidebar footer text clips at reduced widths; core navigation remains readable and independently scrollable. Small windows require vertical content scrolling. Non-Overview pages clearly remain placeholders. Live-device, Android RDP and HiDPI qualification were not performed; unavailable readings are intentional. Three inherited Ruff findings remain in the existing dashboard controller. Earlier hardware/source issues below retain their historical scope. See [evidence](MANAGER-UI-REDESIGN.json).

## Current — combined integration accepted; owner merge gate remains

All11CodeRabbit findings are source-checked and addressed in the accepted dependent candidate. Parent PR6 alone remains uncorrected; do not use it as the completed tooling integration. Primary final acceptance is for the combined stack. Prior-SHA bot comments and run checks are not current-head approval; production/device/security-completeness limits persist. Correction passes2/2 exhausted; exact ordered merge approval outstanding.


## Current — parent findings corrected only in dependent candidate

CodeRabbit returned11parent findings. The dependent final candidate addresses five tooling/SSH issues and six reporting issues; exact primary review remains pending. Parent-only code is uncorrected, and PR7 bot results predate these changes. Correction passes2/2 exhausted; a blocking review stops further implementation. No source/hardware/security-completeness claim. See SUPPLEMENTARY-REVIEW.md.


## Current integration limits

No confirmed scoped primary hardening-review blocker remains. Hosted CI is absent; CodeRabbit draft reviews were skipped and manual review is pending. Pullfrog zero-additional-model-cost eligibility is unverified, so it is not dispatched. Merge authorization is outstanding. Dynamic executable wrappers, current device equivalence, writable-USB consistency and the installer desktop-helper dependency remain outside this acceptance. See [integration readiness](INTEGRATION-READINESS.md). Earlier issue entries retain their historical context.


## Ten executable-path call sites — local hardening accepted

Independent review1accepted the candidate; ownerapproved draft codepublication.
Piinstallation/merge remain gated. Ten directcalls avoid inheritedPATH, while otherwrappers/shebangs
and trusted installedbinary requirements remain outside scope. No claim that ten
deployed vulnerabilities were found or that the existing Pi was changed.


## Current — executable-path coverage remains bounded

Updated 2026-12-07T11:56:37.536946Z. Ten previously needs-context calls have a local preventive candidate, not deployed vulnerability proof or hardware acceptance. Independent review/publication is pending; other dynamic wrappers and env shebangs retain PATH dependence and require the future installer launch contract. Dated device coverage/hash observations remain historical. Earlier unresolved-ten wording below describes the pre-candidate assessment. See [focused report](EXECUTABLE-PATH-HARDENING.md).

## Static analysis disposition — not233confirmed bugs

Ten executable-path findings need launch-environment evidence before privileged
qualification; no exploit established. Other diagnostics are contextual/style/test
warnings in the completed assessment; source checks passed, owner approved reporting-only publication after the completed reporting-only blocks; formal verdicts retained. No fixes/device action.
See [report and limits](STATIC-FINDINGS-ASSESSMENT.md).



## DSI coverage limitation — metadata operation completed

The approved metadata-only snapshot tentatively categorizes2of6additional directories
as caches.28regular files/fourdirectories remain unknown; no content or names exported.
The44counterpart public reconstruction and25Python-file Trail graph are mixed-date
partial coverage, with five excluded deployed variants. See COVERAGE-MATRIX.md for
the current local mapping; earlier43/24/six counts are historical. No claim of complete current
deployed-source indexing. Further source access/sanitization is not authorized by the
consumed metadata package; any privileged read remains separately gated.


## Latest — consolidated verified readiness draft

ShellCheck/Bats configuration and SSH readiness are consolidated with the bounded
device baseline and explicit DecisionGate/Fleet/Gitleaks limits. See
[verified readiness](VERIFIED-READINESS.md). No new Pi/application/Gitleaks operation.
Prior dated preparation/blocker entries below are historical where superseded.

## Latest Physical Device Intelligence coverage limits

Successful2026-12-07T02:24:21Z collection supersedes the earlier SSH access blocker.
Six selected files remain protected, and28regular/6directory entries outside the
known list remain opaque and unclassified. No permission changes or further reads
were attempted. Five readable differences from main match retained original/deployed
evidence; none alone proves a fault or outdatedness. Fleet's restricted standalone
Pi integration is unsupported; no settings changed. Measurements are a dated
snapshot, not current live health or complete filesystem/hardware acceptance.

## Physical Device Intelligence — current collection blocker

The accepted unprivileged one-shot collection exited SSH255 without validated
output. Sanitized evidence cannot identify authentication, host-trust or connectivity
cause. Installed source and health were not observed; historical reports do not prove
current state. The receipt is consumed: no replay, privileged fallback, host-key
relaxation or Tailscale change. Existing trusted SSH access is the next dependency.

## 2026-12-07T00:50:07.938737Z — Integration audit finalized

**Focused audit complete.** Main Trail is independently accepted and fresh:59files/816nodes/2102edges; skeleton/callers retrieval works. [Consolidated state matrix](INTEGRATION-STATUS.md) distinguishes installed/enabled/configured/operational/automatic. Five tools remain operational in retained environment; GitHub connector works, standalone GitHub MCP/Context7/Serena remain unconfigured as current duplicates. Optional panel/editor smokes are limited; no teams/queue/cloud actions. Historical Pullfrog workflow success did not mean approval (approval check FAILED); CodeRabbit PR5check SKIPPED. Final reporting check confirmed prior corrections, found inherited commit-label wording, and coordinator corrected it against Git metadata under the standing factual-report rule; no third review claimed. No Pi/app/global change or old-suite rerun.

## 2026-12-07T00:46:17.016241Z — Focused integration state audit

Main Trail configuration independently **ACCEPTED**:59files/816nodes/2102edges, freshness/status/skeleton/callers/source binding verified. [Integration matrix](INTEGRATION-STATUS.md) separates installation, enabling, project configuration, bounded operational checks and automatic usage. GitHub connector works; standalone GitHub MCP/Context7/Serena are absent and not justified duplicates. Optional4panels/syntheticSQLiteeditor loads passed within narrow limits; Ensemble not invoked. Historical Pullfrog workflow/check succeeded but approval-verdict check **FAILED**; latest CodeRabbit PR5check **SKIPPED**. Reporting wording and canonical recording are corrected; final reporting confirmation pending. No Pi/application/global permission change, new paid integration, or unchanged test-suite rerun.

## 2026-12-07T00:29:23.642123Z — Tooling merged into main

Owner approved and [PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) merged normally at **2026-12-07T00:28:18Z**, merge `b068d5f1b8c3b453ec1f8f5830fde7db34d57ff4`. Main is synchronized and tooling/config/tests match accepted commit9898ce1/treee4f16da9. Persistent automatic task-selection rules are now on the default branch; reuse the retained tooling-worktree environment instead of reinstalling it. Fresh checkouts require explicit local setup once. Existing ten tooling tests, fresh-process16-version/desktop-mobile checks and independent fresh-session review remain valid; no unchanged tests rerun for this merge/report. CodeRabbit check SKIPPED, Pullfrog not invoked; no bot approval inferred. No Pi/application/global configuration changes. All prior retry counters and limitations remain. No approval pending for tooling; next proposed scope is the existing fresh installer for a spare SD card.

## 2026-12-07T00:24:24.378821Z — Development tooling setup accepted

**Configured and independently accepted for draft publication.** Five isolated tools (pytest/Hypothesis/Ruff/Bandit/Playwright),16hash-locked packages, persistent stage/task rules and6fresh-session scenarios are ready in the tooling worktree. Corrected tests10pass; fresh processes resolve16versions, rerun the same10tests and pass desktop/mobile offline smoke. Independent final review2/2 accepted commit9898ce14d97e6814069edfb844be12da0884203b/treee4f16da905e2fd69f7a9fbe558cf8f1ebc978071 with no blockers; prior three guard findings corrected. Existing87passes/one root-only skip and scanner133/100 baseline findings remain separate. No Pi/application/global configuration changes. Fresh-process/new-reviewer-session persistence passed, not an actual Orca restart or OS-enforced automation. [Draft PR #5](https://github.com/rtariq2015/cloudstick-direct/pull/5) awaits owner review and merge approval; current-head hosted bot approval is not claimed. Retain the topic worktree/environment; default branch receives rules only after merge. Next owner prompt: “Review PR #5 with me.”

## Tooling guard correction candidate — 2026-12-07T00:13:35.872694Z

Fixed review1 BLOCKED tree132a429d on overflow verdict, inherited pytest overrides and optimized-Python wheel hash guard; six task-rule recovery passed. Implementation2/2 corrects all three locally: original focused reproduction3failed/6passed, corrected10passed, controlled fresh environment and desktop/mobile smoke passed. Ruff defaults133/Bandit100 findings retained, zero scan errors; no app suite rerun, dependency refresh or Pi action. Fixed review2/2 of the final staged tree is next; no automatic third cycle, commit or push. Earlier six-test candidate and pending-review entries remain historical. See DEVELOPMENT-TOOLS.md and TOOLING-EVALUATION.md.

## Durable tooling policy candidate — 2026-12-06T23:58:36.657610Z

CD-DEVTOOLS-20261206 completion amendment: AGENTS/policy document automatic task choices, explicit roles, evidence deduplication and selected existing integrations. Wrapper resolves local tools from any directory, fails closed for unknown commands/missing environment and keeps caches local. Controlled fresh processes passed locked-version validation, six tooling tests and desktop/mobile synthetic smoke; allowlisted global config hashes unchanged. This is not an Orca restart or platform enforcement test. Historical87application passes/one root skip retained without rerun; HTTP remains installed. Independent fresh fixed reviewer must recover six scenario choices from project instructions and review the exact staged tree before coordinator publication. No worker commit/push, Pi or global configuration change; prior counters retained. See DEVELOPMENT-TOOLS.md.

## Local tooling candidate — 2026-12-06T23:53:20.152358+00:00

CD-DEVTOOLS-20261206: isolated five-tool environment and hash-locked synthetic tooling candidate on rtariq2015/devtools-optimization, base f24516fc. Existing87passes/one root skip; properties2pass; desktop/mobile smoke passed. Ruff133/Bandit100 baseline findings retained. Independent tooling review and coordinator draft publication remain next; no worker commit/push or Pi action, no old budget reset. Prior cooperative HTTP remains installed. See DEVELOPMENT-TOOLS.md.
# Known issues and evidence gaps

## 2026-12-06T23:44:23.037228Z — HTTP installation complete

**Cooperative HTTP is installed.** Owner manual checksum-verified installation returned INSTALLED and retained backups. Separate unprivileged read-back at **2026-12-06T23:43:17Z** matched both installed hashes to the receipt, passed syntax, confirmed original folder permissions and website active/running with expected HEAD401/authentication challenge. Only the website restarted; USB, storage image, mounts, network, Funnel and credentials were unchanged. Selected-file verification is not authenticated-download, timing fault-injection or full hardware acceptance. Connected/writable USB residual risk and cooperative HTTP exclusions remain. Earlier failed updater packages/rollback and all counters are preserved; no new application test suite was run for this report. CodeRabbit prior draft skip/Pullfrog non-invocation remain unchanged; fixed source and scoped helper reviews supply the recorded acceptance. No active PR; PR4 merged. Next proposed work is bounded completion of the existing fresh installer for a spare SD card, then separately approved qualification/release. Suggested owner prompt: “Let us scope the existing installer for a spare SD card.”

## 2026-12-06T23:38:35.677091Z — Manual read-only patch validation next

The cooperative HTTP source is merged in PR #4 but **not installed**. The latest updater attempt rolled back before replacement publication and restored metadata. A dated read-only snapshot at 23:11:05 UTC found original source hashes, private permissions and active website/expected HEAD401. Owner-provided checks then identified one mismatched patch containing unnecessary unchanged UI context. The narrowed patch passed fixed review; a diagnostic-only warning containment correction independently passed 31 mocked checks. Two reviewed diagnostic files were privately transferred with checksum verification. Next: owner runs the supplied **read-only in-memory transformation check**, then coordinator assesses installation readiness. No consumed updater replay; no USB, network or credential change. Test/review evidence remains synthetic, and current health after dated observations is unknown. CodeRabbit prior draft skip and Pullfrog non-invocation remain unchanged; no fresh bot approval. Existing owner continuation and all prior counters persist; no new approval requested.

## 2026-12-06T22:23:59.126123Z — Authentication stop and source verification

The file-based attempt uploaded its verified private staging file, then stopped after three sudo prompts with no installation receipt. Owner requested another attempt. Scoped read-only verification at2026-12-06T22:20:04Z found no update process, both original application source hashes unchanged, and website active/running with expected HEAD401 challenge. Exact authentication failure cause is unknown. A newly observed private home-directory permission prerequisite would reject the current helper; a minimal privacy-preserving compatibility correction is being prepared before a fresh reviewed attempt. No blind replay or public permission widening.

Earlier dated readiness records below are historical.


## 2026-12-06T21:47:38.473122Z — R5 installation review accepted

R5 protected installation package independently ACCEPTED FOR ONE BOUNDED INSTALLATION. Independent22selected+five supplemental memory tests passed with zero failures/errors/skips; implementation81passes remain separate. Runtime guards and owner private TTY authentication are still required. No installation has run yet. Accepted source is merged; one coordinated update will preserve private configuration, back up originals, briefly pause only the website, restore metadata and verify health. USB/network/credentials remain outside the update.

Earlier dated blocked-package entries below are historical.


## 2026-12-06T21:36:52.778643Z — Persistent cleanup-state finding

R4 package review remains BLOCKED on one High cleanup/recovery integration defect: an initial lease-release failure can be forgotten by a later empty cleanup, permitting recovery with invalid original-file references. R5 is adding a persistent recovery-blocking latch and actual-main regressions. No Pi/transport/install action occurred; HTTP source is already accepted/merged. Independent11focused passes/three EROFS errors, five selected guards and four memory scenarios are separate from worker75passes. Owner continuation and earlier counters retained.

Earlier dated entries below are historical.


## 2026-12-06T21:24:41.375610Z — Protected update review findings

R3 protected installation review is BLOCKED on three concrete helper defects: missing final abort/deadline check before commit, pending lease-break state mistaken for released ownership, and recovery service calls before lease cleanup. No Pi/transport/installation action occurred. Owner-authorized continuation is correcting only these paths and adding regressions; application source remains accepted/merged. Worker61passes are separate from independent36passes/25 read-only fixture errors/seven supplemental scenarios. Prior preparation/review counts remain recorded.

Earlier dated entries below are historical.


## 2026-12-06T20:48:26.092793Z — Installation preparation stopped

Cooperative HTTP source is merged in PR #4, but NOT installed. Package preparation2/2 stopped without a safe executable candidate: concurrent file/directory mutation cannot be excluded under the current narrow installation scope. R1 remains rejected by independent review. Eight focused reproductions/counterexamples and four retained checks passed; these reproduce limitations, not a corrected installer. No Pi/transport action occurred. Final package review2/2 remains unconsumed, and execution attempts are0. Existing owner installation approval and all prior source/review budgets are preserved; no automatic third package attempt.

Earlier dated readiness/correction entries below are historical.


## 2026-12-06T20:44:36.179975Z — Installation helper review blocked

PR #4 is merged. Installation package R1 was BLOCKED by independent review: a filesystem race can redirect a privileged write or accept a different file descriptor after validation. No Pi/transport action occurred. Final package correction2/2 is preparing; application source remains accepted and unchanged. Reviewer35passes/eight read-only fixture errors and two finding probes remain separate from package worker43passes. Package review1/2 consumed; no old source/review budget reset or automatic third package attempt.

Earlier dated package-readiness records below are historical.


## 2026-12-06T20:33:01.889263Z — HTTP merged; installation preparing

Owner explicitly approved merge and installation. PR #4 merged normally at2026-12-06T20:31:25Z as 4de75fc3fae1d213ab7f8f92969afa8834358267. The accepted cooperative HTTP source is on main; Pi installation has NOT occurred. Minimal private installation package preparation1/2 is underway, followed by separate fixed review and owner TTY authentication. No application correction or old-budget reset; implementation1/1 and review1/1 remain consumed. Prior87 worker passes/one skip and independent46 passes/41blocked methods/57 environment errors/one skip plus29 memory scenarios retain their exact source scope. CodeRabbit skipped draft; no fresh bot approval, Pullfrog not invoked. No Pi action in this merge/reporting step.

Earlier dated records below are historical.


Updated 2026-12-06T20:27:26.518655Z. The cooperative HTTP candidate is independently accepted and published in draft PR #4 to main. Source commit b5296601053fa7821b2b6d3b12e80a12e493f4bd has exact reviewed tree 86d2a4977201c8f2d725ac91f0a11d79f84d61f8. Implementation: 87 passed/one root-only skip. Independent review: 46 passed, 41 methods blocked by temporary-directory restrictions (57 environment-error records), one root-only skip; 29 supplemental memory scenarios passed. No blocking findings. CodeRabbit skipped the draft; Pullfrog was not invoked. This candidate is NOT merged or Pi-installed. The 600-second budget is cooperative, with documented overrun exclusions and no hard temporary-output disk quota. Connected/writable USB residual consistency risk remains accepted. Implementation1/1 and review1/1 consumed; prior HTTP2/2 retained.

## Current source findings

| ID | Severity / status | Source evidence and effect |
|---|---|---|
| INSTALL-01 | Resolved for this update | Owner-approved R3 cleanup exception passed scoped review; update completed with validated receipt and separate verification. Prior blocked packages remain retired. |
| K-01 | Accepted operating limitation; retained risk | Host-writable FAT plus Pi read-only access has no consistent-snapshot guarantee. Owner requires connected/writable operation; installed guards reduce detected failures only. No new small fix or repeated acknowledgement. |
| K-02 | Mitigation merged and installed; timing exclusions retained | Cooperative600s application budget and bounds passed scoped independent review; exact wall-clock closure remains outside contract. Implementation1/1 and review1/1 consumed; prior2/2 retained. See [proposal](HTTP-COOPERATIVE-PROPOSAL.md). |
| A-01 | Merged and installed; PR #3 | [Coordinator](../installer/payload/opt/cloudstick-storage/coordinator.py#L345) and [provisioner](../installer/provision.py#L289) reject redirects and close HTTPError responses. Direct protected-401/local-200 predicates and other gates remain. 38 worker passes/one skip; independent review accepted. Installed and selected-file verified at 2026-12-06T19:14:28.276619Z. |
| A-02 | Merged and installed; PR #3 | [ZIP response](../installer/payload/home/pi/cloudstick-direct-v2/server.py#L238) now marks response started before sending headers, avoiding a second response after caught header/stream errors. 41 worker methods passed; scoped independent review accepted. Installed and selected-file verified at 2026-12-06T19:14:28.276619Z. |
| R-01 | Low; reporting copy corrected | Removed the unconditional “nothing merged” phrase and stale branch/PR wording. Reporting text only, no backend/Pi logic changed. |

## Capabilities and verification gaps

- Current Backup V1 complete physical workflow/catalog state was not inspected. Historical disposable backup/restore and emergency copies remain completed evidence.
- Current reconstruction/activation integration and fresh-device commissioning remain unqualified. Disabled activation reference is separate from historical storage expansion.
- mtools has no installed query row and expected mcopy/mdir are absent. rsync/dosfstools are installed; expected administrative FAT tools exist despite unprivileged PATH omissions. No tool was installed/invoked.
- Full desktop transition imports uncaptured helpers. Fresh installer deliberately leaves privileged browser repair unprovisioned and Guardian/clock timers disabled by default; the reference device's timers are enabled. Actual deployed credentials were not inspected.
- Real captive-portal/failover and power-loss behavior remain specific gaps, not automatic tasks.
- Six protected files were not freshly hashed. Dated source/install receipts remain; no consumed export was reused or denied path retried.

## Closed work remains completed

The original 13 Pi-source fixes and 1 installer-tool correction remain done. Stage09's earlier redirect fix and individual-download response fix cover different branches from A-01/A-02. Partial guards are installed; no full HTTP budget is reset.

[Coverage](BASELINE.md), [current component status](PROJECT-STATUS.md), [test/history evidence](TESTING.md), [chronology](CHANGELOG.md).

<details>
<summary>Earlier dated findings and resolution snapshots</summary>

Pending/candidate descriptions below preserve their original dates. They are not a second current work queue.

# Open issues and missing evidence

## Provisional baseline accepted and merged — 2026-12-06T16:03:36.907218Z

The owner accepted the provisional source baseline with documented limitations and approved merging PR2. GitHub confirms merged commit3a3de898bb0e833a4635b32f47b51fab8bb66bd4 at2026-12-06T16:02:06Z; accepted head8cd1a598, normal merge preserves history. Main now contains the source, README and status. Main14closed/twoopen and separate qualification/capability gaps remain. No current-head checks at precheck; scoped local/independent evidence and historical bot-review limits retained. No Pi action, branch deletion, forcepush, protectionbypass, release or retryreset. This is owner acceptance of a provisional source baseline, not full production/hardware qualification.

Next: Use main and this status as the accepted provisional baseline. Await the owner's next bounded maintenance/development request; no automatic further changes or hardware operations.

## Normal individual and ZIP downloads verified — 2026-12-06T15:16:28.449595Z

Owner-authorized normal website check passed. The existing signed-in browser reloaded and Files/Diagnostics navigation worked without horizontal overflow at the tested desktop viewport. One individual PDF download completed with byte count matching its listing and expected PDF start/end markers. One-file ZIP completed, passed its CRC read, and contained bytes identical to the individual download. Both downloaded local test copies were removed. File names, contents and hashes are not published. No source/config/service/USB/network/auth changes or induced writes; ordinary bulk ZIP temporary staging only. The host did not expose mounted media for synthetic-fixture creation, so no host fixture was written or USB state changed. No original-host byte comparison, PDF semantic rendering, concurrent-write/interruption test or full hardware acceptance. Main14closed2open; installed mitigation reduces risk, no snapshot guarantee. Historical bot reviews retain original SHA scope; PR2 remains provisional, draft and unmerged.

Next: Owner reviews provisional PR2 for baseline disposition with documented remaining limitations. No further automatic code changes, repeat test loops, concurrent-write tests, USB state changes, backup/restoration or merge.

## Observed-change safeguards installed and verified — 2026-12-06T15:00:12.957896Z

Accepted source commitdd17fb4 is installed. Separate read-only verification at 2026-12-06T14:53:13.373751+00:00 confirms exact expected source SHA25682a10da761ae485d529cc70141f1b3223bced223f878c099fbf8d33e1ca88a6f, syntax, active/running website and expected unauthenticated HEAD401/authentication challenge. Deployment terminal exited0; retained output unavailable, mutation not replayed, protected backup not directly rechecked. USB remains connected/writable; no extra image/engine, gadget/refresh/network/auth changes. Individual downloads use one100ms selected-file sample and bounded read/change checks; finalchunk withheld on detectedfailure. Bulk keeps existingchecks and gives503 on detectedchange; no bulk quietwindow. Worker36tests passed; independent22methods+30memoryscenarios passed,4originalcases reproduced,14methodsblocked/28sandboxerrors. No actual USB-file download/live write/timing/hardware test. This reduces risk but gives no hostbusy/completion/snapshot guarantee. Main14closed2open; historicalbots not freshapproval; PR2draft/provisional/unmerged.

Next: Owner reviews completed safeguards and provisional draftPR2. Normal USB stays connected/writable; observe normal use without deliberately changing storage/services or inducing failures. Further implementation, hardware tests and merge need separate bounded decisions.

## Download safeguards accepted; installation awaiting authentication — 2026-12-06T14:51:25.525536Z

Observed-change safeguards passed fixed independent review and are published asdd17fb4 (exacttree1b008c63). Worker36tests passed; independently22methods+30memoryscenarios passed,4originalcases reproduced;14methodsblocked by unavailable temporary fixtures/28environment-error records. Pi installation awaits private sudo authentication in the existing terminal; no deployment success claimed. USB stays connected/writable; no extra image, engine or hostwrite pause. Single files get one100ms observation plus bounded transfer checks; bulk reuses existing checks with retry503. Main14closed2open; no fullsnapshot/wholeHTTP/hardware/merge acceptance or freshbotreview.

Next: Owner enters Pi password privately in Apply reviewed download safeguards terminal only while actual sudo prompt is active, then says Done. Coordinator reads result and verifies installed hash/website/HEAD401 without replaying mutation.

## Observed-change safeguard candidate — 2026-12-06T14:43:49.053852Z

Owner resolved the operating requirement: conventional USB stays connected and writable during normal operation. Local observed-change safeguards candidate (attempt1/2) adds one 100ms selected-file metadata observation and bounded individual reads, withholding the final advertised chunk on detected change. Pre-header failures return503; failures after headers abort without an appended error. Bulk retains existing traversal/ZIP staging/length/growth/size-time/CRC checks, returning503 for detected file changes, with no sampling wait. This is risk reduction only: unseen host buffering and cached/same-size changes remain possible; no quiet/completion/snapshot/integrity guarantee or USB-wide busy detector. Main board remains14 closed/2 open (writable-FAT consistency and whole-request HTTP duration). Candidate only, pending separate fixed independent review and deployment; no Pi/network/service/auth change, commit or push. Existing bot reviews remain prior-SHA evidence; no new CodeRabbit/Pullfrog acceptance.

Next: Coordinator obtains separate fixed independent review of the exact staged tree; no worker publication or deployment. Preserve previous exhausted HTTP2/2 and completed input-only1/1 budgets; this mitigation uses implementation attempt1of2.

## USB consistency requirement decision — 2026-12-06T14:28:21.694021Z

Existing-source assessment completed: Pi-local locks and read-only remounts do not exclude host writes; website/ZIP checks detect some changes but do not create a coherent snapshot. No safe small refresh-only fix under continuously writable/no-eject USB was established. Recommended requirement: host completes and safely releases storage, then a controlled exclusive reading window. Host support is unknown; cable-connected and continuously writable are different. See [architecture assessment](ARCHITECTURE.md#smallest-practical-direction-and-owner-decision). No code/Pi changes or tests this task, no observed-corruption claim. Main board14 closed/2 open; input mitigation remains installed. Existing bot reviews are historical; fixed Astrahigh assessment exited0. PR2 draft/provisional/unmerged.

Next: Owner decides whether trustworthy downloads may require a controlled exclusive reading window after the connected computer finishes saving and safely releases the drive. If continuous writing is mandatory, retain the limitation; no small refresh patch is justified.

## Input protection installed and verified — 2026-12-06T14:18:41.002361Z

The accepted15s header/body input mitigation (source commit3c01c6e) is installed on the Pi. Separate read-only verification at 2026-12-06T14:18:41.002361Z confirms exact expected source hash, syntax, active/running website and expected unauthenticated HEAD401 with authentication challenge. Private configuration preserved; no file-download or live slow-client test. Original rollout terminal output was unavailable after terminal host loss; installation was verified without replaying mutation. Protected code backup was not directly rechecked. Worker26 tests passed; independent reviewer22 passed/4 sandbox fixture errors, optional socket smoke sandbox-denied. Main board remains14 closed/2 open: whole-request HTTP duration and writable-FAT consistency. No fresh CodeRabbit/Pullfrog approval or hardware qualification. PR2 remains provisional, draft and unmerged.

Next: Owner reviews provisional draft PR2 and its two remaining limitations. No automatic further full-request deadline attempt, storage redesign, hardware test or merge.

## Input protection accepted; installation awaiting authentication — 2026-12-06T14:16:04.785345Z

Input-only protection independently accepted and published as 3c01c6eda094cfb782a2df6746a92e23578d2814. Reviewer22 tests passed,4 temporary-fixture environment errors; optional socket smoke denied by sandbox. Worker26 tests and owned socketpair smoke passed separately. The existing guarded website-only update is waiting at the Pi sudo prompt; deployment not yet verified. Public header/body reads each have15s absolute windows; auth, handlers and downloads remain uncapped. Main board stays14 closed/2 open; whole-request HTTP duration and writable-FAT consistency remain unresolved. Historical CodeRabbit/Pullfrog results do not approve this commit. No further source attempt, hardware work or merge authorized.

Next: Owner enters Pi sudo password privately in existing Apply reviewed website input protection terminal only while actual sudo prompt is active; coordinator reads deployment result, verifies website-only restart/hash/HEAD401 receipt and publishes final status. No new code attempt or approval expansion.

## Partial HTTP input mitigation candidate — 2026-12-06T14:05:35.640404Z

Owner-approved partial HTTP input mitigation candidate, attempt1/1: public request-line plus headers share one absolute15s window; public bulk body reads have a separate15s window. Raw socket refills use remaining time beneath one owned buffer. Idle15s and existing ZIP45+180 remain; auth, handlers and download lifetime are uncapped. Main findings remain14 fixed/2 open (HTTP overall and writable-FAT consistency). Original focused14:4 failures/10 passes; candidate14 plus baseline8/diagnostics3/provenance1 pass (26). Synthetic local evidence only; no Pi access/change, commit, push or hardware acceptance. Independent candidate review pending; CodeRabbit/Pullfrog prior-SHA results are historical.

Next: Coordinator obtains the separate fixed independent review of the staged input-only candidate; no second automatic implementation attempt. Publication and website update remain coordinator-owned after acceptance; no merge or hardware work.

## HTTP final implementation stopped safely — 2026-12-06T13:34:06.843255Z

Owner-approved600s/15s policy is **not implemented**. Sourceattempt2/2 produced no safecandidate and no application/test/payload changes. Virtualsubprocesspipe registration/authreader boundaries remain unresolved;12existingtestspass and2virtualdemonstrations are not deadlineacceptance. No newindependentreview, publicationofcode, website/Pi/network/service action. Bothsourceattemptsretainhistory; no automaticthird/reset. Ownerdispositiongate_5e435cbbf98e pending: provisionalbaselinewithknownlimitation orseparatelyscopedalternativeproposal. Main16: **13 Pi-source fixes + 1 localinstaller fix; 2 unresolved**.

## HTTP final source attempt safety stop — 2026-12-06T13:29:44.832057Z

Owner approved CD-HTTP-DEADLINE-SCOPE-20261206-R1 (600s total, 15s headers/body). Final source attempt2/2 stopped without application edits: a complete cancellation-safe implementation was not established. Virtual injection into local stdlib subprocess pipe acquisition before cleanup registration leaves two synthetic endpoints unowned; authentication also delegates to an unrestricted read_bytes read. Whole-call deferral is not a demonstrated bounded solution. These are unresolved implementation boundaries, not proof that the approved design is impossible. Baseline8/diagnostics3/provenance1 pass; payload verifier passes. No fixed candidate, independent review, bot review, Pi access/change or hardware acceptance. Main16 remains13 installed Pi-source fixes +1 local installer +2 open. No automatic third source attempt.

Next: Coordinator records final HTTP attempt2/2 safety stop and presents unresolved implementation boundaries to owner; no automatic third attempt, publication or website update.

## HTTP deadline safety assessment and duration decision — 2026-12-06T13:23:43.893053Z

No HTTP application edits. A wrapper-only asynchronous alarm can doubleclose a raw descriptor during ownership transfer; virtual reuse also demonstrates risk to the local-control thread. FixedAstrahigh/read-onlyassessment confirms broader cancellation-safe cleanup/traversal/child handling plus explicit duration policy is needed. Existing12tests pass; no fixedcandidate/hardwareclaim. [Bounded proposal](HTTP-DEADLINE-PROPOSAL.md): 600s total public request,15s headers/bodyread, existingidle15/ZIP45+180 preserved. Downloads >10minutes would abort cleanly. Owner gate_b8f3e85e9218 pending; finalsourceattempt2 remains unconsumed, no reset. Main16: **13 Pi-source fixes + 1 local installer fix; 2 open**.

## Guardian timing source installed — 2026-12-06T13:11:10.515922Z

Reviewed code `c08fd72` /5d770177 installed68a9controller, hash/syntaxPASS/ownermode preserved/protectedoriginal.140total/80trial/60reserve; full30activationwindow checkedafterstateI/O andatcommandadmission. Worker30passes; owner-authorizedfinalfixedreview22passes, no blockers. Earlierinterrupted1/BLOCKED2 and source2/2 retained, exceptionreview3consumed. No nmcli/curl/profile/settings/service/timertrigger/failover; nextnaturalinvocation source only. CooperativeOS/SD/NMlimits remainunqualified. Main16: **13 Pi-source fixes + 1 local installer fix; 2 open**.

## Guardian final correction — 2026-12-06T12:52:34.476973Z

Final Guardian budget correction, implementation2/2: target activation requires the full existing30s command allowance after state I/O and again at the command boundary. Five-second/millisecond/below30s windows defer with no activation or rollback command; helper cap cannot truncate target activation. Focused17 + selector4 + provenance1 + baseline8 =30 passes; verifier PASS. Expanded tests failed on first candidate (17 methods, five failures). Controller140/trial80/reserve60, Guardian150 and service240 unchanged. Candidate only, no Pi access/change or installation; main board remains13 fixed/3 open. Independent review2/2 (including interrupted1) exhausted; completed review blocked first candidate tree7bb513e97e968e80cbebc27ef4b7b69d667107f1. Correction needs independent review but no automatic third implementation or new review task bypass. No current-head bot, runtime or hardware acceptance.

Next: Coordinator presents the exact staged final correction and requests an explicit owner review-budget decision; stop automatic work, publication and installation pending that decision.


## Guardian rollback-budget candidate — 2026-12-06T12:41:05.677080Z

Guardian rollback-budget local candidate, attempt1/2: cooperative total140s, trial80s, rollback reserve60s (30s activation +20s active-identity verification +10s margin), under unchanged Guardian150s. Every trial subprocess uses remaining time; expired discovery stops without mutation. Failed/timeout/partially successful or exceptional target attempts restore previous identity with bounded commands and explicit rollback failure. Focused14 + selector4 + provenance1 + baseline8 =27 passes; verifier passes. Original focused14:4 pass,8 failures,2 errors; modeled slow path begins restoration at160s and completes at210s, crossing parent150s. No Pi access/change, network/service/config/endpoints, commit or push; candidate NOT installed or independently reviewed. Main16 remains12 Pi-source fixes +1 local tool fix +3 open. Scheduler/process termination/blocked filesystem I/O are not hard real-time guarantees; actual failover/hardware proof remains unqualified.

Next: Coordinator obtains separate fixed independent review of the exact staged candidate, then evaluates separately authorized publication/source update; no live failover or hardware qualification.

## Legacy recovery shared-lock source installed — 2026-12-06T12:36:05.920557Z

Reviewed code `c288ab0` /36c5f604 installedStage091f1f/coordinatorf9fa/backuppin1dfa/actualrestorepinf0b0. Fullcodepin/syntaxPASS, protectedoriginal4files, livepinformat/unrelatedentriesretained. Sharedlock/foreigntransaction/private-mount admission nowguardslegacy prepare/recover through finalverification. Worker40pass1skip; independent7pass/25temp-envrecords distinct. No actualprepare/recover/backuprestore/journal/image/service oractivation. Main16: **12 Pi-source fixes + 1 local installer fix; 3 open**.

## Maintenance responsiveness source installed — 2026-12-06T12:23:56.621255Z

Reviewed code `1760877` /b4099221 installedsourcec2998824, hash/syntaxPASS, originalownermode preserved/protectedbackup. Worker23passes, independent19passes/4baseline-temp-errors. One bounded job keeps requestloopavailable and prohibits overlap. No restart/socketactivation/livejob; sourceappliesnextnaturalstart, existingprocessversionunknown. Main16: **11 Pi-source fixes + 1 local installer fix; 4 open**.

## Maintenance responsiveness candidate — 2026-12-06T12:17:34.893990Z

Local maintenance responsiveness candidate, attempt1/2: one non-daemon repair thread, busy admission until thread completion, serialized state I/O and joined exit. Event-driven synthetic focused5 plus accepted-job6, baseline8, diagnostics3 and provenance1 pass (23 total); verifier passes. Original focused5 fails (3 failures, 2 errors). No Pi access/change, restart, installation, commit or push; runtime maintenance version remains unverified. Separate fixed independent review pending; main16 remains ten Pi-source fixes plus one local installer fix and five open.

Next: fixed independent review of the exact staged tree by coordinator. Focused command: `PYTHONDONTWRITEBYTECODE=1 python3 tests/test_maintenance_responsiveness.py`; shared fixture isolates actual auth load, fd3, sockets/select, commands, sleeps and memory state. Prior installed accepted-job source remains dated evidence; this candidate is not installed.

## Backup receipt ordering fix installed — 2026-12-06T12:12:54.805211Z

Reviewed code `b234775` /447eeb8f installedexecutor5ab79e99 and actualrestorepin4cda7c1c (reviewedJSONvalues, originalformat/otherentries retained). Code-pin hashes/syntaxPASS; protectedoriginalpair. Journalrecordsverificationbefore exposing receipt; recoverreportsarchiveverification and explicitly doesnotcheckpublication. Worker40passes, independentfocused7/provenance1passed with10tempfixtureerrors separately. No realbackup/restore/journal/image/service actions. Main16: **10 Pi-source fixes + 1 local installer fix; 5 open**.

## Backup receipt ordering final correction — 2026-12-06T12:06:23.716420Z

Final logical attempt2/2 retains journal-before-receipt ordering. Explicit recover retains RECOVERY_COMPLETE for service recovery, labels backup_verified as archive verification recorded, and states receipt publication not checked. Catalog/restore still require the actual receipt; no new journal fields or republishing. Seven focused memory tests cover true/false explicit recovery with no receipt inspection and a receipt visible before directory-sync failure: durable verification precedes visibility, outer main raises, owned recovery runs and no BACKUP_COMPLETE prints. Fresh selected suites: focused7, ownership6, backup8, restore6, provenance1, catalog4, baseline8 (40 passes); verifier/status/diff pass. Prior38 and original three ordering failures are historical attempt1 evidence. Candidate NOT installed; nine Pi-source fixes + one local installer fix + six open unchanged. No Pi/network/service/hardware, commit/push or external review in this task. Separate fixed independent review pending; no automatic third implementation attempt.

Next: coordinator obtains separate fixed independent review of the exact staged candidate, then evaluates separately authorized publication/source update; no merge or live backup/restore. Earlier entries below retain their original evidence limits.

## Backup receipt ordering candidate — 2026-12-06T12:03:01.282061Z

Backup receipt ordering candidate only, attempt1/2: durable BACKUP_VERIFIED archive-verification journal now precedes success receipt publication. Original focused5: three failures; candidate focused5, ownership6, backup8, restore6, provenance1, catalog4 and baseline8 all pass (38 total). Installer verifier/status/diff pass. Memory fixtures intercept device effects and model durable state independently. Receipt absence does not mean completed backup; no republishing workflow added. Separate fixed independent review pending; no Pi access/change, commit/push or real backup/restore. Main16 remains nine Pi-source fixes plus one local installer fix and six open; current candidate is not installed or qualified.

Next: coordinator obtains independent review of the exact staged tree. Earlier reviews retain their reviewed SHA limits; no new CodeRabbit/Pullfrog approval.

## Maintenance accepted-job source installed — 2026-12-06T11:59:57.066002Z

Reviewed code `7f3123b`, exacttree9e41685a, installed source9b4b6416 with hash/syntaxPASS, original owner/mode preserved and protected original backup. Worker18passes; independent14passes/4tempfixtureerrors, original six assertions reproduced. No restart/socketactivation/livejob; correction applies on next natural process start, existing process version unverified. Main16: **9 Pi-source fixes + 1 local installer fix, 6 open**. Blocking accept-loop still open.

## Maintenance accepted-job candidate — 2026-12-06T11:51:55.673241+00:00

Local attempt1/2: accepted jobs survive response send/connection-close errors and run once through the existing repair path. Focused6, baseline8, diagnostics3 and provenance1 pass (18 total); verifier PASS. Original send/close cases remain pending with zero repair commands; original suite has six failing assertions/subcases across three methods. Auth, sessions, rate limit and allowlists unchanged. No Pi/network/real maintenance, commit/push or hardware acceptance; eight Pi-installed plus one published local installer-tool fix and seven open remain unchanged. Independent review pending; older CodeRabbit/Pullfrog results retain their SHA limits. Base ccae8268bec6f26ec6d9978c81e74115bc4bb5ea on existing PR2 branch.

Next: coordinator evaluates exact staged tree and obtains separate fixed review before publication or separately authorized deployment. Separate blocking accept-loop issue remains open.


## Installer staged guidance accepted and published — 2026-12-06T11:48:49.189598Z

Code `1ef95e9` accepted at exact tree b8c4d3c. Staged package instructions now use included verifier/manifest and pinned public guidance; source README and payload/pins remain unchanged. Worker11passes/1rootskip; independent6passes/5tempfixtureerrors/1skip, integrity/status/provenance/diff PASS. **8 fixes installed on Pi + 1 local installer-tool fix; 7 open.** No Pi update, real installation or hardware qualification.

## Installer staged guidance candidate — 2026-12-06T11:44:57.838955Z

Stage now writes a dedicated package README with local verifier/manifest links and pinned public installation/testing guidance. Source installer README and payload/manifest/pins remain unchanged. Original regression: two escaping link subtest failures; candidate staging3, provisioner7 and provenance1 pass, one root-only fixture skipped. Payload verifier/status/diff checks pass. Local temporary-home fixtures only; no Pi, network, installation or publication. Main16 remains eight Pi-installed/eight open; one local installer-tool fix is separate. Independent review pending; prior reviews retain their SHA limits. Base 1d1eab92440736730c8897eeb10bbde81159e579, existing PR2 branch.

## Rollback durability fix installed — 2026-12-06T11:40:19.261257Z

Reviewed code `4e1ea08` installed with matching core/coordinator and backup/restore code pins. Source/pin hashes and syntax PASS; protected original code backup retained. Replay now repeats both necessary directory-sync barriers before success. Worker38passes/1rootskip; independent provenance1/checks passed, filesystem fixtures temp-blocked. No module execution, service actions or backup/restoration/image operations. Main list: **8 installed, 8 open**; hardware qualification remains separate.

## Rollback parent-sync durability candidate — 2026-12-06T11:34:23.911222Z

Local candidate only, attempt1/2 on verified base `bcd643a81fa188df4e1093c5260858cabb3d72b1`, existing PR2 branch. AFTER layout verification now precedes a directory durability barrier for candidate and rollback parents (one sync if shared), before final checkpoint. Sync failures propagate; replay reattempts the barrier. Identity/layout, atomic exchange and rollback protection remain in place. Original focused suite: four methods, eight failing subtests; candidate4 pass. Activation6, backup8, restore6, ownership6, provenance1, installer7 pass/1 root-only skip: **38 passes, 1 skip** total. Initial installer verification exposed the restore pin's nested backup-pin hash; corrected locally, dependent restore/provenance/installer checks rerun successfully.

No Pi access/change, real storage operations, network, commit/push or current-head CodeRabbit/Pullfrog claim. Independent review pending; seven installed/nine open remains unchanged. Original/export/deployed inventories and installed seven fixes retained. These synthetic namespace/failure tests do not establish power-loss or hardware acceptance. Next: coordinator evaluates exact staged candidate, then separate fixed review; any later installation requires a minimal coherent source/hash delta, never whole candidate pin files.


## Wi-Fi selector fix installed — 2026-12-06T11:31:04.385943Z

Independent review accepted code commit c2c31a8 / tree c8f77cfd. Installed source SHA256 `c2cba97b814cc94b3b81b5478d8fc23c22939d16b7ee3ed8098998bec24aa923`, syntax PASS, ownership/mode retained and protected original code backup. Four synthetic selector tests plus provenance1 independently pass; original has two expected failures. No scans, profile changes, module execution or service restart. Main tracked list: **7 installed, 9 open**. No hardware or failover qualification.

## Mode admission and HTTP-check fixes installed — 2026-12-06T11:08:05.412910+00:00

Reviewed1279bbe/843 mode guard and prior47dc HTTP fix installed with coherent five-file source/pin delta. SourceStage07=1248e6f0, Stage09=268c7d77, coordinator=6945bb27, backup pins=caaca89f; actual restore pins=9a90e745 (same reviewed JSON values, existing formatting retained). Pre/post all code-pin hashes and syntax PASS; protected originals retained. Zero service/import/journal/USB/network/backup/restore actions; restoration NOT activated. Worker34passes/1rootskip+9disposables; independent memory6groups+9virtual cases and provenance1/checks passed, focused filesystemfixtures temp-blocked. Main16:6installed,10open; next observation-only Wi-Fi candidate eligibility.


## Stage07 mode admission candidate — 2026-12-06T10:18:52.019183Z

Stage07 snapshot and load now share exactly the existing 0600/0644/0640/0444 whitelist. Original disposable fixtures accepted 0400/0440/0500 snapshots then refused load; candidate refuses before journaling or later service operations. Six focused tests cover all modes, unit metadata on refusal, symlink/type/groupwrite/owner/hardlink guards and zero later rehearsal/backup mutation callbacks. Ownership6, backup8, restore6, provenance1 and installer7 pass; one root-only installer fixture skipped (34 total passes). Stage07 disposable self-test passes9 partial-mask recovery cases; installer verify passes. Two initial focused fixture failures (owner mismatch rejected at workspace and hard-coded root owner) were corrected locally; final6pass. No application retry or prior budget reset.

Required candidate-only hash cascade: Stage07 → Stage09 dependency constant → coordinator constants → backup pins → restore pins, plus manifest/inventory candidate hashes. Stage09 HTTP body unchanged; original/export/deployed49 records unchanged. No full candidate manifest may be copied to the live system: installed legacy HTTP dependencies differ. Independent review pending; no current-head CodeRabbit/Pullfrog approval claimed. Last verified project SHA `9058840460ee18d845e85698e7cdb64311346f47`, existing PR2 branch; no network recheck/publication. Stage07 attempt1/2. No Pi access/change, systemd, network, real backup/restore or hardware qualification in this task. Live website398d/catalog6ad/executor6d/livepins3861 remain dated observations; current health unknown. Main16 remains4installed/1reviewed-candidate/11open pending review of this additional candidate.

Next: coordinator independently reviews the exact staged tree and then handles authorized publication and separately scoped coherent minimal code/pin update; no merge or recovery activation.


## Backup ownership guard installed — 2026-12-06T10:13:23.909904+00:00

Reviewed3c977a2/tree329cc989 installed as executorSHA256 `6d56d94eed3044ddea928a29002c425a67a2bb430cc64fcf2499a3ae30d937a8`; actual live pin manifest `3861e5c39b66ef2c121111365201434afcb44acce640c084ce7d2461d50c93c0` changes only matching executor entry, preserving other live dependencies. Protected original pair retained; syntax/JSON/hash verified. Zero service actions/imports/backup/restore/journal or image operations.36selected local passes; independent acceptance with memory-fixture6 and supplemental4 plusdiagnostics3/provenance1 passes, normalownership fixtures temp-blocked. Diagnostics auth fixture now intercepts actualread_bytes, runtimewebsiteunchanged. Main16:4installed,1candidate-only,11open; nextsourceissue Stage07 mode admission.


## Backup ownership candidate — 2026-12-06T10:04:30.999628Z

Backup automatic recovery now requires this invocation to have durably written PREPARING and the journal kind, operation ID and image identity to match. Synthetic original run: 6 tests, 5 failures (including identity subcases); candidate: ownership6, diagnostics3, baseline8, catalog4, provenance1, backup8 and restore6 all pass (36 total); installer verify passes. Diagnostics auth fixture now mocks read_bytes and asserts interception; website source unchanged. Local candidate only, independent fixed review pending; no new Pi access/change, publication or hardware acceptance. Backup attempt1/2 and diagnostics fixture attempt2/2; prior budgets unchanged.

Next: coordinator obtains independent fixed review of the exact staged tree, then handles authorized publication and separately scoped source update; never copy full candidate pin manifests onto Pi because recovery47dc and coordinator candidates may be uninstalled. No merge or actual backup/restore is authorized.

## Diagnostics fix applied to running website — 2026-12-06T10:00:55.286123+00:00

Reviewed1eebc00/f504tree installed as websiteSHA256 `398d9ec64c490822873a48c5694cf66ac835c9f1b5cf9b3b9f5179a85a635db7`; private settings/downloadfix retained, originalcodebackedup. Website-only restart verifiedactive/running and expectedunauthenticatedHEAD401; no rollback.16selectedlocaltests and4independentpasses; original3outagefailures reproduced synthetically. NoactualUSBoutage/full diagnosticssuite/filedownload orhardwaretest. Three main fixes installed; onecandidate-only and12open of16mainitems. Nonblockingtestauth read_bytes isolation cleanup queued with next scopedbackuptransactionownership fix.


## Diagnostics mount-gate candidate — 2026-12-06T09:52:02.263864Z

Root diagnostics now dispatches before the unchanged USB mount/shared-folder gate in the local candidate. Original source returns503 in three synthetic cases (missing mount, permission failure, mounted root with missing shared folder); candidate returns200 with17 JSON results and zero USB descriptor opens. Focused3, baseline8 (including8 download subcases), catalog4 and provenance1 pass:16 tests; payload verifier passes. Diagnostic commands and status/staleness logic unchanged; subprocess, HTTP and system reads mocked. Attempt1/2; prior budgets unchanged. No Pi access/change, commit, push or deployment in this task. Candidate has no independent approval yet; historical CodeRabbit/Pullfrog reviews retain their original SHA limits. Last verified local SHA3cd1538e154f556b8f4caccf36fb6db858e5d02a on rtariq2015/milestone-0-baseline, draft PR2; no remote recheck. Website download fix remains deployed a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da; catalog remains deployed6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24 from65b21f8; recovery47dc20f remains candidate-only. Dated49 original inventories remain historical; current device health unknown after snapshots. Next: coordinator obtains fixed independent review of the staged tree, then handles authorized publication and safe website update after acceptance; no merge or hardware qualification.


## Catalog atime fix installed — 2026-12-06T09:47:57.087595+00:00

Reviewed code commit65b21f8 (exact tree501e425) is installed on Pi as catalogSHA256 `6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24`.27selected local tests passed; fixed reviewer accepted with no blockers, independently mocked core behavior (5tests passed/22temp-environment errors in readonlysandbox). Original code backed up; syntax/hash and owner/mode verified. Zero service actions, module import or real backup/restoration; original/deployed inventory remains dated history. Access-time changes no longer falsely reject unchanged archives; real identity/content-metadata checks retained. Continue next recorded diagnostics mount-gate issue using synthetic tests.


## Catalog atime candidate — 2026-12-06T09:40:04.179183Z

Catalog atime defect reproduced deterministically (original focused suite: 3 passed, 1 failed) and fixed locally. Four focused tests pass, including atime-only verification, nine metadata mutations, wrong checksum and guards; baseline8/provenance1/backup8/restore6 also pass (27 total). Installer integrity verification passes. Candidate only, separate independent review/publication pending; no Pi access, real backup, restore or hardware tests. Website download deployment and its receipt remain unchanged; recovery HTTP remains candidate-only. Last verified local SHA64279e8; current candidate has no independent approval. Attempt1/2, prior budgets unchanged.

Next: coordinator obtains fixed independent review, then handles scoped publication; no merge or live catalog operation in this task.


## Download fix applied to running website — 2026-12-06T09:37:04.750818+00:00

Applied independently reviewed083be6d individual-download block to Pi. Installed file SHA256 `a61d8cfbd88642801daacc6b37ac9eb48662b48e9b74303d0d3c54b256d756da`; private settings/all other bytes preserved, original code backup protected on device. Website service alone restarted: active/running and expected unauthenticated loopback HEAD401 verified, no rollback. No real USB file download, image/network/auth/Guardian/recovery change or hardware qualification. Download response-corruption issue closed live; concurrent FAT consistency remains. Owner requests continued confirmed software fixes.


## Directory blocker fixed directly — 2026-12-06T09:29:39.393878+00:00

Owner-authorized check-and-fix identified website directory mode0775 and server mode0664. Removed only group-write bits and verified0755/0644 in the same trusted SSH command; owners retained. Pi modified only for these two permission bits. No source changes, service restart, deployment, USB/network/auth change or custom-helper work. Direct task completed; no application tests needed for a permission-only change. Earlier no-Pi-change entries are historical. Application fixes remain undeployed; baseline provisional.


## Fresh preflight: authenticated, directory refusal — 2026-12-06T09:22:49.575117+00:00

The approved read-only check reached its effective-root parent-directory stage, confirming authentication succeeded. It stopped with `remote-error:parents:unsafe-parent:unknown`; exact ancestor/condition is not exported. No successful metadata result or deployment readiness. One invocation consumed; no retry/reset. No file replacement, permission change or service restart. Next is a separately bounded read-only ancestor metadata assessment, not password re-entry or automatic permission repair.


## Result-format repair accepted — 2026-12-06T04:18:24.369505+00:00

Format R2 helper passed24 offline tests and final fixed review:22independent passes/2read-only temporary-fixture errors. Digest `e9d76df9649c13931df09d6f74b7db86934ba7fa23cfec8e04b05fcfa092707d`. No scoped blockers to ONE fresh read-only preflight after exact owner approval. Success uses stdout only after snapshot; malformed reserved controls reject and safe fixed error stages replace masking. No new Pi connection, deployment or restart. Previous receipts/counters remain; format implementation/review2/2 complete. Task task_93f9ee99c54f is gated by gate_f5f30c1706bc; proposed limit600seconds/16KiB,zero retries.


## Corrected replacement preflight failed — 2026-12-06T04:01:29.834156+00:00

The approved one-shot read-only replacement displayed its fixed password marker, then returned `malformed-result:preflight` and no metadata result. The terminal returned to the shell. This does not establish an incorrect password or authentication rejection. Underlying cause is unknown. No file replacement, service restart or deployment occurred. Preserve both consumed invocation receipts; no retry or automatic further repair within exhausted preparation/review budgets. Next: separately bounded reassessment of result/error framing before another proposed invocation.


## Corrected password handoff accepted — 2026-12-06T03:58:13.282474+00:00

The separate owner-approved handoff repair completed within implementation2/2 and review2/2.15 offline fake tests passed. Final fixed reviewer accepted corrected R2 for ONE replacement read-only check; its run had13passes/2read-only-temp fixture errors, with both bodies inspected. Digest: `8c8d58a24fc597f4fb9df435371ea94b2627164ecfac42d7f75e89f0cd6a5091`. Remote program, delta and trusted transport are byte-identical to handoff R1; only local prompt timing changed in the correction. Exact successor approval is pending; prior conditional R1 approval was for rejected pins and no invocation occurred. No replacement Pi access, file changes or restart. No deployment/hardware acceptance.


## Read-only deployment preflight failed — 2026-12-06T03:41:12.679149+00:00

The owner-approved R2 invocation returned a generic failure and no allowlisted metadata result. The exact cause is unknown because detailed output was suppressed. The one-shot authorization is consumed; no retry or counter reset. Reopening the existing terminal did not rerun it. No website file replacement or service restart occurred; neither fix is deployed. Next: bounded reassessment of authentication/prompt handoff and failure reporting before any proposed successor. Preparation/review budgets remain2/2.


## Website deployment preparation — 2026-12-06T03:16:26.887079+00:00

Website-only R2 package passed14 offline fake tests. Final fixed read-only reviewer accepted its exact pinned transport for ONE READ-ONLY PREFLIGHT, independently reran3 correction tests, and found no blockers to requesting that approval. Package digest: `05363e1cd5eafdde9aab425491293eda733bdc462bfcb23cecd3201f89d4ab7d`. No Pi access, file replacement or service restart occurred. Live prerequisites remain unknown. Recovery-related deployment is excluded. Exact preflight approval is pending; this is not deployment readiness. Preparation/review2/2; no prior budget reset.


## 2026-12-06T02:49:43Z — Recovery HTTP review accepted; candidate only

The fixed independent reviewer accepted commit 47dc20f3ef147dfdf3e3ce7a1227a03f5ba2c690 (tree 6d367b471db8d293d375354f65c20116947f15f0) with no scoped blockers. Exact protected401/local200 behavior, closed error responses, redirect rejection, unchanged recovery guards and transitive hashes were verified. Selected local tests:27passes;no live recovery/hardware claim. Earlier download fix retained. Final coordinator receipt is factual reporting after the reviewed code tree; no extra review cycle. Candidate NOT deployed. Current bounded task ends at draftPR publication/owner review; earlier pending-review notes below are historical.

## 2026-12-06T02:41:41Z — Bounded legacy recovery HTTP candidate

Local Stage09 requires exactly 8091/401 and 8092/200, closes HTTPError responses and refuses redirects. Focused 4 tests (21 endpoint/transport subcases plus journal-failure test), baseline 8, provenance 1, backup 8, restore 6: 27 passed; installer verify PASS. Original focused run: 18 failures/1 error across 4 methods, valid401 rejected and error responses unclosed; missing-handler assertion caused the error. Initial pin refresh used wrong file_backup variant; verifier caught it, corrected to release-local mapping and dependent checks rerun. No live/privileged tests. Original export/deployed hashes and website fix unchanged. Attempt 1/2; independent review/publication pending with coordinator. Candidate NOT deployed; no hardware acceptance. Next: coordinator obtains fixed read-only review, then publishes only after acceptance.

## 2026-12-06T02:25:35Z — Bounded download fix: local candidate only

Post-header individual-download error corruption is addressed locally under the owner-approved bounded task, attempt 1/2; independent review accepted exact fix commit 083be6d with no blocking findings. Pre-header source preparation can return 503; once headers may start, failure closes the connection without appending an error response. Concurrent writable-FAT/snapshot and all unrelated inherited findings remain unresolved. Historical review findings below describe the recovered baseline, not acceptance of this candidate.

Updated: **2026-12-06T01:54:58Z (UTC)**. Milestone0; source access blocker closed, overall baseline provisional.
All49 inventoried original source hashes are confirmed across two dated collections;
new6alsoequalpubliccandidate. See [source evidence](DEPLOYED-BASELINE.md),
[current status](PROJECT-STATUS.md) and [next owner decision](NEXT-STEPS.md).
No new source fixes, hardware acceptance or merge is implied. Private read exception
was consumed once; no further protected access is authorized.

1. **Integrity:** host-writable FAT + Pi read-only view has no snapshot guarantee.
   Pi locks cannot serialize host writes. Safe Eject/exclusive acquisition remains
   necessary; uninterrupted acquisition is not qualified.
2. **Provenance access gap CLOSED:**49 inventoried selected-original hashes now
   confirmed across two dated collections;five rollback references retained.
   No whole-host/atomic snapshot or installed-release guarantee. Historical/helper
   gaps remain below; raw variants remain private.
3. **Hardware:** fresh install, physical 16 GiB backup/restoration, interrupted live
   activation, full desktop transition and captive portal recovery remain pending.
4. **Resources:** single-threaded HTTP, PBKDF2, ZIP staging and diagnostics contend
   on a 512 MiB class device. Historical memory/disk figures are not current budgets.
5. **Coverage:** root-only installer fixture skipped; maintenance socket/polkit,
   authenticated file downloads and complete probe freshness rendering unqualified.
   Bounded safe-page observation and one operational17/17 suite are separately dated,
   not full file/accessibility/performance/hardware qualification.
6. **Inventory:** implemented backup catalog is not actual production backup or
   independent verification. A dated browser observation displayed zero published inventory records;
   no independent integrity scan or successful current production backup was verified.
7. **Retry:** GET waits at most two seconds for mount visibility; bulk historically
   has no retry. This behavior is preserved, not represented as a universal fix.
8. **Source completeness:** original handoff/start/import script absent; nested
   historical development archive retained privately and not recursively imported.
   Third-party versions are not locked by first-party checksum manifests.

No automatic fixes of these broader issues are authorized by baseline recovery.

## Confirmed inherited deployment blockers

Paths below are relative to `installer/payload/`. These behaviors are retained;
attempt 2 changes documentation and provenance, not the legacy execution paths.

| Severity | Source evidence | Effect and future disposition |
|---|---|---|
| High: integrity | `usr/local/sbin/cloudstick-direct-refresh:20` mounts the host-writable image; `home/pi/cloudstick-direct-v2/server.py:814` streams a single download without the bulk path's size/change checks | Stale/incomplete data may appear successfully downloaded; neither bulk checks nor Pi locks create a consistent FAT snapshot. Retain Safe Eject/exclusive acquisition and deployment prohibition; future integrity design needs separate scope. |
| Medium: legacy recovery | `opt/cloudstick-storage/CloudStick_Storage_Stage09.py:76` opens both listeners and requires 200 | Protected 8091 correctly returns unauthenticated 401, causing completion verification to fail after restoration; newer `coordinator.py` handles 401. Reviewed HTTP source fix47dc20f now installed in Stage09=268c7d77 with coherent hashes; no restoration activation or physical qualification. |
| Medium: catalog verification | `opt/cloudstick-storage/backup_catalog.py:104` compares entire before/after `os.stat_result` values | Reproduced with deterministic synthetic fstat; local fix excludes atime and checks identity, mode, links, ownership, size and nanosecond mtime/ctime. Fixed, independently accepted and installed as65b21f8/6ad95d95; no real backup qualification. |
| Medium: availability | `home/pi/cloudstick-direct-v2/server.py:24` uses a socket timeout; `server.py:1043` constructs a single-threaded public HTTPServer | No absolute request deadline: slow clients, ZIP work and diagnostics can monopolize service. Record resource limits and qualify separately; no redesign in consolidation. |

Known capability gaps: `opt/cloudstick/desktop_mode.py:146` imports uncaptured
legacy installer helpers, although the startup guard is independent. Browser
repair authorization is deliberately unprovisioned. Default commissioning leaves
Guardian/clock timers off while backup readiness requires them and Tailscale;
`opt/cloudstick-storage/storage_core.py:298` requires rsync. See
[precise prerequisite warnings](INSTALLATION.md) and [review disposition](REVIEW.md).
These are installer/default-source caveats: deployed Guardian/clock timers are
enabled, and deployed maintenance authorization has not been inspected. Package
metadata found no installed `mtools` package; optional command availability and
fresh-device dependency qualification remain separate from source presence.

## Subsequent external review

CodeRabbit and Pullfrog both completed reviews of baseline commit `a4ff665`.
CodeRabbit reported eight Major, 21 Minor and one nitpick; Pullfrog confirmed
many overlaps and reported reproducing 35 passes/one skip. Its run succeeded,
but its separate approval check failed for outstanding feedback. Do not interpret
run success as code approval. Findings include backup transaction ownership and
locking, recovery durability, Guardian rollback budgets, maintenance queue/session
handling, and post-header download errors. They remain unmodified and need a new
bounded fix package with focused regressions. Severity depends on consequences and
reachability; opt-in or rare paths are not automatically low impact. See [reviews](REVIEW.md).

## Website presentation proposals retained

W1–W7 in the [external observation report](EXTERNAL-WEBSITE-REVIEW.md) concern
remote action restrictions, freshness/not-loaded states, browser-only read access,
full diagnostic-suite cost, UI/component version labels and local-context help.
No implementation is authorized by the report. Prior ChatGPT/Pullfrog advice remains
bound to its evidence; mobile storage/menu observation is limited to the tested viewport.

## Wi-Fi ambiguous profile eligibility (local candidate)

Selector membership previously ranked ambiguous stronger SSIDs ahead of valid weaker ones despite controller refusal. Local candidate requires exactly one enabled Wi-Fi profile; focused synthetic tests reproduce two original failures and pass four cases after correction. Independent review/deployment pending; this remains one of ten open items with six installed fixes. No live network or switching qualification.


## Legacy shared-operation guard candidate — 2026-12-06T12:28:37.174503Z

Legacy shared-operation guard candidate (attempt 1/2): Stage09 prepare/recover now reuse protected coordinator operation_lock and require_idle, reject foreign unfinished/unknown journals and private backup mounts, and hold shared lock through internal restoration/final verification. Six focused synthetic tests pass, plus HTTP4/backup8/restore6/baseline8/provenance1/installer7; 40 passed, one root-only installer skip. Payload verifier passes. Candidate only; separate independent review pending. No Pi access/change, activation, hardware acceptance, commit or push. Main16 remains11 installed source fixes +1 local installer fix +4 open pending acceptance.

Next: coordinator obtains separate fixed independent review of the staged tree; publication/live changes remain outside this worker task.


## HTTP deadline safety assessment — 2026-12-06T13:14:17.620083+00:00

Attempt1/2 stopped without application edits. The actual public wrapper accepted a modeled320-second request with10-second progress gaps; this is synthetic control flow, not a real socket timing result. Injecting a BaseException at the existing root ownership handoff registers the same FD for two closes. Other acquisition/cleanup windows need cancellation-safe design before an asynchronous alarm is suitable. No candidate, deployment, new bot review or hardware acceptance. Main16 remains13 installed source fixes +1 local installer +2 open. Baseline8/diagnostics3/provenance1 pass; payload verifier/status/diff pass. Verified base4f58209757d501304927409f6dc2350224dc8820, existing PR2 branch; no remote recheck. No Pi access/change in this task.

Next: coordinator reassesses the smallest cancellation-safe ownership change before attempt2/2; no naive alarm wrapper publication.

</details>


## CD-PDI local preparation — 2026-12-07T01:42:58.671722Z

ShellCheck0.12.0 and Bats1.14.0 are installed in the retained native prefix, configured explicitly for this topic checkout and functionally verified in fresh processes. Bats9 synthetic contracts remain unchanged; they do not implement or validate an installer. Eleven tooling tests and six focused private collector/comparison tests pass. Initial tooling run found the checkout browser binding absent (10pass/1fail); reusing the existing approved browser cache resolved it, then11passed, without download. Previous five-tool guards/configuration remain; global configuration allowlist hashes unchanged.

Prepared private fixed49path hash/shallow-metadata/health package; no source export, app import/execution, privileged operation or live collection. Dated installed hashes are references, never current health. Exact GitHub main SHA/file comparison awaits coordinator read-only verification. Fleet1.5.1 required safe Pi integration unsupported per fixed architecture assessment; no Fleet config/pairing or adapter added. Independent review pending; no commit/push/merge. Gitleaks removed from active roadmap by owner; retained inactive privately, never invoked or made a publication gate. Existing installer roadmap remains proposed and unimplemented.

Next: coordinator independently reviews exact staged tree and private package; resolves GitHub main comparison, then considers bounded read-only collection under current milestone authority.

## 2026-12-07T03:54:57.280220+00:00 — Deployed-System Intelligence local candidate

Local tooling/tests and index-selection rules prepared against PR6baseaeff4085.
38dated and5historical public-equal blobs reconstructed;6excluded.
No new Pi access or application/installer edits. Independent review, bounded transport
adapter and exact metadata-package approval remain coordinator work. See
[coverage and limits](DEPLOYED-SYSTEM-INTELLIGENCE.md). Prior reports below retain
their historical scope; no new bot/independent approval or publication is claimed.

## 2026-12-07T04:01:13.164200Z — DSI preparation dependencies completed locally

Tentative metadata categorization now excludes exact original49paths from additional
counts; names/contents stay private and categories never establish source eligibility.
Private pinned one-shot adapter reuses accepted drain/resolver, verifies offline,
and consumes a receipt before any connection; no live operation occurred.
9metadata and9adapter tests passed; initial9results and unchanged snapshot/index
evidence retained. Coordinator independent review and exact owner package approval
are next; no publication/SSH/auth probe, source export, app/installer change or retry reset.
The initial Trail background-upkeep uncertainty remains. See
[coverage](DEPLOYED-SYSTEM-INTELLIGENCE.md).

## 2026-12-07T04:11:18.936985Z — DSI review1 blocked; correction2 awaits final review

Review1/2 BLOCKED exact tree9d898d9badf7f5fbea128830d80e997926d55f83 and R2package
for swallowed deadline and detected-entry-change success propagation. Correction2/2
propagates deadline to main failure and preserves changed/unavailable root states.
7new regression methods passed, including10deadline-phase subcases and original-defect
reproductions; previous adapter/snapshot/index evidence reused. R3package and corrected
candidate await coordinator review2/2; no third automatic cycle or owner execution
approval implied. No source export, Pi/socket/auth operation, publication or app/installer
change. Snapshot43 remains mixed-date public reconstruction; initial Trail upkeep
uncertainty retained. See [scope and limits](DEPLOYED-SYSTEM-INTELLIGENCE.md).

## 2026-12-07T05:06:04.306149Z — Maximum safely eligible LOCAL historical view44

Added only the already-identified old public maintenance blob with per-file commit/date;
existing43source bytes preserved.44public mappings=38dated+6historical;5deployed variants
excluded. One necessary refresh passed:25Python files/312nodes/967edges;19nonparsed
counterparts present. Freshness, six maintenance functions/nine imports/caller relations
and existing backup query verified; prior tests reused, no broad tests/scanners.
Current-device coverage remains partial; unknown28regular/fourdirs and2tentative caches
stay ineligible. Stopped checksum preparation stays stopped; no Pi/auth/network/source
export or app/tool/test edits. Coordinator verify provenance/reporting, then requested
read-only Ruff/Bandit assessment; no fixes/installer implementation inferred.
See [coverage](COVERAGE-MATRIX.md) and [planning-only3component proposal](SOURCE-ACQUISITION-PROPOSAL.md).

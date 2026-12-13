# CloudStick Direct preview2 qualification

Updated 2026-12-12T15:19:26.540755Z. Product **0.7.0-preview.2**, Debian component **0.7.0~rc2**.
Published source `5c75d28abc619eb63ada75dc7a1c41d4cf7e463e`. [Download](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.2) · [Install/update](PRODUCT-RELEASE.md) · [Consolidation](PRODUCT-CONSOLIDATION.md).

## What changed

Shared Fluent controls and Light/Dark/Follow System themes now cover the existing Manager pages. Home offers clear installation, device, backup, diagnostics and update actions. SD setup has one product selection, essential preferences, explicit target/administrator review, actual preparation and safe-eject progress, and resume-after-boot guidance. Technical details remain expandable. Compact keyboard focus and Continue visibility were corrected using actual Qt tests.

Guided fixed account actions reuse existing protected Tailscale/Filen helpers. Private folder creation and separately authorized public website setup preserve existing accounts/history. Diagnostics distinguish healthy readings, failed/unavailable checks, recorded commissioning and functions not tested. Sanitized reports exclude credentials, tokens, private keys, account/device addresses, logs and file contents. No generic repair or chatbot was added.

The product manifest binds the desktop, original admitted Pi core and matched account runtime. The Pi performs native installation after boot; no ARM scripts run on the laptop. Desktop updates use explicit OS package-manager authorization, verified files, private preference snapshots and no-replay interruption review. Laptop updates never update or restart a Pi.

## Confirmed defects corrected

| Finding | Correction / evidence |
|---|---|
| Local-only website origin blocked strict public setup | Separately consented, backed-up exact origin preparation; incomplete recovery blocks both console and SSH |
| Disconnected candidate choices | One compatible product manifest; original core admission unchanged |
| GNU/PAX/control archive compatibility and dpkg cleanup metadata | Standard data-only archive handling, exact inventory, ownership/modes, hook/path rejection and real package bytes |
| Repeated update after cancellation collided with backup | Exclusive per-attempt snapshots recorded/validated in claim; earlier attempts preserved |
| Setup shortcut bypassed laptop recovery exclusion | Updates precedence plus SD/monitor/Files/Terminal backend guards; actual blocked dispatch regression |
| Compact navigation/focus and Fluent dialog sizing | Actual Qt controls, focus and viewport assertions |
| GitHub normalized tilde filenames | Exact canonical-or-normalized asset binding, ambiguity rejection, canonical staged filename and SHA/core pins retained; portable output names/SHA256SUMS |

The first comprehensive Astra review verified40pins and the213-file rc1 artifact, identifying two P2 recovery findings. Fixed Luna delta review verified19pins and accepted both corrections. A subsequent bounded Luna source review accepted the actual GitHub naming correction; its local-artifact inspection limitation is retained. Coordinator exact-artifact and public-download checks provide separate byte evidence. This is scoped source review, not whole historical branch or hardware certification.

## Actual validation

| Check | Result / limit |
|---|---|
| Qt update states / retry / recovery |13passed; disposable native installer mocked |
| Actual Qt integrated product-to-synthetic-SD / consent / compact / recovery flows |5passed |
| Existing installation wizard |62passed after recovery correction |
| Files GUI |33passed; two native popup-traversal crashes retained in evidence, test-only lookup correction2/2 preserves interaction assertions |
| Fluent / scaling |5passed plus same5 at150%; actual captures include1280×900 and720×600 |
| Manager |20passed before small recovery guard; guarded flow checked by integrated regression |
| Product / GitHub transport |31passed+21subtests, including normalized/foreign/ambiguous asset names |
| Broad account/native SD qualification |89passed,1root/native-controlskip,54subtests earlier; native operations mocked |
| Final preview2 artifact workflows |20passed+9subtests using actual newpackage bytes |
| Package |213exactfiles, rootownership/safemodes/inertcontrols, headless/Qtimports;47originalpayloadfiles unchanged |
| Public release |All6assetnames/sizes/digests match localoutputs; productionclient selected/resolved/revalidated and independently downloaded both actualpackages with SHA256PASS |
| Read-only scanners |Nonclean selected production scope; noMEDIUM/HIGHBandit, not security certification |
| Offline browser |2sandboxedviewports, nooverflow/unexpectedrequests/pageerrors; existing browser cache reused |

[Light](screenshots/product-preview-1/light-1280-home.png) · [Dark](screenshots/product-preview-1/dark-1280-home.png) · [Compact setup](screenshots/product-preview-1/dark-720-settings.png) · [Capture hashes](screenshots/product-preview-1/captures.json). These are actual Qt with synthetic data, not device success. Final captures assert effectiveFluentWinUI3 after every load; earlier A/B captures did not. They precede the preview2 packaging-only correction; design unchanged.

## Release and approval

Package `cloudstick-installer_0.7.0.rc2_all.deb`,407828bytes. SHA-256 `876078f836a790c5e1940aa3746120689f9da6782ec6d4b2b02801c633b7ea39`. The manifest/staged Debian filename retains `~rc2`; GitHub asset uses `.rc2`. Preview1 remains historical with a download warning. The preview2 release is mutable (`immutable:false`); `gh release verify` reports no attestations. Checksums do not independently authenticate the publisher. No unattended privileged mode is enabled.

PR12 remains OPEN DRAFT to main, not merged. At published source there are0checkruns/0statuscontexts, combinedpending,0formalreviews; only a historicalCodeRabbitdraftskip, no current-head bot approval. Pullfrog was not invoked. Final reporting-only head evidence is in PR metadata.

**Not installed:** Candidate7 remains on the qualification laptop; neither Pi nor SD card was changed. Next approval is laptop-only installation of the exact package above, private settings/previous-package recovery preservation, installed-file verification and launch. No Pi/card/account/Funnel operation is included.

## Remaining limits

Existing Linuxx86_64 Python3.12/PySide6/Qt6.12.1 is required and remembered after successful launch; it is not bundled and fresh-laptop runtime deployment/Windows packaging are unqualified. Native authentication and administrator prompts remain interactive. New-preview actual SD/boot/account/update recovery is not physically qualified. Historical synthetic USB/website/Filen transfers after reboot and Wi-Fi restoration remain dated evidence. Queued-offline files, live mount-loss, power loss, large data and optional Files/history improvements remain unqualified/deferred. Original working CloudStick remains untouched. This is a development preview, not complete production acceptance.

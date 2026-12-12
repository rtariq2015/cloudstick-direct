# Bounded product consolidation

One assessment of the approved Fluent product task, using existing source, accepted evidence and disposable workflows. No new live device evidence was collected.

| Area | Confirmed result | Remaining boundary |
|---|---|---|
| Qt frontend/navigation | Shared typography/controls/themes; all existing pages retained; actual Fluent captures; compact sticky navigation and keyboard reveal corrected | Native runtime is existing qualified Linux Qt6.12.1, not bundled |
| SSH/backend/accounts | Existing pinned transport; fixed Tailscale/Filen/public actions; preserve accounts/history; native protected prompts | New helper deployment and account effects require separate approval |
| SD/first boot | Existing hybrid architecture retained; exact core pins; schema3 matched helper installed natively after core commissioning | New-preview actual SD/boot qualification pending; no reprepare performed |
| Archive/package safety | Standard GNU/PAX data-only admission; fixed inventory, modes, ownership, SHA; reject hooks and unrelated dpkg cleanup paths | Disposable native dpkg mocked; real package readback/installed Candidate7 metadata inspected read-only |
| Website/Tailscale | Source-confirmed local-only origin mismatch fixed through separately consented backed-up migration; recovery guard shared by console and SSH | Public exposure optional; no live Funnel change |
| USB/storage/Filen |47original payloads unchanged; independent native backup and strict mount/image checks reused | Prior physical tests dated; no new image/USB/cloud changes |
| Files/configuration | Existing scoped operations/registry/preferences; update snapshots with private settings preservation | Historical chooser/history limitations deferred |
| Diagnostics/services | Fixed selected-device readings; healthy/failed/unavailable/not-tested; allowlisted sanitized export; historical completion receipt | Service status/receipt never proves file transfer, live integrity or full acceptance; no generic repair |
| Versions/updates | One public preview identity, strict compatible manifest, actual installed version, background checks/optional downloads, explicit native OS update/recovery | No unattended privileged updates, bundled runtime or qualified live update recovery |

Important corrections include the interrupted-origin console bypass (B correction1/2), native package control archive admission (C1/2), standard systemd @ filenames in dpkg metadata (C1/2), atomic preference recovery (C1/2), real compact focus/navigation (C1/2), and native Fluent dialog sizing (C1/2). Earlier exhausted counters remain preserved. No stable payload rewrite or new framework was introduced.

Focused evidence is in [structured status](PROJECT-STATUS.json), [release instructions](PRODUCT-RELEASE.md) and [actual captures](screenshots/product-preview-1/captures.json). The first comprehensive independent Astra review verified all40pins and the exact213-file rc1 package, and found two P2 recovery defects. Per-attempt backup directories now preserve previous attempts; Setup/recovery precedence and backend operation gates prevent dispatch during pending update recovery. Focused tests pass (13updates,5actualGUIflows,62wizard,7desktoprecovery+2subtests). Final fixed Luna delta review PASS19pins at81f2e38; no remaining important finding in that scope. Local current Python scans are nonclean (60Ruff,21LOWBandit, no MEDIUM/HIGH in selected scope), not a security certification.

Existing physical results cover synthetic USB/website and independent Filen downloads after reboot and Wi-Fi restoration. Queued-offline files, mount loss, power loss, large data, new-preview physical provisioning and privileged update recovery are not accepted. Optional cosmetics, generic repairs, runtime hot-switching and unrelated rewrites are deferred. Original working CloudStick and current laptop installation remain unchanged by this task.

The current33 Files tests pass after a bounded test-harness lookup correction: the original recursive whole-window lookup crashed twice on transient popup objects. QObject popup lookup and stable content lookup preserve all original interaction assertions. This is not evidence of a general native-memory guarantee.

Actual preview1 publication exposed GitHub tilde-to-dot asset naming: bytes matched but the production downloader rejected the missing canonical asset. Preview2 correction1/2 accepts only canonical or exact known-normalized names, rejects both/foreign aliases and preserves manifest, staged filename and checksum/core pins. The builder emits portable asset names with matching SHA256SUMS. New actual package version is0.7.0~rc2; preview1 remains historical, not relabeled. Corrected31product/GitHub tests with21subtests pass; final preview2 package and bounded source review passed; actual public production-client download of both packages and all6public asset digest comparisons passed. See [final qualification](PRODUCT-QUALIFICATION.md).

## GUI-first workflow review

The [working rules](../AGENTS.md#gui-first-product-operations) make button-driven workflows an ongoing release requirement. This follow-up keeps the published Preview 2 compatibility contract and adds the following behavior on the development branch.

| Area | Normal controls and established boundaries |
|---|---|
| Installation and recovery | Download and verify, scan and inspect the selected card, review, prepare, eject, and return to Account setup after boot. Card or update outcomes that need review keep their existing recovery controls. The legacy physical-console route lives under Advanced. |
| Devices and storage | Devices opens the enrollment wizard with a button to discover local services. Independently verify the host key before connecting. Compatibility, SD validation, remote folder browsing, and monitored USB/storage checks use the existing fixed operations. |
| Accounts and website | Account setup opens directly from Installation or Backup. The selected device and route are captured in each action's consent. Use the browser button when the native Tailscale CLI requests sign-in. Filen account, MFA, folder confirmation, upload approval, and the public website confirmation use existing protected prompts in Manager. |
| Services | The supported manual website restart is available only with an active website reading, explicit route and existing SSH key. Review the named device before dispatch. The fixed helper checks for the local password challenge after restarting. Any other service is read-only in Manager. |
| Diagnostics and repair | Run diagnostics checks the selected device. A confirmed Tailscale sign-out offers a button to review and connect. Finished guided sessions offer to run the same independent diagnostics against the original saved identity. An unknown restart or storage outcome requires review. |
| Support and updates | Export writes the existing sanitized report locally. Updates keep verified downloads, the operating system's administrator approval, and interrupted-update recovery. Unsupported actions retain visible explanations. |

The browser action accepts only the official Tailscale login path from the fixed sign-in session, requires a click, and does not add the URL to reports or settings. See [Tailscale's Pi guide](https://tailscale.com/learn/how-to-ssh-into-a-raspberry-pi). Filen remains on the native interactive flow for password and MFA. This change does not collect secrets in a new form or pass credentials through command arguments. See [Filen CLI options](https://docs.filen.io/docs/cli-rs/usage/).

The test environments use synthetic data and mocked device operations. Live account authentication, actual protected website restart, and the newest application installation still require separate qualification. The review covers available workflow controls and known entry points, not a visual inspection of every state or all third-party dialogs.

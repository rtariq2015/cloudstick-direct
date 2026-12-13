# CloudStick Direct

**USB storage, protected remote access and automatic cloud backup.**

CloudStick Direct turns a Raspberry Pi Zero 2 W into conventional writable USB storage with authenticated, read-only browser access. The computer saves normally; authorized users browse and download individual files or ZIPs without client software.

[Current status](docs/PROJECT-STATUS.md) · [Already done](docs/PROJECT-STATUS.md#completed-work-and-component-status) · [Focus next](docs/NEXT-STEPS.md) · [Known limits](docs/KNOWN-ISSUES.md)

## Download CloudStick Direct preview

[**CloudStick Direct 0.7.0-preview.7**](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.7) combines the Fluent desktop Manager, guided accounts and compatible SD-card setup under one product version. This development prerelease predates the [graphical account changes on the Manager branch](docs/GUI-INTEGRATION.md#manager-account-setup). Those require matching device software.

[Install and update](docs/PRODUCT-RELEASE.md) · [Qualification and limitations](docs/PRODUCT-QUALIFICATION.md) · [Actual Light/Dark captures](docs/screenshots/product-preview-1/captures.json)

![CloudStick Light — actual Qt, synthetic preview](docs/screenshots/product-preview-1/light-1280-home.png)

[Dark preview](docs/screenshots/product-preview-1/dark-1280-home.png) · [Compact setup](docs/screenshots/product-preview-1/dark-720-settings.png) · [Attribution](docs/THIRD-PARTY.md)

The Manager selects compatible components automatically. The unchanged admitted Pi core remains internally candidate3; users do not choose individual candidates. The SD card receives verified packages and preferences; the Pi performs native installation after boot. Existing website, USB storage and independent Filen backup architecture are preserved. Administrator approval, verified device identity and separate account/public-access consent remain required.

**Runtime limitation:** the preview is qualified with an existing Linux x86_64 Python3.12/PySide6 and Qt6.12.1 environment. It does not yet bundle or automatically install that runtime. Laptop and Pi deployment of this new preview require approval; source tests are not physical acceptance. Do not reprepare an existing working CloudStick.

[Beginner setup on the unreleased Manager branch](docs/GUI-INTEGRATION.md#first-launch-on-the-manager-branch) covers graphical first launch, pairing, USB files and backup verification.

## Desktop Manager

The laptop Manager uses the owner-approved **PySide6 + Qt Quick** interface, with Light/Dark/Follow system themes, device registration, verified SSH identity, local/private route selection and explicit read-only monitoring. Choose existing **SSH key** login or **Password**, which asks when connecting and does not save the password. Server identity verification remains required.

[Qt launch guide](docs/MANAGER-QT.md) · [Migration evidence](docs/MANAGER-QT-MIGRATION.json) · [Light screenshot](docs/screenshots/qt-manager-migration/light-overview-standard.png) · [Dark screenshot](docs/screenshots/qt-manager-migration/dark-overview-standard.png) · [Sign-in instructions](docs/MANAGER-PASSWORD-LOGIN.md)

```sh
cd ~/orca/workspaces/cloudstick-direct/unified-installer
"$QT_PYTHON" -B installer/manager/dashboard.py
```

Set `QT_PYTHON` to the Python executable in the existing approved Qt environment; see the launch guide. The app never installs dependencies automatically. Use `python3 -B installer/manager/dashboard.py --legacy-tk` for the explicit original Tk interface.

Password login must already be permitted on the device. This update is tested with disposable local fixtures; it does not reconfigure or live-test the working Pi's password authentication. Existing key login remains available.

[Verified readiness](docs/VERIFIED-READINESS.md): the bounded device baseline,
ShellCheck/Bats configuration and existing-agent SSH recovery are documented with
their limits. Actual Orca-restart local recovery passed; Decision Gate's idle-turn
button-only continuation remains unsupported. See current status for the active
development scope; historical readiness does not authorize production deployment.

> The owner-accepted provisional source baseline is on main. This is a development project, not a production release. USB stays connected and writable; reads during host writes can remain inconsistent despite safeguards.

## Current working architecture

CloudStick Direct now operates with two independent functions:

- CloudStick website: protected file browsing and downloads through Tailscale.
- Native Filen: automatic one-way backup of new and modified USB files.

Filen uses its own persistent synchronization state, a 60-second debounce
and a five-minute periodic scan. The website does not control Filen.

Rclone has been removed from the reference Pi.

See [Consolidated baseline](docs/CONSOLIDATED-BASELINE.md)
and [Automatic Filen backup](docs/FILEN-AUTOMATIC-BACKUP.md).

The automatic service has passed generated-file testing.
Full scanner, reboot and large-file qualification remains pending.

## See the existing website

![CloudStick Direct overview — sanitized December 6 observation](docs/website-review/overview-desktop.png)

A dated screenshot, not live health telemetry.

<details>
<summary>Storage Manager on desktop and mobile</summary>

![Storage Manager desktop](docs/website-review/storage-desktop.png)

<img src="docs/website-review/storage-mobile.png" alt="Storage Manager mobile" width="320">

</details>

## Everyday use

1. Connect the configured, powered Pi to an authorized USB host.
2. Save files using the normal USB-storage workflow.
3. Open the privately configured website address and sign in.
4. Browse Files, download individually, or select files for a ZIP.

Stored files are read-only through the website. Normal USB stays writable; safe release/disconnection is for offline maintenance, not an everyday download requirement.

## What is already done

- Existing website, browsing, authentication, diagnostics and conventional USB architecture preserved.
- Source/installer consolidated; 13 Pi-source corrections and 1 installer correction completed.
- Partial input/download safeguards installed; normal individual and one-file ZIP checks passed.
- Historical disposable backup/restore, reconstruction, rollback/service/timer/rehearsal and one-time 4 → 16 GiB expansion recorded as completed within their scopes.
- Recorded local application refresh: **135 passed, 1 root-only skip**, tied to its dated source scope. [Commands, versions and limits](docs/TESTING.md).
- All 49 selected payload files reviewed; latest bounded device snapshot accounts for 43 hashes, while 6 protected paths remain unread. [Dated baseline and coverage](docs/PHYSICAL-DEVICE-INTELLIGENCE.md).

## What needs attention

The ZIP response, redirect-verification and [cooperative HTTP deadline](docs/HTTP-COOPERATIVE-PROPOSAL.md) fixes are merged and installed on the reference Pi, with dated selected-file and service observations. The HTTP budget is cooperative, with documented blocking-I/O/scheduling exclusions. Writable-FAT consistency remains an accepted operating limitation for connected/writable use. Full-workflow and fresh-device qualification gaps are recorded separately; a dated observation is not current live health.

See [focus](docs/NEXT-STEPS.md) and [findings](docs/KNOWN-ISSUES.md). Completed labs are not automatically repeated.

## How the pieces fit

```mermaid
flowchart LR
    A[Authorized USB host] -->|Writes files| B[Pi USB storage]
    B -->|Read-only view| C[Authenticated website]
    C -->|HTTPS through Tailscale Funnel| D[Authorized browser]
    B -->|Read-only view| E[Native Filen backup]
    E --> F[Filen cloud storage]
```

Original files stay on the Pi, with independent Filen cloud backup. Funnel provides remote access, not cloud backup. Local locks/remounts and file-change checks cannot guarantee a coherent snapshot while the host writes.

## Source and documentation

| Location | Purpose |
|---|---|
| [installer/payload](installer/payload) | Existing application/services/Guardian/storage/maintenance source |
| [installer](installer) | Development installer/staging/provisioning/verifier |
| [tests](tests) | Isolated focused regressions |
| [reference/activation](reference/activation) | Disabled activation reference and disposable tests |
| [Status](docs/PROJECT-STATUS.md) / [JSON](docs/PROJECT-STATUS.json) | Done, focus, versions and dated observations |
| [Architecture](docs/ARCHITECTURE.md) / [baseline](docs/BASELINE.md) | Interactions, provenance and file coverage |
| [Testing](docs/TESTING.md) / [changelog](docs/CHANGELOG.md) | Current results and completed historical work |
| [Installation](docs/INSTALLATION.md) / [recovery](docs/RECOVERY.md) | Prerequisites, boundaries and recovery guidance |

## Installation and maintenance

Do not run the fresh-device installer on an existing working Pi. Read installation/deployment instructions first. Full desktop helpers, current restoration activation and fresh-device qualification have explicit limits. A same-card backup cannot protect against card failure.

## Privacy and authorized use

Use only with equipment-owner and network-operator authorization. Keep credentials, private endpoints, patient information, actual USB contents/images and confidential logs out of GitHub. Use synthetic fixtures. GitHub reports no live device control; no AI integration or new reporting service is installed.

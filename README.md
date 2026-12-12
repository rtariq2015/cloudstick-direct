# CloudStick Direct

**USB storage, protected remote access and automatic cloud backup.**

CloudStick Direct turns a Raspberry Pi Zero 2 W into conventional writable USB storage with authenticated, read-only browser access. The computer saves normally; authorized users browse and download individual files or ZIPs without client software.

[Current status](docs/PROJECT-STATUS.md) · [Already done](docs/PROJECT-STATUS.md#completed-work-and-component-status) · [Focus next](docs/NEXT-STEPS.md) · [Known limits](docs/KNOWN-ISSUES.md)

## Desktop design preview

The development branch now has shared Fluent controls, Light/Dark themes, an
action-oriented Home and a clearer SD-card wizard. This is tested development
source, not an automatic update or a new public Release. Guided account completion
and unified release/update work continue in the approved next increments.

![Fluent Light preview — actual Qt with synthetic data](docs/screenshots/fluent-preview/light-1280-home.png)

[Dark preview](docs/screenshots/fluent-preview/dark-1280-home.png) · [Compact wizard](docs/screenshots/fluent-preview/dark-720-settings.png) · [UI attribution](docs/THIRD-PARTY.md)

## Download the installer candidate

[**Download CloudStick Direct Manager/helper 0.6.0+candidate4**](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.6.0%2Bcandidate4)

**Development update:** Candidate7 simplifies the SD-card wizard into five stages,
adds a resume-after-boot entry point and guides laptop Filen setup with clear password
and USB instructions. It is built, verified and installed on the qualification laptop; **no Candidate7 release
asset is published and existing users are not updated automatically**. The Candidate4 download above
is historical and may reject newer Pi OS keyring filenames; Candidate5 corrected
that issue. [Current installation guide](docs/SD-CARD-INSTALLATION.md).

Actual test-Pi evidence now includes USB/website file checks and independently
checksum-verified synthetic Filen transfers after reboot and after Wi-Fi restoration.
This is bounded qualification, not complete system acceptance. Offline queued-file,
mount-loss, power-loss and large-data behavior remain unqualified.
[Actual results](docs/SD-CARD-INSTALLATION.json).

Candidate4 prepares an SD card with the unchanged verified candidate3 Pi package, preferences and a one-use native startup installer. The Pi performs dependency, storage and service setup after boot. [Graphical SD walkthrough](docs/SD-CARD-INSTALLATION.md). Additional physical qualification remains; do not use this candidate on an existing working CloudStick.

Download these three assets for the laptop update: `.deb`, `release.manifest.json` and `SHA256SUMS`. In the SD preparation workflow, select the admitted **candidate3** Pi package; its identity is separate from the updated laptop helper. Guided Qt setup uses GitHub release metadata and SHA-256; normal users need no publisher key or signing passphrase. Native Pi Filen account/destination guidance and automatic backup remain independent of the website.

**Test candidate:** local qualification does not establish a fresh physical installation. SD preparation requires desktop administrator/storage approval and explicit consent for the one-use native Pi setup. The legacy console path retains its physical-console protections. The laptop Manager needs an existing approved Qt runtime; dependencies are not installed automatically. Never reinstall the working CloudStick.

![Guided Filen setup — actual Qt, synthetic fixture; no installation](docs/screenshots/simple-installer/checksum-dark-1280-step5-0.png)

[Step-by-step setup](docs/INSTALLATION.md) · [Fresh-Pi buttons and commands](docs/FRESH-PI-WALKTHROUGH.md) · [Evidence and limits](docs/SIMPLE-INSTALLER.json)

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

# CloudStick Direct

**CloudStick Direct is designed to turn a Raspberry Pi Zero 2 W into a USB drive.** The project includes a password-protected website for browsing files and an optional backup service for Filen.

[Project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Change history](docs/CHANGELOG.md)

> [!IMPORTANT]
> **Keep your current SD card.** The [supervised dev4 update](docs/PROJECT-STATUS.md#preview-4216-dev4-supervised-update) passed the installation and connection checks on both devices. Open CloudStick Link from Applications. Use one Link window at a time when changing versions. [Read the recovery limits](docs/KNOWN-ISSUES.md).

## Start here

| I want to… | Where to start |
|---|---|
| Understand what is ready | Check [the latest project update](docs/PROJECT-STATUS.md#latest-project-update-for-chatgpt) and [remaining risks](docs/KNOWN-ISSUES.md). |
| Protect a working Pi | Read [recovery guidance](docs/RECOVERY.md) before making changes. Never run the fresh installer on a working card. |
| Understand automatic backup | Read [how Filen backup works](docs/FILEN-AUTOMATIC-BACKUP.md). A running service alone cannot confirm that a file reached the cloud. |
| Review installation | Read [installation prerequisites](docs/INSTALLATION.md) for the repository baseline. The [Manager draft](https://github.com/rtariq2015/cloudstick-direct/pull/12) has its own development history. |
| Contribute a fix | Start with [the architecture](docs/ARCHITECTURE.md), [test guide](docs/TESTING.md) and [security boundaries](docs/SECURITY.md). Use synthetic files. |

## Preview 42.15 review

**If the website loses a repair result**, use **Check result** to see what happened. The controls stay locked while the Pi is busy or the previous repair needs review. Checking never starts another repair.

**Before you run Guardian**, the page explains that Wi-Fi recovery can move the Pi to a different saved network. You can cancel if you need to keep the current connection.

The [review](docs/PROJECT-STATUS.md#preview-4215-independent-review) confirmed both fixes. The [test record](docs/PROJECT-STATUS.md#preview-4215-test-record) covers a fresh virtual Pi installation, a reboot, a full test drive comparison and the Linux laptop app. The standard updater keeps the old website files on existing cards. A full upgrade still needs separate testing.

## How files are intended to move

This diagram describes the design. Preview 42.15 used offline substitutes for online services. A real Filen upload, download and file comparison remain unverified for this build.

```mermaid
flowchart LR
    A[Computer] -->|Writes over USB| B[Storage on the Pi]
    B -->|Read only| C[CloudStick website]
    C -->|Browse or download| D[Signed-in user]
    B -->|Read only| E[Backup service]
    E -->|One-way copy| F[Filen folder]
```

## Intended use on a configured Pi

These steps describe the usual workflow on a working installation. Preview 42.15 still needs separate testing on real equipment and with a live account.

1. Save files to the CloudStick drive from the connected computer. Wait for copying to finish.
2. To download a file, open your private website address and sign in. Choose one file or select several for a ZIP.
3. If Filen backup is enabled, check the destination folder and verify important copies before relying on them.

The website and backup service are designed to work independently. The design allows private access through Tailscale and leaves public sharing optional. The offline checks did not test remote access through Tailscale.

Files can change during a USB write. Keep recovery copies on separate storage.

<details>
<summary>See the website on desktop and mobile</summary>

![Historical CloudStick website with file browsing and download controls](docs/website-review/overview-desktop.png)

[Desktop storage view](docs/website-review/storage-desktop.png) · [Mobile storage view](docs/website-review/storage-mobile.png)

These sanitized views come from the [December 6 website review](docs/EXTERNAL-WEBSITE-REVIEW.md). The preview installer and live device state are separate.

</details>

## Project map

| Area | Source or evidence |
|---|---|
| Pi services, storage and Guardian | [Application payload](installer/payload) · [Consolidated baseline](docs/CONSOLIDATED-BASELINE.md) |
| Setup and recovery | [Installer source](installer) · [Deployment guidance](docs/DEPLOYMENT.md) · [Disabled reference](reference/activation) |
| Verification | [Local tests](tests) · [File coverage](docs/BASELINE.md) · [Readiness and limits](docs/VERIFIED-READINESS.md) |
| Progress | [Human-readable status](docs/PROJECT-STATUS.md) · [Structured report](docs/PROJECT-STATUS.json) · [Reporting rules](docs/STATUS-INTEGRATION.md) |

Use CloudStick only with the permission of the equipment owner and network operator. Keep passwords, pairing codes, addresses, personal data, real USB images and raw logs out of issues and pull requests.

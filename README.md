# CloudStick Direct

**CloudStick Direct is designed to turn a Raspberry Pi Zero 2 W into a USB drive.** The project includes a password-protected website for browsing files and an optional backup service for Filen.

[Project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Change history](docs/CHANGELOG.md)

> [!IMPORTANT]
> **Keep your working card intact.** Both [Preview 42.13 fixes](docs/PROJECT-STATUS.md#preview-4213-test-record) passed offline tests. Independent review and a supervised spare-card test still need to happen before a hardware upgrade.

## Start here

| I want to… | Where to start |
|---|---|
| Understand what is ready | Check [the latest project update](docs/PROJECT-STATUS.md#latest-project-update-for-chatgpt) and [remaining risks](docs/KNOWN-ISSUES.md). |
| Protect a working Pi | Read [recovery guidance](docs/RECOVERY.md) before making changes. Never run the fresh installer on a working card. |
| Understand automatic backup | Read [how Filen backup works](docs/FILEN-AUTOMATIC-BACKUP.md). A running service alone cannot confirm that a file reached the cloud. |
| Review installation | Read [installation prerequisites](docs/INSTALLATION.md) for the repository baseline. The [Manager draft](https://github.com/rtariq2015/cloudstick-direct/pull/12) has its own development history. |
| Contribute a fix | Start with [the architecture](docs/ARCHITECTURE.md), [test guide](docs/TESTING.md) and [security boundaries](docs/SECURITY.md). Use synthetic files. |

## What changed in Preview 42.13

CloudStick Link is the Linux laptop app for checking your Pi and requesting help. The [previous review](docs/PROJECT-STATUS.md#preview-4212-independent-review) found two problems with the information it showed.

- **After an update**, Link shows the Home version that was running when the Pi last checked. If an update failed or the Pi went back to an earlier version, Link explains what happened.
- **After an interrupted task**, Link keeps the controls locked. On the Pi, open **AI access** and choose **Review**. The Pi will ask you before running a new task.

The virtual Pi reached Accounts on a fresh install. SSH recovered in both interruption tests and the full contents of the test drive matched across seven restarts. The [test record](docs/PROJECT-STATUS.md#preview-4213-test-record) explains what the offline tests covered. The current updater keeps the existing storage software, so older cards still need a separate upgrade and recovery test.

## How files are intended to move

This diagram describes the design. Preview 42.13 used offline substitutes for online services. A real Filen upload, download and file comparison remain unverified for this build.

```mermaid
flowchart LR
    A[Computer] -->|Writes over USB| B[Storage on the Pi]
    B -->|Read only| C[CloudStick website]
    C -->|Browse or download| D[Signed-in user]
    B -->|Read only| E[Backup service]
    E -->|One-way copy| F[Filen folder]
```

## Intended use on a configured Pi

These steps describe the usual workflow on a working installation. Preview 42.13 still needs separate testing on real equipment and with a live account.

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

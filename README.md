# CloudStick Direct

**CloudStick Direct is designed to turn a Raspberry Pi Zero 2 W into a USB drive.** The project includes a password-protected website for browsing files and an optional backup service for Filen.

[Project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Change history](docs/CHANGELOG.md)

> [!IMPORTANT]
> **Hold upgrades and unattended use.** The [independent review](docs/PROJECT-STATUS.md#preview-428-independent-review) found four issues in Preview 42.8, including a backup that can restart after a pause. This is a local test build. The virtual Pi tests covered installation and recovery. They did not send any files to Filen. There is no 42.8 download or signed upgrade here. Keep your working card and a separate backup. Writing a fresh image erases the destination card.

## Start here

| I want to… | Where to start |
|---|---|
| Understand what is ready | Check [the latest project update](docs/PROJECT-STATUS.md#latest-project-update-for-chatgpt) and [remaining risks](docs/KNOWN-ISSUES.md). |
| Protect a working Pi | Read [recovery guidance](docs/RECOVERY.md) before making changes. Never run the fresh installer on a working card. |
| Understand automatic backup | Read [how Filen backup works](docs/FILEN-AUTOMATIC-BACKUP.md). A running service alone cannot confirm that a file reached the cloud. |
| Review installation | Read [installation prerequisites](docs/INSTALLATION.md) for the repository baseline. The [Manager draft](https://github.com/rtariq2015/cloudstick-direct/pull/12) has its own development history. |
| Contribute a fix | Start with [the architecture](docs/ARCHITECTURE.md), [test guide](docs/TESTING.md) and [security boundaries](docs/SECURITY.md). Use synthetic files. |

## What changed in Preview 42.8

The earlier virtual tests checked interrupted setup. The subsequent review found remaining problems.

- **Remote login.** If setup stops while turning on SSH, CloudStick tries to restore the previous setting. Check Setup if recovery is uncertain. Home can miss the warning when preferences fail.
- **On the laptop.** Manager checks installation records. A failed connection can leave an earlier success visible. Run full diagnostics again before relying on **Continue**.
- **On the Pi.** Setup distinguishes a stopped installation from one still working. A cleanup error can leave Guardian off after the completion checks pass.

If setup stops, keep the card intact and record the message you see. Check [the current test results and limits](docs/PROJECT-STATUS.md) before retrying. The development report cannot tell you whether your own Pi is healthy.

## How files are intended to move

This diagram describes the design. Preview 42.8 used offline substitutes for online services. A real Filen upload, download and file comparison remain unverified for this build.

```mermaid
flowchart LR
    A[Computer] -->|Writes over USB| B[Storage on the Pi]
    B -->|Read only| C[CloudStick website]
    C -->|Browse or download| D[Signed-in user]
    B -->|Read only| E[Backup service]
    E -->|One-way copy| F[Filen folder]
```

## Intended use on a configured Pi

These steps describe the usual workflow on a working installation. Preview 42.8 still needs separate testing on real equipment and with a live account.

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

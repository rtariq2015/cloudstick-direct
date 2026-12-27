# CloudStick Direct

**CloudStick Direct is designed to turn a Raspberry Pi Zero 2 W into a USB drive.** The project includes a password-protected website for browsing files and an optional backup service for Filen.

[Project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Change history](docs/CHANGELOG.md)

> [!IMPORTANT]
> **Keep your working card intact.** Preview 42.11 passed the [offline checks](docs/PROJECT-STATUS.md#preview-4211-test-record). The [independent review](docs/PROJECT-STATUS.md#preview-4211-independent-review) found five issues. Hold upgrades, routine live pairing and unattended use. A fresh image erases the card you choose. Keep a separate backup. This page offers no signed upgrade or software download.

## Start here

| I want to… | Where to start |
|---|---|
| Understand what is ready | Check [the latest project update](docs/PROJECT-STATUS.md#latest-project-update-for-chatgpt) and [remaining risks](docs/KNOWN-ISSUES.md). |
| Protect a working Pi | Read [recovery guidance](docs/RECOVERY.md) before making changes. Never run the fresh installer on a working card. |
| Understand automatic backup | Read [how Filen backup works](docs/FILEN-AUTOMATIC-BACKUP.md). A running service alone cannot confirm that a file reached the cloud. |
| Review installation | Read [installation prerequisites](docs/INSTALLATION.md) for the repository baseline. The [Manager draft](https://github.com/rtariq2015/cloudstick-direct/pull/12) has its own development history. |
| Contribute a fix | Start with [the architecture](docs/ARCHITECTURE.md), [test guide](docs/TESTING.md) and [security boundaries](docs/SECURITY.md). Use synthetic files. |

## What the review found

The SSH repair held. Guardian stayed off when setup stopped early. The review found four medium issues and one low issue.

- Setup can continue after the card fails to confirm the final write.
- The local recovery list can look current after a restart or on a page left open too long.
- A valid update reply can make Link lose the status display. An interrupted task can block the next request.

We recommend [fixing these issues](docs/NEXT-STEPS.md) before a supervised spare-card trial. The current updater leaves the previous storage software in place.

## What changed in Preview 42.11

- Guardian waits for setup to finish. An interrupted setup keeps Accounts locked and restores the prior remote login setting.
- The installer checks the drive before it starts scheduled refreshes. If the list of local backups goes out of date, the website keeps the previous list and shows a warning.
- CloudStick Link has a Windows-style layout on Linux laptops. Overview shows service status and Guardian’s last reported result. In **Remote controls**, you can request a website restart, a scan for saved Wi-Fi networks or an update check. Each change needs your approval on the Pi.
- Orca can use the same paired connection through the local MCP command. The laptop tests used simulated communication. A real connection still needs its own test.

All twelve virtual Pi stages passed. Seven full comparisons of the test drive matched. Read the [results, times and limitations](docs/PROJECT-STATUS.md#preview-4211-test-record) before planning a trial.

## How files are intended to move

This diagram describes the design. Preview 42.11 used offline substitutes for online services. A real Filen upload, download and file comparison remain unverified for this build.

```mermaid
flowchart LR
    A[Computer] -->|Writes over USB| B[Storage on the Pi]
    B -->|Read only| C[CloudStick website]
    C -->|Browse or download| D[Signed-in user]
    B -->|Read only| E[Backup service]
    E -->|One-way copy| F[Filen folder]
```

## Intended use on a configured Pi

These steps describe the usual workflow on a working installation. Preview 42.11 still needs separate testing on real equipment and with a live account.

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

# CloudStick Direct

**CloudStick Direct is designed to turn a Raspberry Pi Zero 2 W into a USB drive.** The project includes a password-protected website for browsing files and an optional backup service for Filen.

[Project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Change history](docs/CHANGELOG.md)

> [!IMPORTANT]
> **Do not install Preview 42.10 yet.** The remote login repair passed the [virtual Pi tests](docs/PROJECT-STATUS.md#preview-4210-test-record). The [independent review](docs/PROJECT-STATUS.md#preview-4210-independent-review) found two medium issues. Hardware tests are still pending. Keep your working card and a separate backup. A fresh image erases the card you write it to. This page has no signed upgrade or software download.

## Start here

| I want to… | Where to start |
|---|---|
| Understand what is ready | Check [the latest project update](docs/PROJECT-STATUS.md#latest-project-update-for-chatgpt) and [remaining risks](docs/KNOWN-ISSUES.md). |
| Protect a working Pi | Read [recovery guidance](docs/RECOVERY.md) before making changes. Never run the fresh installer on a working card. |
| Understand automatic backup | Read [how Filen backup works](docs/FILEN-AUTOMATIC-BACKUP.md). A running service alone cannot confirm that a file reached the cloud. |
| Review installation | Read [installation prerequisites](docs/INSTALLATION.md) for the repository baseline. The [Manager draft](https://github.com/rtariq2015/cloudstick-direct/pull/12) has its own development history. |
| Contribute a fix | Start with [the architecture](docs/ARCHITECTURE.md), [test guide](docs/TESTING.md) and [security boundaries](docs/SECURITY.md). Use synthetic files. |

## What the review found

- If installation stops before the final step, Guardian can start trying to fix Wi-Fi before setup finishes. Accounts stayed locked in both interruption tests.
- If the local backup list takes too long to refresh, you may see the previous list without a warning. All three delayed checks recovered. This list alone cannot tell you if Filen has your files.

The four earlier cases passed their focused checks. We recommend fixing the two new issues before testing a spare card.

## What changed in Preview 42.10

If setup suddenly stops, CloudStick should leave remote login the way it found it. In our virtual tests, an existing SSH server stayed running. A server started by the installer stopped. Both returned to their original startup setting.

- We repeated the interruption with remote login on and off, then checked each case again after a restart.
- We compared the entire test drive before and after seven restarts. All seven copies matched.
- All three simultaneous starts hit the 45-second limit while gathering the list of local backups. Each recovered on a scheduled retry. Both individual checks finished on the first try in about 23–26 seconds. The delay under load still needs investigation. This job does not transfer files to Filen.

If setup stops, leave your card intact and record the message you see. [The test report](docs/PROJECT-STATUS.md#preview-4210-test-record) describes the virtual lab. It cannot tell you whether your own Pi is healthy.

## How files are intended to move

This diagram describes the design. Preview 42.10 used offline substitutes for online services. A real Filen upload, download and file comparison remain unverified for this build.

```mermaid
flowchart LR
    A[Computer] -->|Writes over USB| B[Storage on the Pi]
    B -->|Read only| C[CloudStick website]
    C -->|Browse or download| D[Signed-in user]
    B -->|Read only| E[Backup service]
    E -->|One-way copy| F[Filen folder]
```

## Intended use on a configured Pi

These steps describe the usual workflow on a working installation. Preview 42.10 still needs separate testing on real equipment and with a live account.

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

# CloudStick Direct

CloudStick turns a Raspberry Pi Zero 2 W into a USB drive. Save files from your computer, browse a chosen folder on a password-protected website, and optionally back up the drive to Filen.

[Setup guide](docs/START-HERE.md) · [Releases](https://github.com/rtariq2015/cloudstick-direct/releases) · [Test results](docs/PROJECT-STATUS.md) · [Known issues](docs/KNOWN-ISSUES.md)

> [!IMPORTANT]
> **Preview 42.16 dev4 is a supervised test build.** Keep your working SD card. The desktop update was tested on a 42.15 installation. The combined image for a fresh card is still under review. No new public software release has been published.

## What do you want to do?

| Goal | Open this |
| --- | --- |
| Set up a spare card | [Fresh installation guide](docs/START-HERE.md#start-with-a-spare-card) |
| Check that files reached the cloud | [Verify your first backup](docs/START-HERE.md#check-your-first-backup) |
| Check the Pi from a Linux laptop | [Pair CloudStick Link](docs/START-HERE.md#connect-your-laptop) |
| See files in a browser | [Website login and optional public access](docs/START-HERE.md#open-your-website) |
| Protect an existing installation | [Recovery and rollback limits](docs/KNOWN-ISSUES.md) |

## What the latest backup test showed

On a physical Pi, CloudStick automatically copied five sample files into their original folder paths. Two files had the same name and different contents. All five downloads matched the originals byte for byte, and the queue cleared. Guardian passed. This test covered small files on one installation. Keep a separate copy of important data.

[Five-file test](docs/PROJECT-STATUS.md#preview-4216-dev4-folder-backup-test) · [Earlier restart test](docs/PROJECT-STATUS.md#preview-4216-dev4-restart-and-backup-check)

## Find the right app

**CloudStick Home** runs on the Pi. Open **Backup details** to check progress or **Accounts** to manage connected services.

**CloudStick Link** runs on the laptop. Open it from Applications to check a paired Pi and request help. Enter the pairing code on the laptop. Keep the code private and compare both lines on the two screens before approving.

![CloudStick Link on a laptop with empty fields for the Pi address and code](docs/cloudstick-link.png)

**CloudStick Direct Manager** is a separate setup tool. It can review public website access on a prepared device. Filen backups and Link work without publishing your website.

<details>
<summary>See the website on desktop and mobile</summary>

![CloudStick website showing sample folders and download controls](docs/website-review/overview-desktop.png)

[Desktop storage view](docs/website-review/storage-desktop.png) · [Mobile storage view](docs/website-review/storage-mobile.png)

These are examples from the [December 6 website review](docs/EXTERNAL-WEBSITE-REVIEW.md).

</details>

## Project files

| Area | Resources |
| --- | --- |
| Development | [Installer baseline](installer) · [Pi services](installer/payload) · [Manager draft](https://github.com/rtariq2015/cloudstick-direct/pull/12) |
| Verification | [Tests](docs/TESTING.md) · [Security](docs/SECURITY.md) · [Automatic backup](docs/FILEN-AUTOMATIC-BACKUP.md) |
| Progress | [Next steps](docs/NEXT-STEPS.md) · [Change history](docs/CHANGELOG.md) · [Structured status](docs/PROJECT-STATUS.json) |

This branch contains documentation and historical source. Use the matching assets under Releases when available. The branch’s source archive alone cannot recreate the tested preview.

Use only devices and networks you are authorized to manage. Keep credentials, addresses, real files, device images and diagnostic logs out of issues and pull requests.

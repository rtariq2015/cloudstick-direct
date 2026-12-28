# CloudStick Direct

CloudStick turns a Raspberry Pi Zero 2 W into a USB drive. Save files from your computer, browse a chosen folder on a password-protected website, and optionally back up the drive to Filen.

[Start here](docs/START-HERE.md) · [Latest review](docs/PROJECT-STATUS.md#preview-4216-dev9-independent-review) · [Known issues](docs/KNOWN-ISSUES.md)

> [!IMPORTANT]
> **Keep your working SD card.** There is no stable download for this preview. The [release list](https://github.com/rtariq2015/cloudstick-direct/releases) contains older test versions. Keep Preview 42.16 dev9 in testing. Its diagnostic summary can miss a backup conflict. Check CloudStick Home on the Pi before relying on a backup.

## Which version should I use?

| Where you are | What to do |
| --- | --- |
| Already using CloudStick | Keep the version that works. Open **CloudStick Home** on the Pi or **Applications → CloudStick Link** on your Linux laptop. |
| Checking the previous trial | The last supervised app test used **42.15 setup with 42.16 dev4 desktop apps**. [See what changed](docs/PROJECT-STATUS.md#preview-4216-dev4-supervised-update). |
| Comparing test versions | Skip **dev6**, **dev7** and **dev8**. The [dev9 review](docs/PROJECT-STATUS.md#preview-4216-dev9-independent-review) explains why the updater must go first. Avoid installing the two app packages by hand. |
| Starting fresh | Wait for a matching release and [follow the spare-card guide](docs/START-HERE.md#what-to-download). Writing a card erases it. |

## What do you want to do?

| Goal | Open this |
| --- | --- |
| Set up a spare card | [Fresh installation guide](docs/START-HERE.md#start-with-a-spare-card) |
| Check that files reached the cloud | [Verify your first backup](docs/START-HERE.md#check-your-first-backup) |
| Check the Pi from a Linux laptop | [Pair CloudStick Link](docs/START-HERE.md#connect-your-laptop) |
| See files in a browser | [Website login and optional public access](docs/START-HERE.md#open-your-website) |
| Protect an existing installation | [Recovery and rollback limits](docs/KNOWN-ISSUES.md) |

## What the earlier physical backup test showed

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

This guide branch contains documentation and historical source. Its source archive alone cannot recreate the tested preview. For development, check [project status](docs/PROJECT-STATUS.md) and the package checksums in [the test record](docs/PROJECT-STATUS.json) before choosing files. A higher version number alone does not mean an update is ready.

Use only devices and networks you are authorized to manage. Keep credentials, addresses, real files, device images and diagnostic logs out of issues and pull requests.

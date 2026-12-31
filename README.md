# CloudStick Direct

Turn a **Raspberry Pi Zero 2 W** into a USB drive. Copy your files, eject the drive and leave the Pi powered. With Filen set up, the Pi can back up your files over Wi-Fi.

## Downloads

### Raspberry Pi · CloudStick OS

**In testing · No public image yet.** [What you need](docs/START-HERE.md#1-start-with-a-spare-card) · [How to write the card](#write-a-new-microsd-card)

**Working Pi?** [Update without erasing your card](docs/UPDATING.md).

### Laptop · CloudStick Link

**[Download CloudStick Link dev20.11 for Linux](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-link-20.11/CloudStick-Link-dev20.11_all.deb)** · [Release notes](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-link-20.11)

The optional laptop app runs on Debian-based Linux with Python 3.11 or later. Close Link, open the downloaded file and choose **Install** or **Upgrade**. [Pair your laptop](docs/START-HERE.md#6-pair-your-laptop).

Already see **Update Link**? Choose **Check for updates** there. GitHub’s **Latest** label points to the Pi update.

<details>
<summary>What are all the other files in Releases?</summary>

- **CloudStick OS** (`.img.xz`) sets up a new microSD card. It will appear here after testing.
- **CloudStick Link** (`.deb` with Link in its name) runs on a Linux laptop. The older Pi release includes an earlier copy.
- The Pi uses **plan.json** and **long filenames ending in `.deb`** to update or recover. Leave these files to the updater.
- **SHA256SUMS** lists numbers you can use to check downloads. **CloudStick-Guide.pdf** is the illustrated manual.
- **Source code** archives are for developers. They cannot start a Pi.

</details>

## Write a new microSD card

Once the image is available, use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) on Windows, macOS or Linux.

> [!WARNING]
> Writing erases the selected drive. Back up your spare card first. Never select your computer’s disk, your working card or the **CLOUDSTICK** USB drive.

1. Download and [check the CloudStick OS file](docs/START-HERE.md#check-the-image). Leave it compressed.
2. Open Imager. Under **Device**, choose **Raspberry Pi Zero 2 W**.
3. Under **OS**, scroll to **Use custom** and open the CloudStick file ending in `.img.xz`.
4. Insert the **spare** card. Under **Storage**, match the reader and card size. Skip customization if offered.
5. Review the choices, select **Write** and confirm the erase. Wait for verification to finish, then safely eject the card.

[See each Imager step](docs/START-HERE.md#write-the-card-with-raspberry-pi-imager) · [Start the Pi](docs/START-HERE.md#start-the-pi-for-the-first-time)

## Using CloudStick

[Setup guide](docs/START-HERE.md) · [Connect your accounts](docs/START-HERE.md#4-connect-your-accounts) · [Test your first backup](docs/START-HERE.md#5-check-your-first-backup) · [Find your files](docs/FILES.md) · [Illustrated guide (PDF)](docs/CloudStick-Guide.pdf)

> Automatic Filen backup stores your Filen login details unencrypted on the Pi. Protect the Pi and its card, and keep a separate copy of important files.

<details>
<summary>Remote access and troubleshooting</summary>

- [Pair your laptop on Wi-Fi](docs/START-HERE.md#6-pair-your-laptop) or [connect privately away from home](docs/START-HERE.md#tailscale-for-private-access).
- [Open a shared folder in a browser](docs/FILES.md#download-a-file-from-the-website). [Public access](docs/START-HERE.md#optional-public-website) is optional and exposes the sign-in page to anyone.
- [Fix a setup problem](docs/START-HERE.md#if-something-stops) or [find a missing backup](docs/FILES.md#if-something-looks-wrong).

<img src="docs/images/overview.png" alt="CloudStick Link showing backup, USB and Guardian status with sample data" width="760">

</details>

<details>
<summary>For developers and release reviewers</summary>

[Build and test information](release/README.md) · [Release checklist](release/CHECKLIST.md) · [Project status](docs/PROJECT-STATUS.md) · [Known issues](docs/KNOWN-ISSUES.md)

</details>

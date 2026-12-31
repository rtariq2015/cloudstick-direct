# CloudStick Direct

Turn a **Raspberry Pi Zero 2 W** into a USB drive that can back up your files over Wi-Fi. Copy files to **CLOUDSTICK**, close them and choose **Eject**. Leave the Pi powered. If you connected Filen, the Pi can now back up your files.

[**Start here**](docs/START-HERE.md) · [Illustrated guide (PDF)](docs/CloudStick-Guide.pdf) · [Find my files](docs/FILES.md) · [Update a working Pi](docs/UPDATING.md)

## Downloads

| What are you setting up? | What to get |
| --- | --- |
| **A new Raspberry Pi** | **CloudStick OS** goes on a spare microSD card. The new image is being tested. [Check what you need](docs/START-HERE.md#1-start-with-a-spare-card) and wait for the image here before writing a card. |
| **A Linux laptop** | [**Download CloudStick Link dev20.11**](https://github.com/rtariq2015/cloudstick-direct/releases/download/cloudstick-link-20.11/CloudStick-Link-dev20.11_all.deb) for Debian-based Linux. Close Link, open the file and choose **Install** or **Upgrade**. Open **CloudStick Link** from Applications. [Pair a new laptop](docs/START-HERE.md#6-pair-your-laptop) or keep your saved pairing. |

**Updating the laptop app?** If you already have **Update Link** in the sidebar, choose **Update Link → Check for updates**. Earlier versions need the download above once. [See the steps](docs/UPDATING.md#update-link).

**Already have a working CloudStick?** Keep the card in your Pi. [Check which update fits](docs/UPDATING.md). The long filenames on GitHub are for the updater. Leave them there. The green **Code** button is for developers.

Link is optional. It runs on compatible Debian-based Linux laptops with Python 3.11 or later. If you already have a newer Link, keep it. There is no native Windows or Mac installer.

## Your first backup

Link shows you which services are running. To check a particular file, follow the three steps below.

<img src="docs/images/overview.png" alt="CloudStick Link on a laptop showing the backup service, USB monitor and last Guardian check with sample data" width="760">

1. **Choose a destination.** On the Pi open **Home → Accounts → Manage Filen**. Pick an empty folder for this Pi, such as **DeskPi**. [See account setup with pictures](docs/START-HERE.md#filen-backup).
2. **Try a small file.** Keep the Pi on separate power. Connect its USB data port to the computer. Copy a harmless file into **CLOUDSTICK**, close it and eject the drive.
3. **Check the copy.** Leave power and Wi-Fi on. Open **Home → Backup details**. After the scan, sign in to Filen, find **DeskPi → Current** and download the copy. Compare it with the original before relying on the backup.

> [!IMPORTANT]
> Automatic backup saves your Filen login details unencrypted on the Pi. Protect the Pi and its card. Anyone with enough access to either could use those details. Keep a separate copy of important files.

## Which features do I need?

| I want to… | Where to go |
| --- | --- |
| Use the drive without an online account | [Choose a drive size](docs/START-HERE.md#2-choose-your-services-and-drive). Skip the optional accounts. |
| Check the Pi from home | [Pair Link over Wi-Fi](docs/START-HERE.md#6-pair-your-laptop). |
| Check the Pi away from home | [Connect both devices to Tailscale](docs/START-HERE.md#tailscale-for-private-access). |
| See a folder in a browser | [Find the website and download a file](docs/FILES.md#download-a-file-from-the-website). Only the folder chosen during setup appears there. |
| Let people reach the website from the internet | [Read about optional public access](docs/START-HERE.md#optional-public-website). Anyone could reach the sign-in page. Leave it off if you only need backups or Link. |
| Get help | [Check a setup problem](docs/START-HERE.md#if-something-stops) or [find a missing backup](docs/FILES.md#if-something-looks-wrong). |

<details>
<summary>For developers and release reviewers</summary>

[Build and test information](release/README.md) · [Release checklist](release/CHECKLIST.md) · [Project status](docs/PROJECT-STATUS.md) · [Known issues](docs/KNOWN-ISSUES.md)

</details>

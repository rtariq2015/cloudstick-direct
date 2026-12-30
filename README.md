# CloudStick Direct

Turn a Raspberry Pi Zero 2 W into a USB drive that can back up your files over Wi-Fi. Copy files to **CLOUDSTICK**, close them and choose **Eject**. Leave the Pi powered. If you connected Filen, the Pi can now back up your files.

**[Illustrated guide (PDF)](docs/CloudStick-Guide.pdf) · [First setup](docs/START-HERE.md) · [Find my files](docs/FILES.md) · [Laptop app](docs/START-HERE.md#6-pair-your-laptop) · [Updates](docs/UPDATING.md)**

> [!IMPORTANT]
> **Preview 42.16 is being prepared for release.** The new SD card image and signed public update are still being checked. Keep your working card. Older previews and GitHub's **Code → Download ZIP** will not install this version. Use [Releases](https://github.com/rtariq2015/cloudstick-direct/releases) only when the release names your device and includes the file you need.

## Where should I start?

| What you have | What to do |
| --- | --- |
| A new Raspberry Pi | [Gather the parts and prepare a spare card](docs/START-HERE.md#1-start-with-a-spare-card). Writing an image erases the card you choose. |
| A working CloudStick | Leave the card in the Pi. Open **CloudStick Home → Accounts** to [connect Filen or Tailscale](docs/START-HERE.md#4-connect-your-accounts). |
| Files to back up | [Try two small files](docs/FILES.md#copy-eject-and-check). Download a copy from Filen and open it before relying on the backup. |
| A website login | [Find your website address and download a file](docs/FILES.md#download-a-file-from-the-website). Use the login you chose in **Storage & login**. |
| A code counting down on the Pi | Open **Applications → CloudStick Link** on your Linux laptop. [Enter the code on the laptop](docs/START-HERE.md#6-pair-your-laptop). You can get another code if it expires. |
| A Pi away from home | [Connect privately with Tailscale](docs/START-HERE.md#tailscale-for-private-access). The public website is optional. |
| A Pi that needs an update | [Check whether the update fits your Pi](docs/UPDATING.md). You can keep the existing card for a supported update. |

## Three places to find your files

Suppose you chose **Trip** as your website folder and **DeskPi** as your Filen backup folder.

| On the USB drive | After backup in Filen | On the website after sign-in |
| --- | --- | --- |
| `Trip/Tickets/day.txt` | `DeskPi/Current/Trip/Tickets/day.txt` | **Files → Tickets → day.txt** |
| `Notes/todo.txt` | `DeskPi/Current/Notes/todo.txt` | Outside the website folder |

The website lets you browse one folder on the Pi. Filen can copy eligible files **across the entire drive**. [See the download buttons and common fixes](docs/FILES.md).

> [!WARNING]
> Automatic backup saves your Filen sign-in details **unencrypted on the Pi**. Keep the Pi and its card secure. Only enable [public sharing](docs/START-HERE.md#optional-public-website) if you want anyone online to reach the password prompt. Start with harmless samples.

## Check the Pi from your laptop

**CloudStick Link** is the optional companion for a compatible Debian-based Linux laptop. Once paired, choose **Check now**. Look at the time and **Guardian last result** to see whether the last Wi-Fi check passed. **Scheduled** only means a check is planned. [Connect Link to Orca](docs/START-HERE.md#use-link-with-orca) if you want to ask about status in chat.

![CloudStick Link with sample data showing the last check, Wi-Fi, USB access, backup and Guardian results](docs/images/overview.png)

## What we verified

On 30 December 2026, an existing Pi kept its card during a supervised update. With USB safely ejected, the data cable stayed connected. **All five Filen downloads and all five signed-in website downloads matched the same five originals**, including two files with the same name in different folders. This test covered one Pi and one Linux laptop. A fresh card and the public update still need their own checks.

[Release checklist](release/CHECKLIST.md) · [Build details](release/README.md) · [Test results](docs/KNOWN-ISSUES.md#revision-9-backup-and-website) · [Project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md)

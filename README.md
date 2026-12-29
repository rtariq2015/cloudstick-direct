# CloudStick Direct

Turn a Raspberry Pi Zero 2 W into a USB drive with optional online backup. Copy files from your computer, safely eject the drive and check the backup from the Pi. Use **CloudStick Link** on a Linux laptop to see how the Pi is doing.

**Preview 42.16 dev17 is in testing.** There is no public dev17 installer yet. Keep your working SD card. The older [GitHub downloads](https://github.com/rtariq2015/cloudstick-direct/releases) and the automatic source ZIP cannot install this preview.

## Which file will I need?

| Your device | What to look for in a matching release | What it does |
| --- | --- | --- |
| Laptop running Debian-based Linux | **CloudStick Link** ending in `_all.deb` | Adds the laptop app to Applications. If you already have Link, [open it and check the connection](docs/START-HERE.md#6-pair-your-laptop). |
| New Raspberry Pi Zero 2 W | **Card image** ending in `.img.xz` | Sets up an empty spare card. Writing it erases that card. |
| Existing compatible Pi | **Signed update** ending in `.csupdate` | Updates the supported apps in place. Check the required starting version first. |

The website runs on the Pi. You open it in a browser. You can use backups and Link with public sharing turned off.

[Set up a Pi](docs/START-HERE.md) · [Connect accounts](docs/START-HERE.md#4-connect-your-accounts) · [Pair a laptop](docs/START-HERE.md#6-pair-your-laptop) · [Update an existing Pi](docs/UPDATING.md)

![CloudStick Link showing the sample Pi's backup, Guardian, website, network and USB readings](docs/images/overview.png)

*CloudStick Link on a laptop. The guide uses sample readings. Your own address and status will be different.*

## Start with your device

| I want to… | What to do |
| --- | --- |
| Use my existing Pi | Keep the SD card in place. Open **CloudStick Home → Backup details**. |
| Set up another Pi | Wait for the matching card image. Follow the [spare card guide](docs/START-HERE.md#1-start-with-a-spare-card) on an empty card. |
| Check the Pi from my laptop | Open **Applications → CloudStick Link → Check now**. [Pair once](docs/START-HERE.md#6-pair-your-laptop) if asked. |
| Use Filen | Choose **Manage Filen** in Accounts. Backup covers the whole USB drive, including files outside the website folder. [Verify a sample](docs/START-HERE.md#5-check-your-first-backup) before relying on it. |
| Connect away from home | Set up Tailscale on both devices. The public website is optional. |
| Update without erasing the card | Use a compatible signed file with [Private update](docs/UPDATING.md). Check the starting version first. |

## What goes where?

**On the Pi**, CloudStick Setup prepares the drive. Home shows the backup queue and service status. Guardian checks connectivity. The website gives you a separate way to browse files.

**On the laptop**, Link shows the last reported state and lets you start a supported update. The Pi can continue normal backup work with Link closed.

**In the cloud**, Filen stores backups if you enable them. Tailscale connects your devices privately. Turning on Funnel makes the website sign-in page reachable from the internet. Only use sample files during testing.

## What has been tested?

The [dev17 virtual Pi tests](release/README.md#dev17-virtual-installation-tests) passed for a signed update, automatic recovery and a fresh installation. **Keep your current card.** The update keeps your existing website and Guardian. The new versions of those two components still need a separate update path for existing cards. Dev17 has yet to be tested on a working Pi.

On one Pi running the earlier dev16 build, five test files in five folders backed up automatically after safe eject. Every downloaded copy matched. The public website asked for a password before showing content. We checked the sign-in prompt only. [See the earlier test results](release/README.md#dev16-checks-on-29-december-2026).

## For contributors

Use the [build inventory and test results](release/README.md) to reproduce this exact package set. The [current status](docs/PROJECT-STATUS.md), [known issues](docs/KNOWN-ISSUES.md) and [next steps](docs/NEXT-STEPS.md) track outstanding work. Historical reports describe earlier builds and should never be used to choose a download.

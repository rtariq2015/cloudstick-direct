# CloudStick Direct

Turn a Raspberry Pi Zero 2 W into a USB drive with optional online backup. Copy files from your computer, safely eject the drive and check the backup from the Pi. Use **CloudStick Link** on a Linux laptop to see how the Pi is doing.

**Before you download anything** — This branch contains the source for a test build. There is no approved first release, matching card image or signed upgrade for this version yet. Keep your working card. Older GitHub downloads and the automatic source ZIP will not install this version.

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

## For contributors

Use the [build inventory and test results](release/README.md) to reproduce this exact package set. The [current status](docs/PROJECT-STATUS.md), [known issues](docs/KNOWN-ISSUES.md) and [next steps](docs/NEXT-STEPS.md) track outstanding work. Historical reports describe earlier builds and should never be used to choose a download.

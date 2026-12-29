# CloudStick Direct

Use a Raspberry Pi Zero 2 W as a USB drive. Copy your files, eject the drive and let the Pi back them up to Filen. You can also browse a folder from a password-protected website and check the Pi from your Linux laptop.

**[Set up a Pi](docs/START-HERE.md) · [Connect your accounts](docs/START-HERE.md#4-connect-your-accounts) · [Find your files](docs/FILES.md) · [Pair a laptop](docs/START-HERE.md#6-pair-your-laptop) · [Update safely](docs/UPDATING.md)**

> **Preview 42.16 dev18 · Link and Pi updater dev18.1**
>
> The first official download is in preparation. There is no public dev18 card image or signed Pi update yet. **Keep your working SD card.** Older previews and GitHub's source ZIP cannot install this version.

![CloudStick Link on the laptop showing a sample Pi connection and service checks](docs/images/overview.png)

## Start here

| I want to… | First step |
| --- | --- |
| Set up a new Pi | [Check what you need](docs/START-HERE.md#1-start-with-a-spare-card). Wait for a matching Zero 2 W image before writing a spare card. |
| Use my existing Pi | Open **CloudStick Home**. Use [Accounts](docs/START-HERE.md#4-connect-your-accounts) to manage sign-ins and [Backup details](docs/FILES.md) to check your files. |
| Find the laptop app | Open **Applications → CloudStick Link** on a compatible Linux laptop. [Pair with the code shown on the Pi](docs/START-HERE.md#6-pair-your-laptop). |
| Get to my files away from home | [Set up the website](docs/START-HERE.md#optional-public-website) if you want a public sign-in page. [Private laptop access](docs/START-HERE.md#tailscale-for-private-access) works separately. |
| Update without erasing the card | [Check compatibility](docs/UPDATING.md). With both dev18.1 tools, you can leave the cable connected for a supervised update after safely ejecting the drive. |

## Try two small files first

1. On the computer, copy two sample files to **CLOUDSTICK**. Put one inside the website folder you chose during setup and one outside it.
2. Close the files and choose **Eject**. Keep the Pi powered and online.
3. If Filen is connected, look for **both** files in your backup. On the website, look for **only the one inside the shared folder**. [See the example and download a copy](docs/FILES.md#download-a-file-from-the-website).

Filen and public sharing are optional. Automatic backup stores Filen sign-in details **unencrypted on the Pi**. Protect the device and card. Enabling public sharing lets anyone reach the sign-in page. Use harmless samples while testing.

## What has been tested?

On 29 December 2026, one existing Pi and Linux laptop completed the update with the USB cable connected after safe eject. The Pi kept its card. **Five out of five Filen downloads** matched the originals. In a separate test, **five out of five website downloads** matched after sign-in. The virtual Pi also restored the previous version after a deliberately interrupted update.

A new installation from a public card image still needs its own test. [Release checklist](release/CHECKLIST.md) · [Build inventory and results](release/README.md) · [Project status](docs/PROJECT-STATUS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Next steps](docs/NEXT-STEPS.md)

# Set up CloudStick, step by step

[Home](../README.md) · [Printable guide](CloudStick-Guide.pdf) · [Accounts](#4-connect-your-accounts) · [Test a backup](#5-check-your-first-backup) · [Find files](FILES.md) · [Laptop](#6-pair-your-laptop) · [Updates](UPDATING.md)

**Already using CloudStick?** Leave the card in the Pi. Go straight to [Accounts](#4-connect-your-accounts), [laptop pairing](#6-pair-your-laptop) or [updates](UPDATING.md).

**Starting from scratch?** Wait for a release with a matching Zero 2 W card image. This test build has no approved download yet. Do not mix files from older previews. Pictures show the application running with sample data.

## Pick what you need

| I want to… | What to turn on |
| --- | --- |
| Save files over USB | Set up the drive. You can skip online accounts and laptop pairing. |
| Keep an online backup | Select **Filen backup**, then [sign in and choose a folder](#filen-backup). |
| Check the Pi from the sofa | Use the same trusted network and [pair Link](#6-pair-your-laptop). |
| Check the Pi while away | Connect the Pi and laptop to [Tailscale](#tailscale-for-private-access). Pair using the Tailscale address. |
| Open a shared folder from a browser away from home | Read [Optional public website](#optional-public-website) first. Anyone can reach its sign-in page. |

## 1. Start with a spare card

You will need a Raspberry Pi Zero 2 W, a monitor and keyboard, a power supply, a USB data cable, a trusted Wi-Fi network and a spare microSD card with a reader. A 64 GB spare gives you room to try a 16 GiB USB drive. Set your working card aside.

| Look for this in an approved release | When to use it |
| --- | --- |
| Zero 2 W image ending in **.img.xz** | Prepare a blank spare card. Writing the image erases the selected card. |
| **CloudStick Link** ending in **_all.deb** | Install Link on a compatible Debian-based Linux laptop with Python 3.11 or later. |
| **CloudStick.csupdate** | A separately supplied, signed file for a prepared Pi. The current public preview has no such download. |

Only use files listed together in the same approved [GitHub release](https://github.com/rtariq2015/cloudstick-direct/releases). The green **Code** button downloads source files for programmers. A laptop package alone cannot prepare a Pi.

**Check a download on Linux.** Open the file manager in the folder where you saved the file. Open a terminal in that folder. Type `sha256sum`, add a space, drag the downloaded file into the terminal and press Enter. Compare the entire long number with the line for that exact filename in the release's **SHA256SUMS**. If it differs or is missing, stop. This checks the download. The updater separately checks who signed a Pi update.

1. Confirm the Pi model and verify the download. Save a copy of anything you still need from the spare card. Writing the image erases it.
2. Open [Raspberry Pi Imager](https://www.raspberrypi.com/documentation/computers/imager.html). On **Device**, select **Zero 2 W**. On **OS**, choose **Use custom**. Select the matching image. Double-check the card reader and capacity. Never select the computer disk or the CLOUDSTICK drive.
3. Skip OS customization for this setup. Write the spare and let verification finish. Eject it safely, then put it in the powered-off Pi.
4. Connect the screen and keyboard. Connect separate power to the port marked **PWR IN**. **Leave the USB data cable out** until setup and account connection finish. During welcome, create the user **pi**, set a private login password and join Wi-Fi.

**What happens on the first start?** The new setup is designed to install the update tool once storage is ready. Leave the Pi powered through setup and the restart. It may finish checking the tool on the next normal start. Scheduled installs stay off. The public update service still needs final setup and testing. You do not need a signing password. Install [CloudStick Link](#6-pair-your-laptop) separately on your laptop if you want remote help.

## 2. Choose your services and drive

In **CloudStick Setup → Network**, give the Pi a name you will recognize. Pick a different name for each Pi. Select **Filen backup** for online copies and **Tailscale remote access** to reach the Pi away from home. Choose both if you want both. Leave both unchecked for a local website only. Select **Next**.

![Choose an available USB drive size and the folder to show on the website](images/drive.png)

In **Storage & login**, pick an available size. Start with **16 GiB** if it is offered. The size is the space your computer will see as a USB drive. The Pi keeps 10.25 GiB in reserve. Grey options are unavailable. Leave the suggested USB folder or choose a short name like **Trip**. Use letters, digits, underscores or hyphens. This folder controls what appears on the website.

![The empty website login form with separate website and recovery passwords](images/login.png)

Choose a website username and two different passwords, each 12–256 characters. Store them securely. You will use the website password to browse files. Save the recovery password for regaining access. Keep your Pi login and Filen account separate.

## 3. Prepare the Pi once

1. Select **Review**. Check the name, size, folder and chosen services. Preparation also enables USB, Guardian Wi-Fi recovery and SSH, which allows network sign-in.
2. If you want the Pi to restart itself, select **Restart automatically after preparation**. You have 30 seconds to cancel the automatic restart. Otherwise follow the restart prompt.
3. Select **Prepare this Pi** once. Give your Pi login password only to the Pi's own prompt. Leave power connected and USB data unplugged.
4. If you chose **Later** and closed Setup after it confirmed preparation, the restart button can disappear. If you are sure the Pi has not restarted yet, save your work and restart once from the desktop menu. Never repeat preparation to get the button back.
5. Let setup resume after the restart. The bar counts three completed jobs. **33%** means the first finished and storage or backup setup may still be running. The last job starts USB monitoring. Speed depends on your card and network.
6. Continue at **Installation 100% complete**. If you see an error, keep the card intact. Record the exact message without including passwords or codes. Avoid repeating preparation or pulling power.

## 4. Connect your accounts

| When the screen asks for… | What to use |
| --- | --- |
| Pi or administrator password on the Pi | The password you chose during Raspberry Pi welcome |
| Website login | The website username and password from **Storage & login** |
| Filen or Tailscale | The account you created with that service |
| Laptop administrator password | Your laptop login when its software installer asks for permission |
| Pairing code | The one-time eight digits currently displayed on the Pi. Enter them in Link on your laptop. |

Choose **Finish later** to postpone sign-in. Return through **CloudStick Home → Accounts**. Only sign in to services you want to use.

![Accounts screen with Manage Filen, Connect for Tailscale and Set up website](images/accounts.png)

### Filen backup

1. Have your [Filen account](https://filen.io/) ready. Choose **Manage Filen**. If the screen says Filen is not installed, check which services you selected during setup. Sign-in requires the Filen software.
2. Read the warning first. Automatic backup saves account credentials **unencrypted on the Pi**. Anyone with sufficient access to the Pi or card could use them. Secure the device and only proceed if you accept this. Enter your email and password on the Pi and the extra sign-in code if requested.
3. Pick an empty Filen folder or choose **New folder**. Use a separate destination per Pi, for example **DeskPi** or **TravelPi**. Use a simple name of 1–64 letters, digits, underscores or hyphens. Select **Check folder**. If asked for an existing folder, enter its exact name.
4. Check the account and destination before approving. **All eligible files on the USB drive** can be uploaded automatically, including those outside the website folder, and backup resumes after restarts. Use only harmless test files for now.

![Filen folder picker with the sample account and New folder option](images/folder.png)

### Tailscale for private access

On the Pi, open **Home → Accounts** and select **Tailscale → Connect**. If you are new to [Tailscale](https://tailscale.com/download), install it on your laptop and create an account using a sign-in option it offers. Open the link or scan the code on your phone. Sign in and approve the intended Pi. On your laptop, sign in to the same private Tailscale network. Check that both devices appear in your account. For access only at home, you can pair on your trusted local Wi-Fi instead.

**Check before leaving home.** Open **Settings → Connection details** on the Pi. Find **Tailscale address**. Use that address when pairing for remote help. Your Wi-Fi address is for home use. If the Tailscale address is missing, check both devices are connected to the same Tailscale network before continuing.

### Optional public website

Leave this private for normal backups or remote use of Link. If you want people to reach a website sign-in page through a browser, [Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel) makes that page public. It may require permission from the Tailscale account administrator.

![Public website confirmation showing a sample address and the Keep private choice](images/publish.png)

1. Keep the Pi on separate power. During initial setup leave USB data unplugged. If already connected, first close all files, eject the drive and wait for backups to finish before unplugging only the data cable. With only test files on the drive, select **Set up website**. Check the address. Choose **Keep private** to cancel.
2. Select **Publish website** only if anyone on the internet may reach the sign-in page. The link can stay on after a restart. Keep maintenance private.
3. Approve any Tailscale permission request for your Pi. Leave the window open while the address is checked. Wait for **Your website is ready**. If setup cannot confirm the result, check the website status before trying again.
4. Select **Copy link** or **Open website**. Use the website username and website password from step 2. In a private browser window, make sure you see a sign-in prompt before any files. Check a sample in your chosen website folder. Return to **Accounts → Check website** for a fresh check. If files are visible before sign-in, stop using the site and have sharing turned off immediately.

## 5. Check your first backup

1. Keep power connected to **PWR IN**. Connect the computer to the Pi port marked **USB** with a data cable. Wait for the **CLOUDSTICK** drive.
2. Keep the originals on the computer. Copy two small sample files into different folders on the drive. Try **Trip/day.txt** and **Notes/todo.txt**. Open each copy to make sure it contains what you expect.
3. Close the files and use the computer's **Eject** command. Wait for the computer to confirm. Leave the Pi powered and online. Ordinary use does not require a power cycle.
4. Open **Home → Backup details**. Give the Pi time to scan, upload and check the files. Our five small samples took about 11 minutes. It can take several minutes before the first upload starts. Your time will vary with the network, files and account. A running service or an empty queue alone cannot tell you whether a particular file arrived.
5. Sign in to Filen and open your chosen destination. Under **Current**, find both folders. Download the copies to another folder and compare their contents with the originals. Keep the originals until you are satisfied. If anything is skipped, missing or retained for review, keep both copies and check the warning before deleting anything.

[See where your files go and how to download one from the website](FILES.md).

## 6. Pair your laptop

Link is optional. It runs on compatible Debian-based Linux laptops with Python 3.11 or later. This preview has no native Windows or Mac installer. If the laptop's software installer reports missing requirements, stop and check compatibility. The package needs Python with Tk, the OpenSSH client and a terminal app.

**Already installed?** Open the applications menu and search for **CloudStick Link**. Open it before starting the countdown on the Pi. If it is missing, wait for a compatible laptop package in [Releases](https://github.com/rtariq2015/cloudstick-direct/releases). You can finish setup without Link.

1. On a compatible Linux laptop, open the verified **CloudStick Link** laptop package in the software installer and choose **Install**. Once installed, use **Applications → CloudStick Link**. If you already have Link, open it first. No terminal or Python script is needed to open the app.
2. On the Pi, open **Remote help** during setup or from Settings. Open **AI access**, choose **Local** for your home network or **Tailscale** for private access away, and choose **Pair laptop**. Review the access request.
3. **Type the code on your laptop.** Choose **Enter a code** if needed. Enter the address from the Pi and the eight digits from its current countdown. Select **Pair this laptop**. Keep the code private. If the timer expires or both attempts are used, cancel pairing on the Pi and get a fresh code.

![CloudStick Link on the laptop with separate address and eight-digit code fields](images/pair-laptop.png)

4. Compare every group of the long fingerprint on both screens. It identifies the device. Stop if any part differs. Approve only your own laptop on the Pi. Look for **Enabled** on the Pi and a successful connection in Link.
5. In Link choose **Check now**. Read the time beside the result. **Scheduled** tells you when Guardian is meant to run. **Last result** tells you what actually happened. **No recent report** means the result is unknown. Pairing allows diagnostics. Maintenance needs separate approval.

Only one laptop can be paired at a time. Use **Pause** on the Pi for a break or **Revoke** to remove access. Use [the update guide](UPDATING.md) before attempting an installation.

### Use Link with Orca

After **Check now** shows your Pi, you can let Orca ask Link for a status report. Skip this section if you only want backups.

1. In Link choose **Orca → Copy command**.
2. In Orca add a local MCP server. This is the connection that lets Orca ask Link questions. Choose **stdio**, paste the command into the command box and leave arguments empty. Save it.
3. Ask “Did Guardian run on my CloudStick?” Check the time of the reading. You can close the Link window after pairing. The connection only offers the checks your Pi supports.

![The Orca page in Link with Copy command and a sample list of available checks](images/orca.png)

**Remote controls** can request a website restart, a saved Wi-Fi scan or a check for CloudStick Home updates. Review each request on the Pi under **AI access → Review** within two minutes. A check for updates installs nothing. For a compatible signed file, see [Install from Link](UPDATING.md#install-from-link).

## If something stops

| What you see | What to try |
| --- | --- |
| Card check failed | Read the exact error. Check the available size. Leave the card as it is if space looks sufficient. |
| Accounts offers to connect again | Reopening Setup can hide earlier results. Check the service in Home and the account before starting over. |
| Pairing counts down | Switch to Link on the laptop. Enter the code there. Make sure both devices can reach each other. Guest networks may isolate them. |
| Filen says the folder is in use | Choose a new empty destination. Leave existing backups where they are. |
| Website is running but no public link appears | Local access and public sharing are separate. Check Tailscale and the result of **Set up website**. |
| Wrong identity, unknown install result or recovery warning | Stop, keep power connected and check the Pi's saved result. Do not accept a changed identity or send the update again. |

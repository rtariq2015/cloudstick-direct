# Set up CloudStick, step by step

[Home](../README.md) · [Printable guide](CloudStick-Guide.pdf) · [Accounts](#4-connect-your-accounts) · [Test a backup](#5-check-your-first-backup) · [Find files](FILES.md) · [Laptop](#6-pair-your-laptop) · [Updates](UPDATING.md)

**New Pi?** [Write a spare card with Raspberry Pi Imager](#1-start-with-a-spare-card) once CloudStick OS is available.

**Working Pi?** Leave the card in place. Go straight to [Accounts](#4-connect-your-accounts), [laptop pairing](#6-pair-your-laptop) or [updates](UPDATING.md). The Pi runs backups even with Link closed.

## Pick what you need

| I want to… | What to turn on |
| --- | --- |
| Save files over USB | Set up the drive. You can skip online accounts and laptop pairing. |
| Keep an online backup | Select **Filen backup**, then [sign in and choose a folder](#filen-backup). |
| Check the Pi from the sofa | Use the same trusted network and [pair Link](#6-pair-your-laptop). |
| Check the Pi while away | Connect the Pi and laptop to [Tailscale](#tailscale-for-private-access). Pair using the Tailscale address. |
| Open a shared folder from a browser away from home | Read [Optional public website](#optional-public-website) first. Anyone can reach its sign-in page. |

## 1. Start with a spare card

**CloudStick OS for the Raspberry Pi Zero 2 W is in testing.** You can read the steps now. Wait until the [Downloads section](../README.md#downloads) offers the CloudStick OS image before writing a card. If you already use CloudStick, keep your current card and [check for updates](UPDATING.md).

### What you need

- A Raspberry Pi Zero 2 W, screen, keyboard, separate power supply and trusted Wi-Fi.
- A computer with a card reader and a **spare microSD card**. For example, a 64 GB card gives you room to try a 16 GiB USB drive.
- [Raspberry Pi Imager](https://www.raspberrypi.com/software/) on that computer. Versions are available for Windows, macOS and Linux.
- A USB data cable for later. Leave it unplugged during setup.

### Check the image

When the image is available, download **CloudStick OS** from [Downloads](../README.md#downloads). For the Zero 2 W, the filename ends in **Zero2W.img.xz**. Keep it compressed. Imager opens it directly.

CloudStick Link is an optional laptop app. Its `.deb` installer, GitHub’s source code ZIP and the Pi update packages cannot set up a new card.

**Check the download before writing.** Find the SHA-256 checksum beside the exact filename in the release notes. This long number identifies the file. Use the instructions for your computer below. Compare all 64 characters. Capitalization does not matter. If the number is missing or different, stop.

<details>
<summary>Show file checks for Windows, macOS and Linux</summary>

Open a terminal in the folder where you saved the download. Replace the example filename if your release lists a different one.

- **Windows PowerShell** — `Get-FileHash -Algorithm SHA256 ".\CloudStick-OS-42.16-Zero2W.img.xz" | Select-Object -ExpandProperty Hash`.
- **macOS Terminal** — `shasum -a 256 "CloudStick-OS-42.16-Zero2W.img.xz"`.
- **Linux Terminal** — `sha256sum "CloudStick-OS-42.16-Zero2W.img.xz"`.

</details>

### Write the card with Raspberry Pi Imager

> [!WARNING]
> Writing the image erases everything on the selected drive. Copy anything you need off the spare card first. Keep your working card out of the reader. If you cannot identify the spare with certainty, cancel.

1. **Device** — Open Raspberry Pi Imager. Select **Raspberry Pi Zero 2 W**, then **Next**.
2. **OS** — Scroll to the bottom, choose **Use custom** and open the CloudStick OS `.img.xz` file from your Downloads folder. Choosing the recommended Raspberry Pi OS would give you a Pi without CloudStick.
3. **Storage** — Insert the spare microSD card in the reader. Leave **Exclude system drives** checked. Match the reader and card capacity before selecting it. Never choose the **CLOUDSTICK** USB drive or your computer’s disk.
4. **Customization** — If this screen appears, choose **Skip customisation**. If it does not appear, continue. You will set your login and Wi-Fi on the Pi.
5. **Writing** — Check the model, CloudStick filename and destination again. Select **Write** and confirm the erase only when all three match.
6. **Verification** — Leave the card connected while Imager checks the copy. If verification fails, stop and check the reader, card and download. At **Done**, choose **Finish**. Safely eject the card if Imager has not already done so.

[Raspberry Pi’s illustrated Imager instructions](https://www.raspberrypi.com/documentation/computers/imager.html) show the screens. Use the CloudStick file for the OS step.

### Start the Pi for the first time

1. With the Pi powered off, insert the new card. Connect the screen and keyboard.
2. Plug separate power into **PWR IN**. Leave the **USB** data port empty until setup and account connection are complete.
3. At the welcome screen, create the username **pi**, set a private password and join Wi-Fi.
4. When **CloudStick Setup** opens, continue to [Choose your services and drive](#2-choose-your-services-and-drive). Keep power connected through setup and the restart.

The Pi sets up its updater once storage is ready. It may finish checking it on the next normal start. Scheduled installs start off. [Update a working Pi](UPDATING.md#online-updates) or [pair the optional laptop app](#6-pair-your-laptop).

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

**Choose only what you need.** Filen saves online copies. Tailscale lets your own devices connect privately when you are away. Funnel gives your website a public address. For backups alone you can skip Tailscale, Funnel, Orca and laptop pairing.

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

### Eject from a remote desktop

**Check your version first.** Older versions such as dev20.2 do not have USB controls. [Update Link](UPDATING.md#update-link) to get the new controls. On a standard installation use **Eject** in Files. The extra controls below require a newer Link and a separate permission set up on the laptop for your particular drive. Other people's permissions cannot be reused.

If your CloudStick is plugged into a Linux laptop with Link dev20.7 or later and its one-time USB permission installed, you can leave both cables connected.

1. On that laptop, save your work and close files and folders on **CLOUDSTICK**.
2. Open **CloudStick Link → USB drive**. Choose **Safely eject** once.
3. Wait for **Ejected**. The Pi can now check the files for backup. Allow about five minutes for new files to stop changing before uploads start. Check **Backup details** on the Pi to confirm the backup.

If Link says the drive is busy, close the files using it and choose **Check drive**. If the drive changed or the laptop lacks permission, use the regular **Eject** control in Files. Never force a busy drive to eject.

The permission applies to one laptop account and matching drive details. Apps under that account can request ejection. With permission package 1.1 they can also request a mount. The administrator can remove **cloudstick-link-eject** to revoke these extra permissions. Remote desktop access to the USB host is required for this workflow.

### Bring the drive back without restarting the Pi

In Link dev20.10 or later with the matching USB permission package 1.1, **Reconnect USB** also mounts your drive. That means it’s ready to use in Files without a second click to connect it. Keep both cables plugged in. Use Link on the laptop connected to the USB cable, either in person or through remote desktop. Set up pairing and verify the Pi identity first.

1. After **Safely eject**, wait for backups to finish. Even files you haven’t changed may need five minutes or more to check. On the laptop, open **CloudStick Link → USB drive**.
2. Choose **Check drive** if needed. When the drive is ejected, choose **Reconnect USB** once.
3. With [Pi login](#save-your-pi-login-on-this-laptop) saved, Link signs in for you. Otherwise, enter your Pi password in the terminal if prompted. Leave Link open while it checks the backup queue and restarts only the USB drive service.
4. Wait for **USB reconnected and mounted**. You can now use **CLOUDSTICK** in Files. Save and close your files before the next eject.

If Link shows **USB returned · Check mount**, choose **Check drive**. If you recognize the correct drive in Files, select it there. Leave any unfamiliar drive alone. Link won’t repeat the reconnect or force the drive to mount. Opening the USB page and choosing **Check drive** only check the current state.

If a backup needs attention, open **Backup details** on the Pi. Link leaves the drive ejected while files are waiting or skipped. If the result is unclear, choose **Check drive** to see whether it came back. Avoid repeating the request. Reconnect cannot restore a cable that is physically unplugged.

## 6. Pair your laptop

Link is optional. It runs on compatible Debian-based Linux laptops with Python 3.11 or later. This preview has no native Windows or Mac installer. If the laptop's software installer reports missing requirements, stop and check compatibility. The package needs Python with Tk, the OpenSSH client and a terminal app.

**Already installed?** Open Applications and search for **CloudStick Link**. If you have a newer version, keep it. If you need the app, use the [Linux laptop download](../README.md#downloads). Open it before starting the countdown on the Pi.

1. On a compatible Linux laptop, open the verified **CloudStick Link** laptop package in the software installer and choose **Install**. Once installed, use **Applications → CloudStick Link**. If you already have Link, open it first. No terminal or Python script is needed to open the app.
2. On the Pi, open **Remote help** during setup or from Settings. Open **AI access**, choose **Local** for your home network or **Tailscale** for private access away, and choose **Pair laptop**. Review the access request.
3. **Type the code on your laptop.** Choose **Enter a code** if needed. Enter the address from the Pi and the eight digits from its current countdown. Select **Pair this laptop**. Keep the code private. If the timer expires or both attempts are used, cancel pairing on the Pi and get a fresh code.

![CloudStick Link on the laptop with separate address and eight-digit code fields](images/pair-laptop.png)

4. Compare every group of the long fingerprint on both screens. It identifies the device. Stop if any part differs. Approve only your own laptop on the Pi. Look for **Enabled** on the Pi and a successful connection in Link.
5. In Link choose **Check now**. Read the time beside the result. **Scheduled** tells you when Guardian is meant to run. **Last result** tells you what actually happened. **No recent report** means the result is unknown. Pairing allows diagnostics. Maintenance needs separate approval.

Only one laptop can be paired at a time. Use **Pause** on the Pi for a break or **Revoke** to remove access. Use [the update guide](UPDATING.md) before attempting an installation.

### Save your Pi login on this laptop

Link dev20.9 and later can remember your Pi password for **Reconnect USB**, **Send only**, **Install on Pi** and **Check install**. You still decide when to run each action. This is optional.

1. On a laptop you trust, open **CloudStick Link → Pi login**. Check that the address belongs to your paired Pi.
2. Type the password you use to sign in to the Pi. Choose **Save Pi login**. Link saves it in the laptop’s password manager. It checks the password the next time you use one of those actions.
3. If you change the password, choose **Pi login → Update Pi login**. To remove it, choose **Forget saved login**. Do this before uninstalling Link or switching to an older app.

Other apps with access to the unlocked password manager could use that Pi password. Skip this option on shared laptops. Your laptop may still ask you to unlock its password manager. You need a compatible Linux Secret Service and the verified identity of your paired Pi. If the identity changes, stop and check the Pi before changing the login.

Your laptop administrator account, website and Filen keep their own sign-ins. This option gives Orca no new controls.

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
| Preparation stays at 33% | Leave power on. Check which step is running. If an error appears, save the message before trying again. Never format the card to clear a warning. |
| Drive disappears after eject | This lets the Pi take over for backup. Wait for backup to finish. Use **Reconnect USB** if set up. Otherwise reconnect only the USB data cable once the Pi has separate power. |
| Card check failed | Read the exact error. Check the available size. Leave the card as it is if space looks sufficient. |
| Accounts offers to connect again | Reopening Setup can hide earlier results. Check the service in Home and the account before starting over. |
| Pairing counts down | Switch to Link on the laptop. Enter the code there. Make sure both devices can reach each other. Guest networks may isolate them. |
| Filen says the folder is in use | Choose a new empty destination. Leave existing backups where they are. |
| Website is running but no public link appears | Local access and public sharing are separate. Check Tailscale and the result of **Set up website**. |
| Wrong identity, unknown install result or recovery warning | Stop, keep power connected and check the Pi's saved result. Do not accept a changed identity or send the update again. |

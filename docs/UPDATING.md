# Update CloudStick without erasing the SD card

[Home](../README.md) · [Set up a new Pi](START-HERE.md#1-start-with-a-spare-card) · [Find your files](FILES.md)

**Leave the working card in your Pi.** Raspberry Pi Imager is for a new installation. An ordinary update leaves your files and settings on the card. Keep a separate copy of important files before updating.

## Can I update today?

The [public Pi update](https://github.com/rtariq2015/cloudstick-direct/releases/tag/cloudstick-r10) takes supported **dev18** installations to **dev19**. The update offer ends on **29 January 2027 at 12:31 UTC**. After that, wait for a newer supported release.

| What you have | What to do |
| --- | --- |
| Pi already on dev19 | You're up to date for this release. No download needed. |
| Pi on dev18 with the GitHub updater dev20.6 and scheduled installs enabled | Follow [Online updates](#online-updates) below. |
| A different version, the old updater or unsure | Leave the working card in place. Check the release notes for your version. Ask for a compatibility check if you cannot confirm it. |
| A Linux laptop | Follow [Update Link](#update-link). You can do this separately. |

## Online updates

The Pi has its own update tool. When scheduled installation is enabled, it checks GitHub, verifies the release and picks the files that fit your starting version. You don't need a GitHub login, a signing password or a list of old releases.

1. Save your work, close files and **Eject** CLOUDSTICK on the computer. Leave the Pi online and let Filen finish. Check **Home → Backup details** for anything waiting or skipped.
2. The scheduled installer needs the USB data cable disconnected. **First confirm the Pi has separate power through PWR IN.** Then disconnect only the data cable. If you are unsure, leave the cables connected and postpone the update.
3. Keep power and Wi-Fi on. The timer checks periodically, roughly every six hours. If the Pi is busy, installation waits. The website and backups can pause briefly while software changes.
4. Check the saved update result and version on the Pi. Open Link and choose **Check now**. Confirm the backup service is running and Guardian's last check passed. After a successful update, reconnect the data cable and check a small sample.

**Scheduled installs start off.** The checkbox for automatic **Home** updates applies to the Home screen only. It does not turn on scheduled updates for the whole Pi. If scheduled installs are off, wait for the instructions for your version. Don't start the individual packages yourself.

## Update Link

**Update Link** changes the app on your Linux laptop. **Private update** is for the Pi. You can check for a laptop update without connecting to the Pi, changing the SD card or pairing again.

### If you see Update Link

1. Finish any transfer or installation. Open **CloudStick Link** and choose **Update Link** on the left.
2. Choose **Check for updates**. Link shows your version and checks GitHub. **No update needed** means your copy is the same as the public download or newer.
3. If there is a newer verified version, choose **Install update** when you are ready. Approve the laptop’s normal software prompt. The saved Pi password is separate.
4. Leave the window open until you see **Link is updated**. Choose **Close Link**, then open **CloudStick Link** again from Applications. Restart the Link connector in Orca if you use it.

![The laptop has dev20.11 and GitHub offers an older download. Link shows No update needed.](images/link-update.png)

### If you do not see Update Link

The button starts with **dev20.11**, currently a local test build. Earlier versions need a one-time manual upgrade. Use the [laptop download](../README.md#downloads) only when it is newer than your copy. Close Link, open the **CloudStick Link** file and choose **Upgrade** in your laptop’s software installer. Keep your existing pairing.

### If an update stops

- **Check unavailable** means Link could not reach GitHub or verify the package. Check your internet connection and try again later.
- If another software update is running, let it finish and reopen Link. If the installer reports an interrupted installation, use the laptop’s software installer to finish or repair it with the same verified package. Keep your pairing and leave the Pi alone.

## What gets updated?

CloudStick OS sets up a **new card**. Later Pi updates can replace the apps, website and Guardian together when the release lists them. The Pi's update tool and the laptop app each have their own version. A change to a GitHub page or a draft does not update any device.

The updater uses the long-named files to install the right version and put the previous software back if a step fails. Leave the files and recovery copies in place.

## Install from Link

Only use this route if you received a **signed private update** for a Pi and laptop already set up to trust it. The regular GitHub update uses the online route above. A source ZIP, a laptop installer and an SD card image cannot be sent through **Private update**.

## Update without unplugging USB

1. For a compatible private update, save and close your files. Eject CLOUDSTICK and let Filen finish. Keep the Pi and laptop awake. Both cables may stay connected if the release supports it.
2. In Link choose **Check now → Private update → Choose file**. Check the intended Pi, file ID, version and revision. Stop if verification fails.
3. Choose **Install on Pi** once and confirm on the laptop. Link may ask for the Pi login. If you saved it in [Pi login](START-HERE.md#save-your-pi-login-on-this-laptop), Link can use it for you.
4. Leave Link open and the drive unused. Wait for **Update verified**. If you used **Send only**, the file is waiting for review on the Pi. Open **System Tools → CloudStick – Review update** to check it.

![Link shows the selected signed private update and asks for confirmation](images/install.png)

## If the connection drops during installation

Keep the Pi powered. In Link choose **Check now → Private update → Check install**. Look at the saved result before sending anything else.

| Message | Next step |
| --- | --- |
| Update verified | Reopen Home, confirm the version and check backups. |
| Previous version restored | The Pi put back the previous software for the failed step. Keep the recovery files and find out why it stopped. |
| Update paused | Check free space and backups. Continue with the same signed file only if Link asks you to resume it. |
| Delivery uncertain or result unknown | Check the Pi's inbox and saved history. Avoid a second installation. |
| Recovery needs attention | Leave the card and pairing intact. Save the message and ask for help. Hide passwords, pairing codes and personal file names. |

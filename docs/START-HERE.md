# Set up CloudStick Direct

[What to download](#what-to-download) · [Fresh card](#start-with-a-spare-card) · [Automatic backup](#check-your-first-backup) · [Link](#connect-your-laptop) · [Website](#open-your-website)

**Already have a working CloudStick? Keep your card.** An app update replaces software. Writing an SD image erases the selected card. The 42.16 dev4 trial updated the Pi desktop and Linux laptop app on a 42.15 setup. It did not update every background service.

## What to download

This is a preview for supervised testing with sample files. The new downloads are still being checked. Wait until a matching preview appears under [GitHub Releases](https://github.com/rtariq2015/cloudstick-direct/releases). Open the release and look under **Assets**. GitHub’s automatic source archives are for developers.

| Your situation | What to look for |
| --- | --- |
| You have a blank spare card and a Pi Zero 2 W | The **Zero2W** file ending in **.img.xz** contains the operating system, the 42.15 installer and the dev4 Pi desktop. |
| You want the laptop app | The **cloudstick-link** file ending in **_all.deb** is for a compatible Debian-based Linux laptop with Python 3.11 or later. |
| You have a working 42.15 installation | Keep your original card and recovery copies. Use only the supervised update procedure. The **cloudstick-first-setup** ARM64 package updates the Pi desktop. It belongs on the Pi. |

Before using a download, compare its SHA-256 checksum with the matching entry in **SHA256SUMS**. A checksum is a long code for the file. Every character must match. A match checks the downloaded bytes against that list. It does not independently prove who published the files.

## Start with a spare card

You need a Raspberry Pi Zero 2 W, a screen and keyboard, separate power, trusted Wi-Fi and an empty spare microSD card. A 64 GB spare lets you try a 16 GiB USB drive. Keep the working card somewhere safe.

1. **Write the spare.** In Raspberry Pi Imager, choose the Zero 2 W and use the custom image option. Select the downloaded **.img.xz** file. Check the card reader and capacity twice. Writing erases the selected card. Never choose the laptop disk or the CLOUDSTICK USB drive. Skip operating system customization and wait for verification to finish.
2. **Start the Pi.** Safely eject the card. Put it in the powered-off Pi. Leave the USB data cable unplugged. Connect the screen, keyboard and power. On the welcome screens create the user **pi**, set a private Pi password and connect to Wi-Fi.
3. **Choose your settings.** In CloudStick Setup select the services you want. In **Storage & login** choose an available size and the folder the website should show. Save the website username, website password and separate recovery password securely. The Pi login is a different account.
4. **Prepare the Pi once.** Review the choices before selecting **Prepare this Pi**. Setup configures the USB drive, background services, Wi-Fi recovery and SSH network login. Follow the restart prompt. Leave power connected. The percentage counts completed stages. At 33% the Pi can still be preparing storage.
5. **Wait for Accounts.** At **Installation 100% complete**, sign in to the services you chose or select **Finish later**. You can return from **Home → Accounts**. If setup returns to an earlier step with an error, save the exact message and stop. Keep passwords and pairing codes out of screenshots.

## Check your first backup

1. With the data cable disconnected, open **Accounts → Manage Filen** on the Pi. Check the account and destination folder, then approve automatic backup.
2. Connect the USB data cable to the laptop. Save a small sample in the website folder on **CLOUDSTICK**. Finish copying, close the file and safely eject the drive on the laptop.
3. Keep the Pi powered and online. CloudStick waits about five minutes after it detects a change before copying. Scanning, uploading and checking take additional time. Open **Home → Backup details** for progress.
4. Check the selected Filen folder under **Current**. Find the same folder and filename. Download and compare the contents before relying on the backup. Keep independent copies of important files.

## Connect your laptop

You can skip this for automatic backups.

1. On a compatible Linux laptop, open the **cloudstick-link** package in the software installer. Choose **Install** and then open **CloudStick Link** from Applications. Open just one window. If it already knows your Pi, use **Check now**.
2. On the Pi, open **Home → Settings → Remote help**. Select the correct private network address and choose **Pair laptop**.
3. On the laptop, choose **Enter a code** if shown. Enter the address and eight digits displayed on the Pi. Select **Pair this laptop**.
4. Compare both lines of the fingerprint on the two screens. Approve only if every group matches. If the code expires, cancel pairing on the Pi and request a new code. Never send the code in a message.

![CloudStick Link showing the two blank fields for the Pi address and pairing code](cloudstick-link.png)

## Open your website

The website displays the USB folder chosen during setup. Automatic Filen backup can include other folders. The website asks for the **website username and password** you chose in **Storage & login**.

**Public sharing is optional.** Signing in to Tailscale enables private networking. Turning on [Tailscale Funnel](https://tailscale.com/docs/reference/tailscale-cli/funnel) makes the website login page reachable from the internet. It can stay public after a restart. Leave it off for ordinary backups.

For an authorized test on a prepared Pi with sample files, use **CloudStick Direct Manager** on the laptop. This is a separate application from Link. Finish backups, safely eject the drive, unplug just the USB data cable and keep the Pi powered and online.

1. In **Devices**, select the verified Pi. If its identity has changed, stop and check the fingerprint on the Pi.
2. Open **Backup → Account setup**. If the button is hidden, widen the window. Find **Optional public website → Review website access**.
3. Review the proposed address and the warning. Only choose **Publish password-protected website** if you intend to expose that sign-in page. The website may restart. Stop if the address, permission or sign-in check fails.
4. Once Manager verifies the site, choose **Copy link** or **Open website**. Check that it asks for the website login before showing files. Keep your private link out of public issues.

If you only have Link installed, you can still pair and check the Pi. Link does not publish the website.

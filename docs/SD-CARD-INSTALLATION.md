# Prepare an SD card for native Pi installation

The current development source adds the Candidate7 laptop usability update: five
clear stages, simpler password guidance, technical details collapsed by default,
verified safe-eject guidance and a **Card already prepared? Finish setup on my Pi**
entry point. Candidate7 is built, package-verified and installed on the qualification laptop;
it is not published as a GitHub Release. Candidate3 remains the admitted Pi package for
SD staging; laptop and Pi package versions need not match.

The actual test card was prepared with Candidate5, then the test Pi and laptop
received the reviewed Candidate6 account helpers. Bounded physical checks now
include synthetic USB/website downloads, Filen sign-in and independent downloaded
checksums after reboot and after Wi-Fi restoration. The reconnection file was
created after Wi-Fi returned: offline queued-file recovery is not qualified.
See [dated results and limits](SD-CARD-INSTALLATION.json).

## What the laptop and Pi do

Manager checks the selected removable card and stages the verified candidate3
Debian package, preferences, salted password hashes, a separately admitted
one-time startup runtime and its service. It preserves initialized Raspberry Pi
OS settings, existing accounts, Wi-Fi, SSH keys, cloud-init and Debian records.
It does not run ARM scripts, create the USB image, install dependencies, edit OS
accounts or overlay the installed CloudStick application on the laptop.

On the Pi, the admitted one-use service reuses exact installed candidate3 or
installs the pinned package natively if it is genuinely absent. It then uses the
existing dependency, storage, service, checkpoint and verification implementation.
An altered, partial or foreign installation stops for review. It never fabricates
package records. Native setup creates a NEW fixed 16 GiB USB image and locked
maintenance account; it must not replace an existing image or working system.
Account sign-in, cloud transfer and public website exposure remain separate.

## Graphical walkthrough

1. Prepare Raspberry Pi OS with Imager. Set the Pi login and Wi-Fi there. Shut down
   the test Pi, remove its card and connect it to the laptop. Keep the working
   CloudStick card separate. Existing OS settings are preserved.
2. Open **Installation**. In **Download CloudStick**, load releases, select
   **v0.6.0+candidate3**, resolve it and choose **Download and verify**, then
   **Continue**. This is the Pi software, not the laptop Manager version. SHA-256
   checks bytes against the manifest; it is not independent publisher proof.
3. In **SD card**, scan, select the exact test card by model/capacity/identifier and
   choose **Check SD card (administrator)**. This asks for the **laptop** password.
   A blocked check stops the workflow; do not erase files or format to bypass it.
4. Choose **Continue to settings**. Create the website login and a different
   maintenance/repair password, save both in your password manager, then click
   **Save website login for this installation**. These are separate from your Pi,
   laptop and cloud logins. Plaintext fields clear; Manager cannot recover them.
5. Set the shared USB folder and choose whether to set up Tailscale and Filen later.
   Use a separate private Filen destination for this Pi. Preferences do not create
   a cloud folder, sign in, expose a website or start uploads.
6. Choose **Continue to review**, then **Review installation**. Review the selected
   card, preserved OS/settings and new blank 16 GiB virtual image to be created on
   the Pi. Technical details are available if needed. Confirm the exact card and
   separately authorize the one-use native setup. Choose **Prepare card for Pi
   installation** and complete normal laptop administrator authentication.
7. Keep Manager open and the card connected until **Card prepared; installation
   pending on Pi**. Close programs using it, confirm and choose **Safely eject
   selected card**. Remove it only after verified unmounting. Unknown or failed
   outcomes stop for review; do not replay the preparation.
8. Put the card into the powered-off test Pi, supply separate power, keep USB data
   disconnected and boot. Let native setup finish. A desktop alone is not proof of
   completion. Use **Finish setup on my Pi** after ejection, or the resume entry
   when reopening Manager. Register the correct test Pi in **Devices**, verify its
   SSH identity independently and select its SSH sign-in method.
9. In guided account setup, choose **Connect Filen**, confirm the target and enter
   the Pi password for SSH/sudo and Filen credentials/MFA only in the private native
   prompts. Keep synchronization history. Sign-in alone leaves uploads disabled.
   Confirm/create the dedicated private destination in your intended cloud account,
   then choose **Enable Filen backup** and approve the displayed source/destination
   using lowercase **yes**. The existing guarded helper performs the action; no
   Linux command typing is needed for these Filen buttons.
10. Open **Overview**, select the same Pi and explicitly check it. Verify actual USB
    writes, authenticated website downloads and an independently downloaded cloud
    test file. Do not mark installation complete from an active service or an exit
    code alone. Tailscale uses authorization in the laptop browser; guided graphical
    Tailscale/Funnel setup, cloud-folder creation and an automatic final diagnostic
    summary are still pending. No new public endpoint is enabled by this update.

The Pi USB data port serves either the laptop cable or the keyboard/mouse OTG
adapter at a time. Keep separate power. The tested keyboard/mouse arrangement
worked after booting with the adapter attached; automatic hot switching is not
qualified. Account setup checks still require USB data detached. If a guard blocks
you despite detachment, stop for diagnosis rather than repeatedly retrying.

## Package identity and recovery

The fixed Pi package is 348340 bytes, SHA-256
`cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791`.
The bootstrap has a separate exact four-file code inventory. Existing inert
candidate3 must match all 157 admitted files and installed package metadata.
Unknown files or installations cannot extend overwrite permission.

Preparation retains the original boot configuration in an exclusive backup and
creates durable claims/receipts. Existing OS, accounts, network settings, candidate3
files and package database remain unchanged during staging. Interruption preserves
evidence and blocks automatic retry. The Pi likewise claims its native operation
before effects and records checkpoints and actual postconditions. Preserve the card
and records after failure; do not delete claims, replace images or repeat commands
without reviewed recovery. Reopening Manager with a retained write claim currently
requires reviewed recovery even after a previously reported preparation.

The old full-offline archive validator remains frozen with its exhausted 3/3
history and is not used by this staging workflow. No fourth parser repair is
claimed. Original payload, host trust, administrator approval, read-only storage,
independent Filen backup and account/cloud boundaries remain.

## Established tools reused

The laptop already supplies dpkg tools, systemd, UDisks2/Polkit, util-linux, GNU tar
and FAT utilities; no new system package was installed for this work. The design
uses native package management and one-use startup provisioning; DietPi or pi-gen
is not installed and Raspberry Pi OS is not rebuilt.

References: [Raspberry Pi cloud-init](https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/),
[DietPi automation](https://dietpi.com/docs/usage/),
[official pi-gen](https://github.com/RPi-Distro/pi-gen),
[systemd offline configuration](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html),
[Python archive handling](https://docs.python.org/3/library/tarfile.html),
[Debian package tools](https://manpages.debian.org/unstable/dpkg/dpkg-deb.1.en.html).

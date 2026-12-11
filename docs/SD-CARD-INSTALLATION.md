# Prepare an SD card for native Pi installation

Actual qualification used reviewed laptop helper `0.6.0+candidate5` (source
`cb5f45633fb2e70ec2f58a83dc0c1240f16f635b`) and unchanged Pi package
`0.6.0+candidate3`. One owner-approved actual test card was prepared through Qt,
read back and safely ejected on December 11, 2026. The four bootstrap files, package,
unit/link, receipts and boot backup/delta matched;157existing Candidate3 files and
OS/account/package records remained unchanged. Both partitions were verified unmounted.

Owner console photos now show physical boot and the one-use native setup process
exiting0/SUCCESS. The protected completion receipt and actual hardware/USB/website
and account/cloud functionality remain unverified. Candidate5 fixes actual PiOS official `.pgp` keyring admission;
independent review accepted this correction scoped. The older Candidate4 release
remains published; Candidate5 has been built/verified/installed locally, and its
release asset is not yet published. [Actual evidence and limits](SD-CARD-INSTALLATION.json).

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

1. Use Raspberry Pi Imager for a fresh supported 64-bit Trixie card and configure
   your Pi login and network there. An already initialized compatible card can
   retain its settings; do not reset cloud-init. Shut down the Pi before removing
   its card. Keep the original working CloudStick card separate.
2. Install the reviewed laptop Manager update when authorized. An administrator
   prompt here asks for the laptop administrator password, not the Pi password.
3. Open **Installation**, select the SD-card preparation method and the verified
   removable test card. Check its capacity, partitions and OS identity.
4. In the package step, load GitHub releases, select **candidate3**, resolve it and
   choose **Download and verify**. The Pi installer and updated laptop Manager
   have separate versions. SHA-256 verifies the selected bytes; it does not provide
   independent publisher authentication. No publisher key/passphrase is needed.
5. Set the shared folder and website credentials. Use two distinct passwords for
   the website and maintenance access. Select Filen/Tailscale preferences and the
   intended new test destination. These preferences do not sign in to an account.
6. Review the exact staging paths and the separately listed native Pi effects.
   Confirm the identified test card and one-time native setup. With device-specific
   approval, choose **Install CloudStick on SD card** and complete normal desktop
   administrator authorization. Keep Manager open and the card connected.
7. Wait for **Card prepared; installation pending on Pi**. Only a verified matching
   receipt establishes preparation. Choose **Safely eject selected card** after
   closing Files windows or programs using it. Remove it only after verified
   unmounting; a busy, authorization, failed or unknown state is not safe removal.
8. Insert the card into the powered-off test Pi. Keep USB data detached, provide
   separate power and boot. Native setup runs once. Do not reboot or replay it
   automatically after an uncertain or failed result.
9. Complete separately authorized Tailscale/Filen authentication through the
   existing guided account flow. Then use Manager connection/status checks and
   the qualification procedure to verify actual USB, website, authentication,
   downloads, backup integrity, reboot persistence and resource use. A prepared
   card or active service alone does not establish these outcomes.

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

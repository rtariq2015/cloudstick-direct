# Remote installation with CloudStick Link 42.16 dev16

CloudStick Link can install a signed file on a paired Pi from the laptop. You can also send a file for approval later on the Pi. Neither option turns on automatic updates. These instructions cover the Linux laptop package.

**Private preview.** Link dev16 and the dev16 Pi updater understand the same four packages. The tested starting point is the dev15 desktop and helper on the original 42.15 base with the matching card files. Two packages install the dev16 desktop and helper. The other two restore dev15 if installation fails. The original base stays on the card. A fresh dev15 installation uses a different base. Keep the test signature and its verification key out of real installations.

The signed file cannot upgrade Link or the updater itself. Prepare those tools separately before sending it. Keep the previous tools and recovery files. Never switch update tools while recovery is pending. The separately prepared dev16 kit has a detached inventory signature covering the app update, both tools and both tool recovery packages. Verify it with the independently approved publisher identity before installing anything. There is no public download for this build.

## Once both devices are prepared

1. Leave the Pi powered. Safely eject the drive, unplug just the USB data cable and wait for backups to finish.
2. Open **CloudStick Link** on the laptop and choose **Check now**. Confirm it shows the intended Pi and no pending work.
3. In **Private update**, click **Choose file…** and select the signed `CloudStick.csupdate`. Check the version, revision and file ID. If a previous task is still open, finish it first and choose **Check now**. Review an unknown task only after checking what happened on the Pi.
4. Choose **Install on Pi**. Check the Pi address and version, then confirm on the laptop. Enter your Pi password only at the sign-in and administrator prompts in the laptop terminal. Typing stays hidden. Leave both windows open. Link checks delivery before asking the Pi to install. The Pi checks the signature, waits for safe storage conditions and verifies the installed files. If it says to wait, finish backups and check that the USB data cable is disconnected before trying again.
5. When you see **Update verified**, reopen CloudStick Home. Link requests fresh service readings. The first switch to dev16 may need a normal desktop sign-in on the Pi to load the new connection software. If Link was still waiting, choose **Check now** once the Pi is available. **Previous version restored** means recovery ran. If the result is unknown or recovery needs attention, keep power connected. Check the Pi’s update history and get help reconciling the saved result. Link blocks more transfers for that pairing while the install result remains unresolved. Never resend just because a window closed.

**Send only** uses a saved SSH key. It leaves the update in the inbox. To install it later, open **CloudStick – Review update** on the Pi, match the file ID, version and revision, and choose **Install on this Pi**. For an unconfirmed delivery, check the saved file ID against the Pi’s inbox or history. Choose **Check now → Review transfer** and confirm only after checking. This records a review without sending anything. It cannot clear a failed or uncertain installation. A delivery receipt alone does not confirm installation. Link stores only a pairing reference, file identifiers and result in a private local receipt.

The updater saves a final result before it writes the visible history. If it stops between those steps, startup recovery can finish the missing message without reinstalling anything. A warning that remains needs attention.

## One-time preparation for an operator

- An older updater cannot load this file. Separately verify and install the dev16 updater and dev16 Link packages through the approved process. Verify both boot recovery services are installed, enabled and loaded. Keep the existing public channel settings and recovery protections. Private delivery never switches on scheduled updates.
- Use a dedicated offline Ed25519 signing key. Provision its verified **public** part on both machines at `/etc/cloudstick-private-release.pub` as a single `ssh-ed25519 BASE64` line without a comment. All trust files and their parent directories must be root-owned and protected from group and other writes. Keep the secret signing key off both systems.
- Verify the paired TLS certificate and Pi SSH host key independently. On the laptop, provision `/etc/cloudstick-link/private-hosts` with one exact entry per pairing in this format, with spaces between fields and no trailing comment.

  ```text
  cloudstick-<64 lowercase hex digits of paired TLS certificate SHA-256> ssh-ed25519 <Pi host public key in base64>
  ```

  Link uses the paired private address and the verified SSH host key for account `pi`. Both modes ignore custom SSH configurations. **Check now** checks paired diagnostics only. Recheck trust after replacing the card or pairing again. **Install on Pi** uses a Linux desktop terminal (`x-terminal-emulator`) and one short-lived OpenSSH connection. The terminal supports a default key, the agent or interactive password sign-in. Administrator approval applies only to the installed signed updater. **Send only** needs a key available without a prompt. Neither mode changes SSH settings. A private remote connection requires both devices to reach each other at the paired address.
- In a new offline release directory place exactly the four approved files listed in `private_bundle.PACKAGES`. They include both recovery packages. Ensure both clocks are correct. Choose a positive revision above the last processed revision on either channel, including any rolled-back attempt. In the publisher environment run the following with the actual directory, dedicated signing key path (with adjacent public file) and revision.

  ```text
  python3 -B sign_release.py DIRECTORY DEDICATED_KEY REVISION --private
  ```

  Take only the resulting `CloudStick.csupdate` to Link. The default validity is 30 days. Both readers verify the private signature, version, size and checksum of each file. Future package sets require separate qualification and an updated allowlist. Never provision the lab signer for real use.

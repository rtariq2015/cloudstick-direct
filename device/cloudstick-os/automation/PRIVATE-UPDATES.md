# Remote installation with CloudStick Link

CloudStick Link can install a signed file on a paired Pi from the laptop. You can also send a file for approval later on the Pi. Neither option turns on automatic updates. These instructions cover the Linux laptop package.

**Local preview.** Pi updater dev20.4 and Link dev20.2 accept supported signed update plans. The target version comes from the verified file. The tools also retain the exact earlier dev18 to dev19 package checks. See [Which update fits?](../../../release/README.md#which-update-fits).

The Pi checks the existing website, Guardian, address, shared folder and current app files. A custom service or changed program needs a separate check before proceeding.

The signed file cannot upgrade Link or the updater itself. Prepare those tools separately before sending it. Keep the previous tools and recovery files. Never switch update tools while recovery is pending. The earlier, separately prepared dev16 kit has a detached inventory signature covering the app update, both tools and both tool recovery packages. Verify it with the independently approved publisher identity before installing anything. There is no public download for this build.

## Once both devices are prepared

1. Leave the Pi powered. Choose **Eject** on the computer using CLOUDSTICK and let backups finish. A [supervised private update](../../../docs/UPDATING.md#update-without-unplugging-usb) with matching dev19 or later tools can leave the data cable connected.
2. Open **CloudStick Link** on the laptop and choose **Check now**. Confirm it shows the intended Pi and no pending work.
3. In **Private update**, click **Choose file…** and select the signed `CloudStick.csupdate`. Check the version, revision and file ID. If a previous task is still open, finish it first and choose **Check now**. Review an unknown task only after checking what happened on the Pi.
4. Choose **Install on Pi**. Check the Pi address and version, then confirm on the laptop. Enter your Pi password only at the sign-in and administrator prompts in the laptop terminal. Typing stays hidden. Leave both windows open. Link checks delivery before asking the Pi to install. The Pi checks the signature, waits for safe storage conditions and verifies the installed files. If it says to wait, check that the drive was ejected, the connection is awake and backups are finished. Never force the drive offline. Leave it alone if it reappears before Link shows the result.
5. When you see **Update verified**, reopen CloudStick Home. Link requests fresh service readings. The first switch to automatic refresh may need a normal desktop sign-in on the Pi to load the new connection software. If Link was still waiting, choose **Check now** once the Pi is available. **Previous version restored** means recovery ran. If the result is unknown or recovery needs attention, keep power connected. Check the Pi’s update history and get help reconciling the saved result. Link blocks more transfers for that pairing while the install result remains unresolved. Never resend just because a window closed.

**Send only** uses a saved SSH key. It leaves the update in the inbox. To install it later, open **CloudStick – Review update** on the Pi, match the file ID, version and revision, and choose **Install on this Pi**. For an unconfirmed delivery, check the saved file ID against the Pi’s inbox or history. Choose **Check now → Review transfer** and confirm only after checking. This records a review without sending anything. It cannot clear a failed or uncertain installation. A delivery receipt alone does not confirm installation. Link stores only a pairing reference, file identifiers and result in a private local receipt.

If installation was interrupted, choose **Check now → Private update → Check install** on a paired laptop with a supported terminal. Confirm the check. It looks up the private update in the Pi’s recent results under the updater lock and checks the exact file and revision. With the dev18.1 and dev19 readers, Link requests only the latest result and requires the same file and revision. These tools can also identify a stop for [low space or a pause between steps](../../../docs/UPDATING.md#if-the-connection-drops-during-installation). **Review pause…** lets you choose a file again. It never sends or installs one. The Pi retains up to 16 recent paused plans separately from final results. It can confirm a low-space refusal only while the matching record and original update state are intact. A finished rollback at any step ends that file. While the Pi retains its final result, it refuses the same file even if another update reached a later step. A different signed file still has to match the installed versions. An intermediate success does not complete the update. A missing record, busy updater, incomplete history or different file keeps the warning. Do not reinstall while the result is unknown.

The updater saves a final result before it writes the visible history. If it stops between those steps, startup recovery can finish the missing message without reinstalling anything. A warning that remains needs attention.

## One-time preparation for an operator

- Separately verify and install the reusable Pi updater dev20.4 and Link dev20.2 packages through the approved process. Verify both boot recovery services are installed, enabled and loaded. Keep the existing public channel settings. Private delivery never switches on scheduled updates.
- Use a dedicated offline Ed25519 signing key. Provision its verified **public** part on both machines at `/etc/cloudstick-private-release.pub` as a single `ssh-ed25519 BASE64` line without a comment. All trust files and their parent directories must be root-owned and protected from group and other writes. Keep the secret signing key off both systems.
- Verify the paired TLS certificate and Pi SSH host key independently. On the laptop, provision `/etc/cloudstick-link/private-hosts` with one exact entry per pairing in this format, with spaces between fields and no trailing comment.

  ```text
  cloudstick-<64 lowercase hex digits of paired TLS certificate SHA-256> ssh-ed25519 <Pi host public key in base64>
  ```

  Link uses the paired private address and the verified SSH host key for account `pi`. Both modes ignore custom SSH configurations. **Check now** checks paired diagnostics only. Recheck trust after replacing the card or pairing again. **Install on Pi** uses a Linux desktop terminal (`x-terminal-emulator`) and one short-lived OpenSSH connection. The terminal supports a default key, the agent or interactive password sign-in. Administrator approval applies only to the installed signed updater. **Send only** needs a key available without a prompt. Neither mode changes SSH settings. A private remote connection requires both devices to reach each other at the paired address.

## Preparing an update plan

These steps are for the release team. Users receive one file or a release offered through the normal updater. No signing secret goes into either app, an update, a test card or a repository.

1. Prepare one tested directory per step. Each must contain the exact recovery pair as `old-helper.deb` and `old-desktop.deb` and the replacement pair as `new-helper.deb` and `new-desktop.deb`. Keep the original installation and backup history intact. The intermediate files must be identical across both steps.
2. In the automation source folder, run `python3 -B plan_release.py prepare OUTPUT FIRST_REVISION STEP_ONE STEP_TWO --private` as an ordinary user in an isolated build environment. For a tested direct update supply only one step. For GitHub omit `--private`. Use a new output directory. Assign increasing revisions above every consumed revision, including restored attempts. Plans allow up to four linked steps, 32 MiB of distinct package bytes and a default lifetime of 30 days.
3. Independently compare the complete plan, source and destination files, exact app locations, versions and recovery copies with the tested inventory. Verify the two starting histories, service checks, rollback and restart. The publisher and independent approver must each sign the **exact canonical bytes** of `plan.json`, including its final newline. The SSH signature namespaces are the channel in the plan and the same channel followed by `-approval`. Place the detached signatures in `publisher.sig` and `approval.sig`.
4. Run `python3 -B plan_release.py seal OUTPUT PUBLISHER_PUBLIC_KEY APPROVAL_PUBLIC_KEY` with the trusted public files. For private delivery distribute only `CloudStick.csupdate`. For public delivery the outer filename stays `cloudstick-arm64-v2.json` for discovery. Its contents use the new channel. Stage it alongside exactly the digest-named packages. Existing clients reject unfamiliar signed formats. Sealing does not publish anything.

The private channel uses `/etc/cloudstick-private-release.pub` and `/etc/cloudstick-private-approval.pub` on the Pi and laptop. The public channel uses `/etc/cloudstick-release.pub` and `/etc/cloudstick-approval.pub` on the Pi. Each pair must be distinct and independently provisioned through an approved process. The test overlay still provisions only the original public publisher identity. Live approval keys are pending. A downloaded file cannot supply them.

## Earlier signed format

- In a new offline release directory place exactly the four approved files listed in `private_bundle.PACKAGES`. They include both recovery packages. Ensure both clocks are correct. Choose a positive revision above the last processed revision on either channel, including any rolled-back attempt. In the publisher environment run the following with the actual directory, dedicated signing key path (with adjacent public file) and revision.

  ```text
  python3 -B sign_release.py DIRECTORY DEDICATED_KEY REVISION --private
  ```

  Take only the resulting `CloudStick.csupdate` to Link. The default validity is 30 days. Both readers verify the private signature, version, size and checksum of each file. Reserve this legacy procedure for the pinned package set. Use an independently approved plan for later packages. Never provision the lab signer for real use.

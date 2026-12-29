# Update an existing Pi from your laptop

[Home](../README.md) · [How to pair](START-HERE.md#6-pair-your-laptop) · [Build and compatibility](../release/README.md)

**Keep your SD card in place.** An in-place update replaces supported software on the existing card. Writing a fresh card is a separate process. Never use Raspberry Pi Imager for a routine app update.

**Is there an update I can use today?** There is no public dev18 Pi update yet. If you already have a working system, keep using it. Wait until a release lists your starting installation and provides the matching signed update. Files used for virtual tests and private trials belong to those tests only.

**What the two numbers mean.** The Pi apps are **dev18**. The laptop app and the Pi's update tool are both **dev18.1**. These two tools are installed separately. They let you leave the cable connected during a supervised update. The computer must still finish writing to the drive first.

**Choose how to update.** If you have the approved file, follow [Install from Link](#install-from-link). An existing Pi configured for online updates can check GitHub when a trusted signed release is available. New instructions, a source ZIP or an older preview on GitHub do not start an update. Leave your current settings alone while waiting.

If installation fails, CloudStick can restore the previous Pi apps. Keep the recovery files. If you see **Recovery required**, stop and check the Pi before trying another update.

## Update without unplugging USB

**Private preview for Link and Pi updater dev18.1.** The app update still says **dev18**. Both update tools need to be installed separately first. If you have older tools or you are unsure which version the Pi has, wait until you can disconnect the USB data cable safely. Leave power on.

1. On the computer using the drive, finish copying files, close them and choose **Eject** beside **CLOUDSTICK**. If you already ejected it, leave it alone. The data cable can stay plugged in.
2. Let Filen finish. Keep the Pi and the connected computer awake. If you are away, you can do this through an existing remote desktop connection to that computer. Link cannot close other people's files or force their drive offline.
3. In **CloudStick Link**, choose **Check now → Private update → Choose file… → Install on Pi**. Confirm the intended Pi and the signed file. Stay for the laptop sign-in prompts.
4. The drive may disappear and come back. Wait for **Update verified** or **Previous version restored** before opening files again.

**If Link says to wait**, the drive may still be in use, the connection may be asleep, or backup may still be working. The Pi needs proof of this particular eject and a clean pause from the backup service. If it cannot get both, postpone the update. Scheduled updates still require a disconnected USB data cable.

## If the connection drops during installation

In the dev18 preview, leave the Pi powered and open **CloudStick Link → Check now**. Once the paired Pi responds, open **Private update → Check install**. Check the file and revision, then sign in through the laptop terminal if prompted. This reads the last result without sending the update again.

If the Pi confirms installation, check the version. If it confirms a rollback, keep the recovery copies. If there is no matching final record, leave the warning in place and get help. Older installations may lack that record. **Review transfer** only checks delivery.

The [dev18 virtual test](../release/README.md#dev18-virtual-update) used a Pi originally set up with 42.15 and later updated to dev16. It kept the original card and installed the Pi apps, website and Guardian together. The recovery test restored all of them together, too. Keep the signed recovery files until you know the update worked.

## What gets updated?

The original dev18 tools required disconnecting the data cable. The supervised test with the cable attached used **dev18.1** on both sides. A matching version number alone cannot tell you whether the card is compatible. [Check the starting installation](../release/README.md#which-update-fits).

| What you want | How it works |
| --- | --- |
| Update the Pi from the laptop | Link checks a signed file and can ask the Pi to install it. One update can contain several Pi components. Only the parts listed in that release change. |
| Update through GitHub | A configured Pi updater can check a trusted release channel for signed packages. Uploading source to a branch does not update anyone's Pi. Scheduled installation is a separate setting. |
| Update the laptop app | Install the matching Link package through the laptop software installer. Installing a Pi update leaves Link alone. |
| Update the website and Guardian | Both are included in the dev18 Pi update for compatible cards. Your address and sign-in stay the same. Public sharing remains a separate choice. |

## Before leaving home

- Pair Link using a private address you can reach from where you will be. For remote use, test with both devices on your private Tailscale network. A public website is unnecessary.
- Check that the Pi has a compatible updater, both recovery services and a verified recovery copy. Both machines need the publisher's trusted **public** verification key. Your laptop needs a separately verified SSH identity for this Pi. This lets it check which Pi will receive the file. A working dashboard alone cannot confirm setup for updates.
- Get help if trust or recovery setup is missing. The publisher handles signing. Keep passwords, signing secrets and pairing codes out of messages. Stop if a fingerprint changes unexpectedly.
- Plan for an idle drive. [Eject it on the attached computer](#update-without-unplugging-usb) and let backups finish. Leave the Pi powered and online. Older tools also require disconnecting the USB data cable.

## Install from Link

**Before you start**, make sure your Linux laptop has a terminal app. Link needs it to open the Pi sign-in window. If the window never appears, check the saved result before trying again. Keep your password out of chat.

The picture shows an older example file. Use the version and revision listed for your own update.

![Private update with a sample signed file. Choose file is on the left and Install on Pi is on the right.](images/install.png)

1. On the laptop open **CloudStick Link → Check now**. Confirm the intended Pi. If a previous update still needs attention, resolve that first.
2. Open **Private update → Choose file…** and select the approved **CloudStick.csupdate**. Check the version, revision and file ID against its release instructions. If the signature check fails, stop.
3. Choose **Install on Pi**. Review the address and version. Confirm on the laptop. Type the Pi password only at the sign-in or administrator prompts in the laptop terminal. Hidden typing is normal. Leave both windows open. Backup and USB services may pause during installation.
4. Wait for **Update verified**. Reopen Home. Link asks for an updated report automatically. If the Pi was still reconnecting, use **Check now** after it comes back. Check the expected version, Guardian's latest result and backup status. Test a sample file before putting the drive back into normal use.

Prefer to finish at the Pi? **Send only** needs a saved login key. Choose **Check now** when the transfer finishes, even if the screen still says Connected. It puts the file in the Pi's inbox. Open **Raspberry menu → System Tools → CloudStick – Review update** there. Verify the file ID, version and revision, then choose **Install on this Pi** once.

### Automatic refresh in the dev16 test build

The first time you move from an older version, the Pi needs to start the new connection software once. It can do that at the next normal desktop sign-in. Keep your existing pairing.

On later updates the Pi waits for open sessions and maintenance to finish, then reloads its private connection. It also does this if the updater restores the earlier software. Paused access stays paused.

After Link verifies an installation, it asks for a fresh service report. If the Pi is still reconnecting, wait until it is available and choose **Check now**. A missing reading is a reason to check the connection. Leave **Install on Pi** alone.

## Understand the result

- **Previous version restored** means the Pi returned to the earlier software. Keep the recovery files and check what failed.
- **Delivery uncertain** means the laptop did not receive a complete answer. Check the inbox and history on the Pi before using **Check now → Review transfer**. Reviewing a transfer records what you checked. It cannot approve or retry an installation.
- **Install result unknown** or **recovery needs attention** means stop. Leave the Pi powered and check its saved update history. Do not resend, erase the card or keep pressing Install. If available, use **Check install** after the Pi recovers. Keep your pairing and ask for help with the saved result.

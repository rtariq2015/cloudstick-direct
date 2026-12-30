# Update an existing Pi from your laptop

[Home](../README.md) · [How to pair](START-HERE.md#6-pair-your-laptop) · [Build and compatibility](../release/README.md)

**Keep your SD card in place.** An in-place update replaces supported software on the existing card. Writing a fresh card is a separate process. Never use Raspberry Pi Imager for a routine app update.

## Can I update today?

**Keep using your current installation.** There is no signed public update for this preview. The latest test used a private file on a Pi prepared for that test. If you already have the dev19 apps from that test, you are at the target version. Leave them in place.

| What you see | What to do |
| --- | --- |
| A new guide or source code on GitHub | Read the guide. Your Pi stays as it is. |
| A laptop file ending in `_all.deb` | Use it only for the named program. The [Link installer](START-HERE.md#6-pair-your-laptop) updates the laptop app. |
| **Check for updates** under **Remote controls** | This asks the Pi to check CloudStick Home. It does not install a full Pi update. |
| An approved **CloudStick.csupdate** file for your prepared Pi | Follow [Install from Link](#install-from-link) after checking the starting version and safely ejecting the drive. |
| An SD card image | Save it for a new, spare card. Writing it erases the selected card. |

**Why are there three version numbers?** The Pi apps, the Pi update tool and the laptop app have different jobs. We tested dev19 apps with updater dev20.4 and Link dev20.2. The same tools can handle more than one compatible update. If a middle step is needed, the signed file can include it. You do not have to find and install each older preview yourself.

**Do I need another password?** The people who release CloudStick sign updates. You never need their passwords. Your laptop or Pi can still ask for your own login to give permission to install software.

**How will online updates work?** A configured Pi can check GitHub for a signed release. This candidate still needs a second trusted approval key and a test of the final public download. Installing the laptop app or pairing it cannot do that setup for you. Scheduled installs stay off by default.

## Does this update fit my card?

The table describes the **tested routes**, not an offer to install. A future release must explicitly list your starting version and card setup. The arrow means “from this version to that version.”

| How your Pi was set up | Which update fits |
| --- | --- |
| Started with a new dev18 card | The virtual Pi tested **fresh dev18 → dev19**. There is no need for a dev16 update. |
| Started with 42.15, reached dev16 and then updated to dev18 | The **dev18 → dev19** route keeps the older recovery files on the card. CloudStick checks them for you. |
| Still on dev16, another version or unsure | Keep your current card. Wait for an update that lists your starting version or ask for a compatibility check. |

Both dev18 routes use the same app files. The updater checks the card’s history automatically. You never have to create or edit the setup record.

If the Pi says **Installation checks failed**, stop and check the versions first. A card set up from scratch has no record of an earlier upgrade. The same warning can also mean that files have changed. If the versions should match, keep the card as it is and ask for help. Do not erase it or keep pressing **Install**.

## Update without unplugging USB

**For a supervised private update**, both devices need the matching tools and verification keys. A trusted person must also verify the Pi’s separate network login identity. Pairing alone is enough for diagnostics. The publisher signs the update. You do not need a signing password. Keep any existing recovery files. For earlier releases follow the instructions supplied with that release.

1. On the computer using the drive, finish copying files, close them and choose **Eject** beside **CLOUDSTICK**. If you already ejected it, leave it alone. The data cable can stay plugged in.
2. Let Filen finish. Keep the Pi and the connected computer awake. If you are away, you can do this through an existing remote desktop connection to that computer. Link cannot close other people's files or force their drive offline.
3. In **CloudStick Link**, choose **Check now → Private update → Choose file… → Install on Pi**. Confirm the intended Pi and the signed file. Stay for the laptop sign-in prompts.
4. The drive may disappear and come back. If another step needs the drive and the computer has remounted it, close the files and eject it again when prompted. Wait for **Update verified** or **Previous version restored** before opening files again.

**If Link says to wait**, the drive may still be in use, the connection may be asleep, or backup may still be working. The Pi needs proof of this particular eject and a clean pause from the backup service. If it cannot get both, postpone the update. Scheduled updates still require a disconnected USB data cable.

## If the connection drops during installation

Leave the Pi powered and open **CloudStick Link → Check now**. Once the paired Pi responds, open **Private update → Check install**. Check the file and revision, then sign in through the laptop terminal if prompted. Link checks the saved result for that file. It never sends the update again during this check.

- **Update verified** means all required steps finished. Reopen CloudStick Home and check the version.
- **Previous version restored** means the Pi went back to the version it had before the failed step. Keep the recovery copies. If the first step failed, the later steps did not run. That file is finished. Check what went wrong and wait for a different signed update that supports the version on your Pi. Only a paused update can continue from the last completed step.
- **Update did not start** means the Pi checked free space and stopped before it changed the apps. Free space on the Pi, keeping your backups and recovery files. Choose the signed file again and select **Install on Pi** when ready.
- **Update paused after revision …** means the Pi finished part of the update. Wait for backups to finish, check free space and eject the drive again if it came back. Choose **Review pause…** and check the file ID. Choosing **Yes** only unlocks file selection. To continue, select the same signed file, choose **Install on Pi** and confirm. Choose another compatible signed file only if you intend to replace this plan.
- **Install result unknown** means Link could not match the saved result. This can happen if the Pi ran out of space to save its reply. Leave the Pi powered, keep the warning and ask for help. Avoid removing the updater or starting again.

Older Pi tools may only remember the most recent result. Link checks that it belongs to the same update. **Review transfer** only checks delivery.

The [dev18 virtual test](../release/README.md#dev18-virtual-update) used a Pi originally set up with 42.15 and later updated to dev16. It kept the original card and installed the Pi apps, website and Guardian together. The recovery test restored all of them together, too. Keep the signed recovery files until you know the update worked.

## What gets updated?

The December 30 supervised test used **Link dev20.2** and **Pi updater dev20.4**. Earlier tools may require disconnecting the data cable. A matching version number alone cannot tell you whether the card is compatible. [Check the starting installation](../release/README.md#which-update-fits).

| What you want | How it works |
| --- | --- |
| Update the Pi from the laptop | Link checks an approved signed file and can ask a prepared Pi to install it. One update can contain several Pi components. Only the parts listed in that release change. |
| Update through GitHub | A configured Pi updater can check a trusted release channel for signed packages. Uploading source to a branch does not update anyone's Pi. Scheduled installation is a separate setting. |
| Update the laptop app | Install the matching Link package through the laptop software installer. Installing a Pi update leaves Link alone. |
| Update the website and Guardian | CloudStick checks both programs and keeps the existing address, sign-in and sharing settings. Dev19 uses the same website and Guardian files as dev18. |

## Before leaving home

- Pair Link using a private address you can reach from where you will be. For remote use, test with both devices on your private Tailscale network. A public website is unnecessary.
- Check that the Pi has a compatible updater, both recovery services and a verified recovery copy. Both devices must recognize the publisher and independent approval keys for the new private format.
- Get help if trust or recovery setup is missing. The publisher handles signing. Keep passwords, signing secrets and pairing codes out of messages. Stop if a fingerprint changes unexpectedly.
- Plan for an idle drive. [Eject it on the attached computer](#update-without-unplugging-usb) and let backups finish. Leave the Pi powered and online. Older tools also require disconnecting the USB data cable.

## Install from Link

**Before you start**, make sure your Linux laptop has a terminal app. Link needs it to open the Pi sign-in window. If the window never appears, check the saved result before trying again. Keep your password out of chat.

The picture shows Link before you choose a file. The install button stays grey until the file and connection are ready.

![Private update before selecting a signed file. Choose file is on the left and Install on Pi is on the right.](images/install.png)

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

If the Pi stopped for space or paused partway through, follow the [steps for the message Link shows](#if-the-connection-drops-during-installation).

- **Previous version restored** means the Pi returned to the earlier software. Keep the recovery files and check what failed.
- **Delivery uncertain** means the laptop did not receive a complete answer. Check the inbox and history on the Pi before using **Check now → Review transfer**. Reviewing a transfer records what you checked. It cannot approve or retry an installation.
- **Install result unknown** or **recovery needs attention** means stop. Leave the Pi powered and check its saved update history. Do not resend, erase the card or keep pressing Install. If available, use **Check install** after the Pi recovers. Keep your pairing and ask for help with the saved result.

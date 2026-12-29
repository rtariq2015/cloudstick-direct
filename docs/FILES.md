# Find your files and check a backup

[Home](../README.md) · [Set up your accounts](START-HERE.md#4-connect-your-accounts) · [Pair a laptop](START-HERE.md#6-pair-your-laptop) · [Update help](UPDATING.md)

## Where did my file go?

The **USB drive** holds your original working files. **Filen** can back up eligible files from across that drive. The **website** shows just the folder you picked in **Storage & login**. CloudStick Link lets you check the Pi from your laptop.

For this example, choose **Trip** as the website folder and **DeskPi** as the Filen destination. Substitute your own names. Keep a separate copy of the originals on your computer.

| Where you put a sample on CLOUDSTICK | Where to look in Filen after backup | Where to look on the website |
| --- | --- | --- |
| `Trip/hello.txt` | `DeskPi/Current/Trip/hello.txt` | **Files → hello.txt** |
| `Trip/Tickets/day.txt` | `DeskPi/Current/Trip/Tickets/day.txt` | **Files → Tickets → day.txt** |
| `Notes/todo.txt` | `DeskPi/Current/Notes/todo.txt` | Outside the shared folder, so it stays off the website |

## Copy, eject and check

1. With the Pi powered and online, connect a USB **data** cable to the Pi's USB port and to your computer. A charging-only cable cannot carry files.
2. Open **CLOUDSTICK** in the computer's file manager. Copy small, harmless samples to the folders above. Close them after checking each copy.
3. Choose **Eject** next to **CLOUDSTICK** and wait for confirmation. This tells the Pi that the computer has finished writing. Leave the Pi powered. Give the Pi time to scan and back up.
4. On the Pi, open **Home → Backup details**. Review anything waiting, skipped or needing attention. A queue showing zero cannot tell you whether a specific file arrived.
5. Sign in to [Filen](https://filen.io/) with your Filen account. Open your destination, then **Current**. Download each file to a separate folder. Open it and compare it with the original. Keep the originals if a copy is missing or different.

## Download a file from the website

1. Get the address from CloudStick. For a public website use **Accounts → Check website** and the verified website link. [Set up sharing](START-HERE.md#optional-public-website) first if you want a public address. Never enter your password if the browser warns about the public site's certificate.
2. Open the verified link in a private browser window. Expect a sign-in prompt. Use the **website** name and password you set in **Storage & login**. Keep the recovery password for recovery.
3. Choose **Files**. The website's **Home** starts *inside* the shared folder. If you chose Trip, look directly for **hello.txt**. Open **Tickets** for a file inside that folder.
4. Select the **down arrow** on the right of a file. Open your browser's downloads, then compare the saved file with your original. Close the private window when finished.

![CloudStick Files showing sample folders and the download arrows beside hello.txt and packing-list.txt](images/website-files.png)

If files appear to a new visitor before sign-in, stop sharing and get help immediately.

## If something looks wrong

| What you see | What to check |
| --- | --- |
| The website opens but looks empty | Confirm that the sample is inside the exact shared folder. Eject the drive, wait for scanning and choose **Refresh** on the website. Files elsewhere on the drive may still reach Filen. |
| A backup appears to be missing | Confirm the Filen account and destination. Look under **Current** and check **Backup details** for a warning. Keep the original. |
| The drive has disappeared after eject | Ejecting takes the drive off the computer. Let the Pi finish. When idle, if you have separate Pi power, reconnect only the USB data cable to use the drive again. If power is uncertain, leave the cables alone. |
| Link says **No recent report** | Choose **Check now** and look at the time of the last result. Check Home on the Pi if it stays unclear. **Scheduled** only says a check is planned. |
| The website asks for the wrong password | Use the website login you chose during setup. Filen, Tailscale and the Pi each have their own sign-in. |

If you ask for help, share the step, application version and exact error. Hide passwords, codes, personal file names and network addresses.

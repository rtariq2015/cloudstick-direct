# Protected backup candidate

The [fresh installer candidate](../image/BACKUP-R4.md) stages one protected worker for new installations. The original physical card and any existing accounts are unchanged. Use an empty destination dedicated to this device and a fresh private queue. Do not point the legacy sync service or another device at the same destination.

## Saving files with Preview 42.16 dev6

1. Finish copying and close any open files. Keep the Pi powered and leave the cable connected.
2. Select **Eject** or **Safely remove** on the computer. Wait for the computer to confirm. If it reports the drive is busy, close the file and try again.
3. Leave the Pi running. After the Pi detects that the computer released the drive, it waits for a fresh view and checks the files for at least five minutes. Uploads and checks can take longer. Look for verified backups on the Pi. An eject confirmation alone only covers the computer’s part.

If the Pi keeps waiting for eject, check that the computer actually released the drive. Some systems only unmount it. A sleeping laptop or a pulled cable can leave the drive loaded. The Pi will keep waiting in that case. Older queued copies can still upload.

If you see **Check Filen conflict**, compare the file in Filen with the one on the USB drive. CloudStick keeps the pending version locally. Save the existing Filen file in a separate safe location before moving it out of the way. Let CloudStick retry. Use a dedicated destination with one writer. A second writer could change a file between the final check and the upload.

## Browsing Filen

For a USB file named `Work/December/Report.txt`, the backup path under the chosen destination is `Current/Work/December/Report.txt`. The website presents the shared folder from USB. The backup covers eligible paths from the drive root, so that shared folder also appears inside Current.

Before replacing a previously verified file, the worker copies the old remote version to `History/<SHA-256>/<original path>` and verifies the archived bytes. A late retry for an older version goes directly to History. Reverting a file to earlier content queues it for Current again. Deleting a USB file leaves its backups in place. The site and Filen can therefore show different lists. History has no automatic expiry. Pattern characters such as brackets and braces currently defer upload. Conflicting files stay queued and occupy private storage until the naming conflict is resolved.

## What the checks establish

A scan opens a read-only FAT32 loop mount, checks its backing path and rejects unexpected mounts. The development scanner waits at least five minutes after the first stable read, requires at least one intermediate matching digest and checks the frozen copy against the same SHA-256. New files are rehashed at intervals of at least a minute. A changed size, timestamp or observed digest restarts the wait. A missing scan or restart also discards the observations. Existing short scheduling fixtures explicitly use a 60-second window. The installed worker uses the five-minute default. It rechecks metadata during each read. The worker targets a 30-second polling interval and rehashes known files after 300 seconds to detect changes hidden by FAT timestamps. Times are minimum delays. Slow storage or a long transfer can delay the next scan.

The worker requires a release signal from the matching USB monitor and a later read-only mount. On the supported Pi image, it checks the open directory with [statx](https://man7.org/linux/man-pages/man2/statx.2.html) and requires the unique mount ID available since Linux 6.8. The ordinary mount number can repeat after a refresh. A system without the unique ID leaves new capture paused. It rechecks the release while scanning and holds a shared lock to prevent automatic reload during the scan. A pause of any length on a loaded drive does not authorize a scan. Releasing a drive after cancelling a copy can still leave a partial file. Only the sender knows the intended contents. Existing queued versions from earlier software keep their original evidence. The optional expected-digest map in `scan()` supports a trusted sender. No host integration currently supplies that map.

An occupied Current file must match the pending bytes or the tracked previous version with verified History. An occupied History file must match the version being archived. A retry can verify a matching file without uploading it again. The worker keeps its last successful publication record until it verifies the replacement.

The queue stores private copies next to a durable SQLite index. Keep this on separate private Pi storage outside the source, dedicated to one binding. Production defaults reserve 10.25 GiB of free space. A pending version can consume up to its full file size. Low space defers staging. Upload operates on one version at a time. A full download comparison precedes marking that version verified and freeing its staged bytes. Failed attempts back off from 30 to 300 seconds. A restart retains pending copies but resets retry delays and quiet periods. Remote retention and pruning are unresolved. Files removed from the USB may still have queued versions. Hidden files, temporary names, special files, links and overly deep paths are skipped.

## Post-37 backup changes

For dev6, apply [the activation guidance](../image/dev6-backup-guidance.patch) once to the staged dev5 helper source after the earlier backup patches. Replace all four protected worker modules together. Include the matching [USB monitor](../../usb-recovery/README.md) with the release-specific storage and radio pins, and the desktop dashboard. Check that the installed monitor and worker both match the candidate before using the drive. A package-only change can leave an older installed monitor in place and prevent new captures.

For old builds, keep the original `image/backup-r4.patch` and their matching worker sources. The historical build recipes reverse the activation text and worker changes to reproduce the earlier versions. The activation screen reports a minimum of 300 seconds (5 minutes). The scan target is 30 seconds between transfers. The actual wait can be longer.

For files that may stall in transit, run `python3 -B copy_ready.py` on a Linux laptop with Python 3.11 or later, Tk and renameat2 support. Choose finished, ordinary files smaller than 4 GiB, then choose an eligible folder on the USB drive. The optional sender copies each file under a hidden temporary name, flushes and reads it back, checks the source again and renames the file without overwriting a destination. It requires a trusted local USB mount with a single writer. If interrupted, a hidden partial file may remain. Check the original before removing any leftover. The confirmation covers the laptop copy only. The Pi still has to observe stable data and verify cloud readback. Safely eject after using either the sender or an ordinary copy.

Once the worker observes a different digest, an older queued version goes to History on retry, even across a restart. A prior Current stays in place until the replacement settles. A change that has yet to be observed cannot retract an upload already in progress.

A matching interrupted queue copy can be reused after stable source checks, file identity, ownership, mode, link count and content verification. The worker still requires the free-space reserve. Unknown files stay private. The service journal reports changes in retained entry counts and files waiting for space without logging paths. Inspect storage when those counts persist.

Run backup unittest discovery with the patched installer setup and agent directories on PYTHONPATH. The sender tests use disposable files and simulated time. They do not establish physical FAT32 behavior.

## Post-36 storage recovery

The single writer uses Linux unnamed temporary files on the private ext4 queue filesystem. A partial copy has no directory entry. The kernel frees it if the process exits. After checking and syncing the data, the worker records the payload identity, links it into the queue through its own open descriptor and syncs the directory before publishing the job. This requires O_TMPFILE and /proc/self/fd support. Failed staging defers the file.

A transfer uses a dedicated directory per blob. Cleanup follows the exact relative path using directory descriptors without following symlinks. It removes a redundant transfer link only when it still names the queued inode, then removes empty directories. On reopen, a tracked leftover payload requires matching identity, digest, size and a verified job for the same path before deletion. Pending or unknown bytes stay private. An interrupted enqueue may therefore retain a copy until a matching job verifies. Older unmanaged leftovers are preserved. Never bulk-delete files based on their names.

## Validation boundary

Run offline unit tests with python3 -B -m unittest discover from this directory. guest_trial.py requires a disposable ARM guest. Its fake transport substitutes the network boundary and intentionally holds synthetic content in memory. The actual adapter streams in 256 KiB chunks, reuses the installer helpers for the pinned client and checks account identity before transfers. No live Filen operations or actual concurrent USB host writes are part of this test.

Before deployment, independently review queue isolation, account binding, destination naming, source identity and cooperation with Guardian and the refresh service. Validate on a separate authorized test destination, check resource use and recovery under sustained writes, and confirm the original direct-sync path is disabled before switching. The existing website does not report this candidate's queue.

## Offline ARM trial

The disposable guest uses a synthetic 64 MiB FAT32 image on a read-only loop device, a private test queue and no network adapter. The first run deferred every copy because the unexpanded guest had less than the trial reserve of 256 MiB available to the unprivileged worker. The repeat uses 128 MiB only inside guest_trial.py. It waits for the real quiet period, queues three files in two folders, skips a partial file and simulates an unavailable destination. A separate boot runs the trial again against the same queue, compares the downloaded content and checks the remote fixture against the originals. The test harness starts the worker on both boots. Production service startup and sudden power loss remain untested.

## Direct upload comparison

Keep temporary copies as the preferred candidate for unattended backups. Run python3 -B -m unittest -v here to repeat the offline cases. test_direct_comparison.py streams an observed source into a simulated receiver, drops the connection after one block, then checks unchanged, deleted and overwritten originals. It also changes a file during transfer. The direct retry succeeds for the unchanged file. Once the original bytes disappear the direct retry cannot reproduce them. A completed private copy survives both cases and is removed after verified readback.

On the virtual Pi, the same three stable FAT32 files matched on both paths. The protected queue held 16,777,230 bytes of content before sending and zero pending file bytes afterward. This excludes database and filesystem overhead. The direct experiment created no local payload copies. Its in-memory receiver represents the remote end. The pinned ARM client confirmed standard input support in upload help only. This does not measure real client buffering, network throughput or flash wear. No coverage is claimed for files lost before the queue finishes saving them.

## Power loss after a queue commit

The local post-35 R2 worker requires SQLite DELETE journal mode and synchronous EXTRA on every connection. This syncs the parent directory after the rollback journal is removed. An unsupported mode stops startup and preserves the queue. The storage device must honor writes and flushes. On the virtual SD controller use write-through caching for the encrypted overlay. An application setting alone cannot recover acknowledged writes discarded by an underlying disk.

Run `python3 -B -m unittest test_durability` from this directory with the installer setup and agent modules on PYTHONPATH. The process-exit regression covers a committed job after removal of its original. VM tests additionally require a disposable writable disk retained across two boots, a simulated remote store and a forced stop halfway through upload or verification. On reboot require a healthy index, one pending matching payload, and exactly one verified job after retry. Keep unindexed transfer directories for inspection.

## Revision 2 recovery and transport

* Startup checks the existing SQLite index before use. Missing, empty or incomplete indexes in a previously initialized queue stop automatic startup. Preserve the entire directory for recovery. Do not rebuild the index by deleting the marker. Unidentified payloads and unrelated transfer directories stay private and untouched. They may consume space after an abrupt exit. The unindexed count in recovery_status() is recomputed on request.
* A missing or unreadable payload or a digest mismatch marks the version damaged and takes it out of the network retry loop. recovery_status() reports damaged and repair_exhausted counts. The ordinary pending count includes damaged versions. The scanner requires fresh stable observations and the recorded digest before replacing damaged bytes. It commits a replacement before removing the previous path. One automatic replacement per version is allowed. Missing originals and repeated damage need attention. No dashboard alerts are wired yet.
* For each native command the worker snapshots the private login file into a sealed Linux memory file. The account check and its corresponding client process inherit that same descriptor. A later login change requires another successful identity check for the next command. A failed check stops that transfer. No credentials are copied to the queue. Confirm that the pinned native client accepts the descriptor path with an isolated account before activation. The offline credential test exercises real child processes with a stand-in client and artificial values.
* Each upload and readback is bounded independently. The wall time limit is the larger of 30 minutes or five minutes plus the file size divided by 64 KiB/s rounded up to whole seconds. The maximum FAT32 file therefore allows 65,836 seconds per direction. A readback without a returned block for five minutes stops at the next watchdog check. The upload client exposes no progress stream here, so only the size-based deadline applies to upload. Slower connections may still exceed these bounds. A simulated clock tests slow transfers without writing gigabytes or waiting hours.

## Revision 3 scan scheduling

After a scan, the worker allows up to eight send attempts. It checks the 30-second deadline before starting each one. An idle queue waits only for the remaining interval. An exhausted batch returns immediately to scanning. This preserves each job’s own retry delay and allows several quick uploads without waiting 30 seconds between them. A single slow upload and its readback can still delay the next scan. This worker does not scan concurrently with a transfer.

Run python3 -B -m unittest -v test_worker from this directory to reproduce the scheduling tests. Two simulated uploads each fail after 301 seconds, longer than the maximum retry delay. A third file appears after the first attempt. Revision 2 missed it through six attempts. Revision 3 observes it after the first attempt and queues it after the second. The test deletes the third original once staged and verifies that all three versions are recoverable when connectivity returns. The test clock advances without waiting for real network time. Other cases cover fast retries, idle time and a busy queue.

## Revision 4 retry priority

The worker attempts at most three new versions before giving the earliest eligible retry a turn. If no new work is ready it can retry sooner, once the delay has expired. Tied retries use queue order. The counter carries across scans, including when a single slow transfer consumes an entire batch. An unsuccessful retry receives a new deadline. This is a bound on opportunities, not elapsed seconds. Other overdue jobs ahead of a file also need their turns. As before, restart clears in-memory timing and the counter, while stored attempt counts distinguish retries from new files.

The worker tests cover an original removed after a failed attempt, new files continuously arriving through 24 transfers, and several retries repeatedly failing together. The reviewed standalone revision stored siblings separately. The integrated layout above supersedes that design and needs its own review.


## Preview 35 R2 conflict protection

The pinned client interprets an existing directory destination as a request to put a file inside it. The original flat test fixture missed this behavior. Before uploading or copying to History, the worker creates the parent and checks a bounded JSON listing of that parent. It defers a conflicting directory, a duplicate or ambiguous name, a malformed response or a listing larger than 1 MiB. Archival also requires the source to be a file. A transfer uses the parent directory with a trailing slash and retains the original basename. The worker still verifies the resulting path and bytes.

The same path cannot represent both a file and a directory. A conflict leaves the original in place and the new copy pending with normal retry delays. No automatic deletion, renaming or merging occurs. The guard assumes one writer in a dedicated destination. Listing and writing are separate calls. An independent writer can still race the checks. Test native client behavior in a dedicated account before real use.

Run python3 -B -m unittest discover from this directory. The hierarchical fixture includes file and directory replacement, retries across queue reopen, Current and History collisions, failures during listing, and a directory appearing between checking and sending. The two original overwrite cases failed against the previous transport with this fixture.

## Preview 42.16 dev8 interrupted uploads

An upload can arrive at Filen even if the confirmation never reaches the Pi. When the same file changes again, the earlier attempt needs to be resolved before the newest edit can replace Current.

The queue records an intended write immediately before the transfer. After a timeout or restart it downloads Current and checks the length and digest against that attempt and the previously verified copy. When it finds the intended bytes, it also checks the required previous copy in History before recording success. When the original state is unchanged it can retry normally. An unexpected replacement, a missing occupied file or an unverified archive keeps that path pending. A different path can still progress.

Use one backup writer per destination. The update adds a table to an existing queue. It cannot reconstruct proof for an ambiguous upload from before the update. Keep the original and investigate an existing conflict separately.

Run `python3 -B -m unittest test_current_recovery` in this directory for the ten offline recovery tests. Run `python3 -B -m unittest discover` for the full backup suite. See the [virtual Pi procedure](../image/virtual-pi/README.md) for the two-boot trial.

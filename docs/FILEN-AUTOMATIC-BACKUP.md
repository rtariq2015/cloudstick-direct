# Independent Filen automatic USB backup

Updated December 8, 2026. The owner installed Filen on the Raspberry Pi and enabled
an independent native Local Backup service. The final owner terminal result was
`UnitFileState=enabled`, `ActiveState=active`, `SubState=running`. This is a dated
observation, not continuous monitoring or proof that every USB file has uploaded.

The CloudStick website does not start, schedule or control this backup. Its Backup
button was not deployed as part of this work. The website, USB gadget architecture
and existing read-only USB refresh mechanism were preserved.

## Installed configuration

| Setting | Value |
| --- | --- |
| Client | Filen CLI 0.3.1, ARM64 |
| Executable | `/opt/cloudstick-filen/filen` |
| Service | `cloudstick-filen-usb.service`, running as `pi:pi` |
| Backup source | Existing read-only USB view, `/mnt/cloudstick_ro` |
| Cloud destination | `/CloudStick-USB-Backup`, created by the owner |
| Native mode | `localBackup`, continuous |
| Quiet setting | `--debounce-ms 60000` (60 seconds) |
| Periodic scan | `--safety-net-secs 300` (5 minutes) |
| Native concurrency | 1 |
| Native I/O budget | 4,194,304 bytes; this is not a total process RAM limit |
| Restart policy | Always restart after exit, with a 15-second delay |
| Shutdown | SIGINT to the control group, up to 20 seconds before forced termination |
| Startup | Enabled for `multi-user.target`; a reboot test has not been performed |

The exact installed unit is retained as a
[reference service definition](reference/cloudstick-filen-usb.service). It is not
connected to the existing installer and is not automatically installed by this PR.
Its SHA-256 is
`8b3c8b993563a3ce5c8b8d2b5304b817ba573573b2f9cf37fc2df317fd9f18a2`.
The retained executable SHA-256 is
`a6064e3fc0f4e57bb0b437e125aa6c0a23aa6bdfc5d3bd19b560c9731ff5f5e8`
(34,816,080 bytes). The executable itself is not included in this repository update.

## How it works

Filen monitors the existing readable USB folder and uses its own synchronization
database, change detection and transfer implementation. There is no additional
backup engine, uploader, catalogue or website API in this automatic service.

The 60-second setting delays notification-driven synchronization while changes
continue. Filen also performs its native periodic scan every five minutes. An
initial scan can upload files already present; the quiet setting is not a promise
that every upload starts exactly one minute after a file finishes saving. Neither
timer proves that a separate USB host has completely flushed a file.

Native state is preserved under
`/home/pi/cloudstick-filen/usb-auto-20261208-r1`, with separate `config` and `home`
directories. Keeping that state allows subsequent passes and process restarts to
reuse Filen's synchronization history. Do not recreate or delete the profile to
make a check pass. The observed unchanged-file passes transferred zero files and
zero bytes; this demonstrates tracking for those fixtures, not global deduplication
of identical content at unrelated paths.

Local Backup is the selected one-way backup mode: local disappearance is not a
request to mirror deletions into the cloud. The generated test retained a
destination-only file. Files and subfolders keep their layout; the observed nested
fixture was `Reports/2026/nested-test.txt`. Changed-file text was also observed in
Filen. This does not establish version retention, rollback or every filesystem
metadata attribute.

## Installation and authentication record

1. Reused the retained ARM64 client; the owner installed it in a root-owned program
   directory and successfully ran `--version` on the Pi.
2. The owner completed private login and a fresh-process identity check. A system
   keyring was unavailable, so the owner chose Filen's private unencrypted auth-file
   fallback. No credential contents are included here.
3. The existing maintenance account could not read the USB mount. The independent
   service therefore uses the existing `pi` account, which passed the USB access
   checks; maintenance permissions and mount options were not loosened.
4. Created a separate private native profile for the automatic service, preserving
   the earlier test profiles and saved authentication.
5. Copied the hash-verified unit into a new root-owned directory, linked it with
   systemd, and reloaded systemd. Existing services were not replaced.
6. Corrected an administration check that compared systemd's `/etc` symlink path
   literally with its `/opt` target. This check had stopped before activation;
   no service definition or backup setting needed correction.
7. The owner ran `systemctl enable --now cloudstick-filen-usb.service` and supplied
   the enabled/active/running result. A later screenshot showed both expected
   generated test-file lines after the requested permanent-folder navigation.
   The screenshot does not display the parent folder breadcrumb.

The service reads the owner's existing auth file at
`/home/pi/cloudstick-filen/config/filen-cli-auth-config.txt`. That path is a
configuration reference, not a credential value. The auth file, native database,
private home/cache, screenshots and raw device logs are deliberately not published.

## Practical verification performed

These are owner-run results from synthetic files, not scanner or patient data.
Repository publication did not reconnect to the Pi or rerun these tests.

| Check | Observed result | Evidence limit |
| --- | --- | --- |
| Small native upload on Pi | 1 generated file, 27 bytes uploaded; expected text visible in Filen | Visual contents, not checksum readback |
| Native Local Backup first pass | 2 files, 62 bytes; 2 cloud directories created | Generated local fixtures |
| Folder structure and retention | `Reports/2026/nested-test.txt` present; earlier destination-only file retained | Narrow generated example |
| Same fixture, new process | 0 planned actions, uploads, downloads, bytes or deletions; no reported errors/conflicts | Demonstrates persisted unchanged-file avoidance for that fixture |
| Quiet-save experiment | First upload event 61.809 seconds after final write; all 9 expected lines later visible | Automated result remained **INCONCLUSIVE** because final-output validation failed; no exact readback; not repeated |
| Actual laptop → USB → Pi → Filen | Initial generated USB file uploaded: 1 file, 38 bytes | Used actual USB connection and existing refresh |
| Modify through laptop USB connection | Appended text; Pi saw 63 bytes; both expected lines later visible in Filen | Exact update-event timing and remote hash not captured |
| Unchanged actual-USB passes | Repeated zero-action/zero-upload passes, including 3 after native process restart | Existing native database reused; no third test watcher |
| Independent service startup | Enabled, active, running | Dated owner terminal snapshot; reboot not exercised |
| Permanent-folder visual check | `usb-test.txt` showed the two expected lines | Owner navigation requested; screenshot has no parent breadcrumb or remote checksum |

Expected visible USB test contents:

```text
CloudStick USB automatic backup test.
Updated from the laptop.
```

## USB refresh and remaining limitations

The existing refresh mechanism was left running unchanged. The actual USB tests
demonstrated new-file visibility and updated cloud text during normal use of this
setup. They did not measure every refresh transition or deliberately create a
sustained missing-mount condition.

Before each service start, the unit checks that the source is a mountpoint and a
read-only VFAT mount. Failed prestart checks prevent the client from starting, and
systemd is configured to retry. Local Backup avoids propagating source deletions
to the cloud. These configured protections do not substitute for a live test of
mount loss and recovery while the client is already running.

Still unverified: deliberate whole-mount outage/recovery, reboot operation, full
USB backup completion, exact remote checksums for the actual USB fixture, large-file
and combined resource behavior, scanner transfers, power-loss recovery, and a
coherent filesystem snapshot during concurrent writes by another USB host. The
separate maintenance service's 64 MiB limit does not apply to this pi-user unit.
No hardware certification or universal completed-write guarantee is claimed.

Earlier helper/reviewer failures and consumed attempt budgets remain historical
evidence. The simplified service uses native Filen directly. A routine check's
claim that `sudo` was absent contradicted its displayed input; the coordinator
rejected that sole finding without relabeling the review as accepted. No new
whole-application or installer approval follows from this publication.

## Owner controls for the installed service

Read status without exposing file names or credentials:

```sh
systemctl show cloudstick-filen-usb.service --no-pager --property=UnitFileState,ActiveState,SubState
```

Stop and disable automatic startup when intentionally administering this service:

```sh
sudo systemctl disable --now cloudstick-filen-usb.service
```

Enable and start the already installed service:

```sh
sudo systemctl enable --now cloudstick-filen-usb.service
```

These controls do not delete the native profile, credentials, USB files or cloud
backups. Preserve those artifacts. Raw journal output may include private file
names and should not be posted publicly.

See [current project status](PROJECT-STATUS.md),
[next steps](NEXT-STEPS.md) and [known issues](KNOWN-ISSUES.md). The previous experimental backup implementations
are retired and preserved in Git history under closed PR #8.
They are not part of the maintained automatic backup architecture.

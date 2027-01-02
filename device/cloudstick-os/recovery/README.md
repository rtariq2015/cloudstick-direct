# Background recovery candidate

This is an offline candidate for CloudStick OS. The admitted installer and deployed systems are unchanged. Build into an empty private directory with `python3 -B build.py DIRECTORY`. The builder verifies both installer inputs and preserves their existing Wi-Fi budget, rollback and Guardian checks. Run `python3 -B -m unittest` here. From tests, set CONTROLLER_SOURCE to the generated wifi_controller.py and run test_wifi_budget and test_wifi_selection.

The existing Guardian timer samples service state and checks the local page independently of Tailscale. Look for the messages in the Guardian journal. A running Filen process says nothing about file completeness. HTTP 503 can mean storage is unavailable. No HTTP result initiates a restart.

With recovery enabled, two observations of a disconnected, auto-connect-enabled wlan0 at least 45 seconds apart allow a discovery request. NetworkManager still chooses whether to join a saved network. Attempts are recorded before requesting a scan. Allow at most two per outage per boot, at least five minutes apart. A confirmed active profile clears the outage counter. No forced Wi-Fi connection, password entry or captive portal acceptance.

The recovery.conf drop-in applies only to cloudstick-direct-ui.service. Systemd retries after ten seconds, allowing three starts including the initial start per five minutes. An explicit stop stays stopped. If the start limit is reached, investigate the failure before restarting. No automatic reboot or storage action.

## Disposable guest acceptance

Use an isolated ARM guest with the website candidate, synthetic settings, the original UI service and its recovery.conf drop-in. Check the authentication challenge before and after each of two forced process exits. Verify changed process IDs and automatic restart counts. The third rapid exit should reach the start limit. After operator intervention, explicitly stop the unit and verify it remains inactive past the retry interval. Test disconnected scans with synthetic command results only. Never exercise crash injection on an installed device.

## Wi-Fi recovery messages

A skipped switch leaves monitoring active. The controller distinguishes a scan pointing back to the current profile (WIFI_SAME_PROFILE), a lookup with no unique confirmed match (WIFI_PROFILE_UNRESOLVED), no suitable alternative (NO_ELIGIBLE_ALTERNATIVE), and connection changes before activation (WIFI_RECHECK). These messages omit network names and profile IDs. The scan limits, activation checks and rollback rules stay the same.

Run `python3 -B -m unittest` here to exercise the generated controller and Guardian with simulated Wi-Fi replies. This does not exercise a physical radio.

## Optional radio recovery for the Pi Zero 2 W

The offline builder also emits radio_recovery.py, cloudstick-radio.service and
cloudstick-radio.timer, plus nine service drop-ins named 90-radio.conf. The installed user-level Guardian stays unprivileged.
The separate system service makes its own observations. It does not trust the
user's Wi-Fi state file or accept arbitrary commands or device names. The timer
is not enabled by the builder. GUARDIAN_DRIVER_RESET and GUARDIAN_REBOOT both
default to no. Reboot requires both options. Leave them off pending review.

* The timer waits five minutes after startup and samples about once a minute.
  A decision requires a managed, enabled, disconnected wlan0 with autoconnect,
  no carrier, and one matching Broadcom SDIO function. Three distinct recent
  kernel fault timestamps across samples and five minutes of disconnection are
  required. An ordinary lost access point or failed Internet probe is insufficient.
* The companion checks USB detachment, a read-only backup source, storage and
  installer locks, refresh and maintenance activity, and rechecks Wi-Fi before
  acting. It tries a targeted unbind and rebind once. An interrupted reset leaves
  a pending binding for same-boot restoration by the service cleanup path.
  Cleanup requires opt-in and the same admission checks as a normal run. The
  two binding writes allowed per reset include the first attempt. Each consumes
  its allowance durably before touching sysfs. Exhaustion requires inspection.
  It never unloads a kernel module or resets the SD host.
* Reboot requires fresh evidence after reset, another five-minute observation
  window, inactive Filen and USB gadget services, an unloaded mass-storage
  module and exclusive POSIX locks on the dpkg frontend and database. The companion never stops those services.
  With continuous Filen running, automatic reboot stays blocked. The reset
  must have returned successfully with a verified driver and interface identity.
  A failed reset, unfinished attempt, or legacy record without verification
  blocks escalation even if later cleanup succeeds.
* The root-only state directory /var/lib/cloudstick-radio holds the action
  history. Each attempt is recorded and flushed before the operation. A reboot
  request is single-use across boots. A return to health, a changed device or
  a long observation gap after reset blocks escalation for a later outage.
  Inspect persistent lockouts manually. No automatic rearming is provided.
* The fallback cannot recover a missing device, a completely hung kernel, or a
  driver that produces no recognized fault. An SDIO write blocked inside the
  kernel may outlive the systemd timeout. Hardware validation with an independent
  console and a verified recovery path is required before enabling this feature.

For local verification run the unittest suite above and systemd-analyze verify
on both units. The isolated ARM test uses synthetic driver observations and
accelerated timestamps. Only the disposable guest exercises the real systemd
reboot request. Do not inject driver faults on a live storage device.


### Radio recovery coordination

The units and their generated service drop-ins form one candidate. Do not enable
a partial bundle. The recovery service takes an exclusive admission lock. The
participating units take the shared side in an ExecCondition before startup.
Once recovery has the lock, it verifies the loaded conditions and checks for
in-flight activity. A volatile shutdown marker prevents new participating
starts after the reboot request, including when the outcome is uncertain.
It clears on boot. A rejected shutdown may require manual inspection.

While holding the existing storage operation and installer locks, recovery
verifies the pinned storage coordinator and calls its idle check. Only idle or
completed transactions qualify. A paused desktop, an unknown transaction,
or an unrecognized coordinator blocks the attempt. The backup mount must be
read-only VFAT at the filesystem root. Its whole read-only loop device must
match the device number and inode of /piusb.img with zero offset and size limit.

The checks cover participating units and cooperating lock users. They cannot
exclude an unrelated administrator changing devices directly. Validate the
installed service definitions, lock paths, storage layout and boot behavior
on supervised hardware before deployment. Keep both actions off until review.

### Revision 3 shutdown and service conditions

Build the companion and its storage overlay together. The overlay directory
uses paths relative to the guest root. It includes the guarded coordinator,
legacy storage modules, updated backup and restore checksum manifests, and
the guarded USB refresh script. The offline builder checks the original
inputs before deriving the new dependency hashes. The companion checks the
installed overlay against its own pins before admitting recovery. The base
installer and current physical installation are unchanged.

The storage coordinator and legacy maintenance entry points check the
shutdown reservation after acquiring their locks, before yielding to the
caller. Refresh performs the same check after its backup lock. The marker
remains in /run after Guardian exits. It blocks later work until reboot even
if shutdown is delayed. A failed shutdown can therefore require intervention.
Only a successful boot should normally clear the marker.

Before radio recovery, the companion queries systemd for the effective
ExecConditionEx records over the system bus. It requires the exact executable,
argument vector and privileged flag for the admission command. A missing
guard, altered argument boundaries, or an ignored failure does not qualify.
Missing system bus access blocks recovery. Validate all participating units
on the target before use. Direct changes outside the coordinated tools are
outside this protection.

These files are an offline test bundle. No live installer manifest or existing
backup archive is rewritten. Treat the full bundle as a unit for independent
review and any future installer integration.

## Wi-Fi disconnects and Restart Pi in Link

On the dev21 **AutoTimers** test image, setup starts both Wi-Fi recovery and
clock checks once installation passes its checks. They start again whenever
the Pi starts, even when the laptop is off. If setup asks for another
startup to verify the services, both wait for that check to pass.

Guardian still looks for saved networks. The Pi
can restart itself if it loses Wi-Fi for long enough and the drive and
backups are safe. An internet outage alone, a website error or a failed
cloud login will never trigger this restart.

The first dev21 image left Wi-Fi recovery off. The **WiFiAuto** image
enabled Wi-Fi recovery alone. On an installed Pi with the matching dev21
recovery package, you can change these settings without erasing the card.
Wait for installation to finish first.

* To check the setting, run `systemctl is-enabled cloudstick-wifi-recovery.timer`.
  To check whether it is running, use `systemctl is-active cloudstick-wifi-recovery.timer`.
* To turn recovery on, run `sudo systemctl enable --now cloudstick-wifi-recovery.timer`.
* To turn it off, run `sudo systemctl disable --now cloudstick-wifi-recovery.timer`.

The clock check runs about every five minutes. It first looks for normal
network time sync. If that is unavailable, it can correct the time only
when two trusted web sources agree and the safety checks pass. With no
network, a warning can remain until a later check succeeds.

* To check startup and current status, use
  `systemctl is-enabled cloudstick-clock.timer` and
  `systemctl is-active cloudstick-clock.timer`.
* To turn the clock checks off, run `sudo systemctl disable --now cloudstick-clock.timer`.
  To turn them back on, run `sudo systemctl enable --now cloudstick-clock.timer`.

You can turn either timer off independently. Finishing an interrupted setup
after the defaults were saved keeps your choice. Automatic software updates
and driver reset settings are separate. A restart already requested can
still finish.

### When Wi-Fi recovery can restart the Pi

* Once the timer has seen a stable connection for a minute, it watches for
  ten minutes of continuous disconnection. It checks about once a minute.
  Turning Wi-Fi or auto-connect off disarms recovery. An uncertain reading
  or a gap over three minutes starts the wait over.
* If the drive is mounted on a computer, recovery waits. Use **USB drive**
  in Link to eject CLOUDSTICK while you still have a connection. The cable
  can stay attached. Pulling it out does not count as a safe eject. Even
  with the cable unplugged, the Pi must see an unloaded drive and a matching
  record that the backup worker captured that eject. Recovery keeps the
  drive unavailable for writes while preparing to restart. An installation,
  update, restore or unsafe backup state can also block the restart.
* A pending upload can wait through a restart only when the backup worker
  proves its local copy and queue are intact. It must be between jobs. A
  long check can take several attempts. The worker checks for cancellation
  and a 35-second budget between 256 KiB reads. It resumes in memory only
  for the same unchanged file and discards invalid progress. A stalled read
  must still return first. While the check makes progress, the worker
  postpones upload attempts that would invalidate the check. The wait
  expires after 150 seconds without progress, excluding time spent on a
  successful routine scan. After 30 minutes including scans, the worker
  gives uploads a turn even if the check is still in progress. A slow
  read can still delay that turn. Updates and reconnects need a clean,
  empty queue.
* The Pi saves its restart request before sending it. It blocks repeated
  automatic restarts until the Pi has started and Wi-Fi has been stable for
  fifteen minutes. If the restart command cannot start, the Pi releases its
  own backup hold. A failure to read the boot ID or create a new shutdown
  record before launch cancels the request. The Pi waits for a fresh
  stable connection before trying again automatically. An existing
  shutdown record stays protected. If the result after launch is unclear, the
  hold stays in place until the Pi boots again.
* When the Pi is reachable, choose **Remote controls → Restart Pi** in
  Link dev20.12. The Pi must report a compatible restart service. The
  history can be empty. If Link cannot read it, it shows a warning.
  Choose **Check now** to try reading it again. A history message alone
  never grants permission to restart. Confirm on the laptop. The Pi uses the same checks
  without waiting for a Wi-Fi outage. A sent request does not prove it
  restarted. After the Pi comes back, select **Check now → Recovery history**.
  The Pi keeps up to 256 dated recovery events locally. Link shows the most
  recent 24, including recorded scan requests, reasons for waiting and the
  next boot. The history uses fixed messages and excludes passwords,
  network names, file contents and raw logs. History closes when a check
  expires, fails or starts over. Check the date and time. A later boot
  proves the Pi started again but cannot identify what caused that boot.

### If a restart is unconfirmed

1. Leave power connected. Keep the drive safely ejected. Do not send
   another restart or delete the hold file.
2. Check the Pi locally. If it is shutting down, let it finish. If the Pi
   is still running, check for an active shutdown job, pending maintenance,
   an update in progress or storage activity. Wait for those to finish.
3. If no shutdown is pending, the drive is safely ejected and the Pi is
   idle, save any open work. Have the owner perform one normal restart
   from the Pi desktop. If the state is unclear, get help before proceeding.
4. After startup, use **Check now** in Link. Check the new history time,
   confirm the hold has cleared and check backup progress in CloudStick
   Home. Keep the original files until their backups are verified.

### Local test packages

Use the matching dev21 helper, desktop and recovery package together with
an already configured installation and the matching backup worker. Build
in isolated, empty staging directories. The local helper build uses base
`0e3c8c75f2155a0dfd2b378922542d499df7e12e`, this candidate’s edits,
`SOURCE_DATE_EPOCH=1700000000` and a 022 build mask. The helper embeds a
source commit, so a release needs fresh pins for its reviewed commit.
Verify the candidate digest against
`image/bundle.py` before using `bundle.py --recovery`, then build the
desktop with `firstboot/build_desktop.py OUTPUT.deb --image-with-card`.
The default staging path preserves the previous dev19 desktop. Build the
separate system units with `recovery/build_wifi.py OUTPUT.deb` and Link
with `laptop/build.py OUTPUT.deb`. Installing the recovery package alone
leaves the timer off. The fresh installer applies the default only after
verification. The first check is due about 90 seconds after startup and can
run immediately if setup finishes later. These packages have not been released.

For a **fresh spare-card test**, use the dev21 desktop, dev21 recovery
and dev20.6 updater filenames listed in
[the image builder](../image/recovery_overlay.py). Run
`python3 -IB image/recovery_overlay.py ASSETS EMPTY_OUTPUT` from
`device/cloudstick-os` with a new output path. The builder checks each
archive before extracting it. Keep the standard fonts, browser packages
and boot settings from the verified blank Zero 2 W base. Replace the
active `/usr/share/cloudstick-card` directory and the first-start package
lists as a unit. Mixing old and new files can leave setup waiting for the
wrong version. Verify that the active kit matches the desktop's
`upgrade-card` copy and that both contain the same helper package.

The desktop starts first. The installer adds the updater and recovery
services only after storage setup has finished and the dev21 helper
matches the installation record. If the Pi needs another startup to verify
the new services, recovery waits for that verification. The installer then
checks the Wi-Fi and clock services, including the clock helpers and their
expected settings. It registers both timers for startup, starts them and
records success only after both are active. If activation reports an error,
setup tries to undo its own timer changes. This cannot undo a clock correction
that already ran. Scheduled software updates stay off. Link is a separate
laptop download.

From the recovery directory run `python3 -B -m unittest discover -v`
with the project installer setup, backup, recovery, automation, firstboot and
laptop modules on the import path. Use a disconnected, disposable ARM guest
for reboot tests. Check the offline queue across boots, continued loss for
an hour, stable return, the manual service and history after a second boot.
Use synthetic files and network observations. Physical Wi-Fi, USB and
end-to-end remote testing still require separate approval.

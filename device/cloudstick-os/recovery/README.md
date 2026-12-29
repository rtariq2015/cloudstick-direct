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

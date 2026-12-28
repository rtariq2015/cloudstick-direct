# CloudStick USB recovery

The fresh-card installer includes this monitor in the helper package. It runs independently of Manager. The original 47-file payload stays pinned. Existing installations receive no automatic change to their service or permissions.

The monitor samples the kernel controller, suspend bit, USB frame number and exported medium every half second. Read the latest status from `/run/cloudstick-usb-watch/status` while the service is active. State changes are also available in the journal for `cloudstick-usb-watch.service`.

| Status | Meaning |
| --- | --- |
| configured | Controller configured, medium present. |
| suspended-media-loaded | Could be a sleeping host or pulled cable. Automatic reset is blocked. |
| ejected / suspended-ejected | No medium exported. The monitor needs to witness release on the same controller to arm recovery. |
| detached / detached-ejected | The kernel reports no connection. The second state also indicates no medium loaded. |
| transition / unknown | Wait for a stable supported configuration. Missing evidence disarms recovery. |
| recovered | USB service restarted and the controller reported detached with media restored. |
| recovery-unconfirmed | Inspect service and storage state before taking any further action. No blind retry. |

## Operating procedure

For dev6 protected backups, finish copying and safely eject on the computer. Leave the USB cable connected and the Pi powered while it checks the files. The USB monitor and backup worker must be installed together. The monitor issues a new release identifier for every observed eject. The worker waits for a fresh read-only view and confirms capture against that same identifier. Automatic reload waits for capture if the backup service is installed. A missing worker or stale confirmation keeps that hold in place. Capture means the eligible files were staged locally. Check backup status separately to confirm the Filen copies.

For USB recovery after safe eject, keep separate power connected if removing the data cable. If the controller remains configured after the drive is released and the link stays suspended with the same frame for three seconds, the monitor can request a single restart of the existing gadget unit. This is a minimum observation period. The restart can take longer. [Linux removable storage](https://docs.kernel.org/usb/mass-storage.html) closes its backing file for a supported eject request. Some hosts only unmount. No observed release means no automatic restart.

If the drive is still loaded, first establish that the host finished safe ejection and the data cable is physically absent. An authorized administrator can run the installed script with Python 3 in isolated mode and the `--confirm-unplugged` option in an interactive terminal. Do not confirm if the host may still be attached, any writes may be pending or ejection is uncertain. The check restarts the gadget only after explicit confirmation and another stable observation. It does not verify cloud contents.

Recovery checks the service files, desktop pause, existing storage coordinator, locks, read-only FAT mount and loop image. Keep power on until the operation completes. If the service manager cannot confirm completion the process retains its locks. Investigate the job instead of killing the process or forcing a module unload. A power loss or forced process kill is outside this guarantee.

## Installation boundary

The two runtime files are `/usr/local/lib/cloudstick-usb/usb_watch.py` and `/etc/systemd/system/cloudstick-usb-watch.service`, owned by root with mode 0644. Fresh setup reserves both destinations before commissioning. After verifying the matching helper, native setup checks both file hashes and uses exclusive writes. It checks the loaded systemd unit, enables it for future boots and requests a start. An absent controller class can skip startup. An empty controller class produces unknown status. Neither case establishes physical recovery. Existing cards still need a separate approved installation. Disable and stop the monitor before removing the two installed files and reloading systemd. Leave the original gadget service and image alone.

Run offline tests from this directory with `python3 -B -m unittest -q` and check the unit with `systemd-analyze verify cloudstick-usb-watch.service`. A hardware trial requires a separately approved safe-eject and reconnect cycle. Check the kernel state, reloaded drive, unchanged image and host visibility. Never infer a successful upload from USB status.

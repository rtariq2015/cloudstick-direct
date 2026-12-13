# Fresh Pi: buttons and commands

For the graphical SD-card workflow, use the [candidate4 SD walkthrough](SD-CARD-INSTALLATION.md).
The laptop stages the verified candidate3 package; the Pi completes native setup.
Exact device/admin approval and physical qualification remain required. The console
procedure below remains an advanced path with its existing safeguards.

**Instructions only. Identify the fresh target independently and explicitly approve physical qualification before execution.** Keep the working CloudStick and its original card untouched. No fresh installation has been qualified.

## Prepare

Use a spare card with Raspberry Pi OS 13 aarch64 for a Zero 2 W. Set Wi-Fi, a distinct hostname, user `pi` (UID/GID1000), SSH and a nonblank password in Imager. Keep **26 GiB + 256 MiB free after OS installation** for the supported 16 GiB virtual USB. A display/keyboard and physical text tty are required; SSH/graphical terminals cannot substitute. Desktop mode requires a desktop already installed.

At the Pi's physical console obtain its public host key and fingerprint:

```sh
cat /etc/ssh/ssh_host_ed25519_key.pub
ssh-keygen -l -E sha256 -f /etc/ssh/ssh_host_ed25519_key.pub
```

In Manager **Devices → Add Device**, enter the fresh device, independently compare that fingerprint, confirm trust and save. Never overwrite the working Pi's identity because an IP was reused. Connection and compatibility checks remain approved live actions.

## Laptop

Follow [Installation](INSTALLATION.md): **Load releases → select candidate → Resolve selected release → Download and verify → Continue**. Choose settings including the intended Filen destination, then **Prepare protected-console plan**. Normal setup needs no publisher key or signing passphrase.

Download the `.deb`, canonical manifest and SHA256SUMS from that same selected release. Review its digest/size on the laptop. These are integrity checks against release metadata, not an independent signature.

## Fresh Pi: separately approved physical-console actions

1. Transfer only those public release files into a new private directory on the independently identified fresh Pi through verified transport or approved media. Keep the package's canonical filename; rename a digest-named staging copy when copying. Do not use the working Pi as a relay.
2. Use the OS tools before executing package code:

   ```sh
   sha256sum -c SHA256SUMS
   stat -c %s cloudstick-installer_0.6.0+candidate3_all.deb
   ```

   Require both checksums to pass, and compare package digest/size with the selected laptop release. Stop on any difference.
3. With explicit administrator approval:

   ```sh
   sudo dpkg -i ./cloudstick-installer_0.6.0+candidate3_all.deb
   ```

   This places inert root-owned installer files; it does not activate CloudStick. Never bypass sudo or pipe a password.
4. Detach USB **data** from any host and retain separate approved power. Switch to a physical text tty. Follow the plan's `configure-usb-boot` instruction only if needed; prepend `sudo` to its displayed `/usr/bin/python3 -I -B ...` command. Retain the backup, manually reboot when instructed and recheck prerequisites.
5. Example core command, for shared folder `qualification` and no Tailscale account connection:

   ```sh
   sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py install-core --shared-folder qualification --tailscale-mode local
   ```

   Use your plan's reviewed arguments. Read the explicit confirmation. Existing checkpoints cover dependencies → Tailscale client → prepare → commission. Website and separate maintenance credentials stay at this console. Stop on an existing install/image, failed stage or uncertain checkpoint; preserve evidence rather than replaying.
6. Selected Filen follows **configure-filen → authenticate-filen only if sign-in was deferred → activate-filen**. Prepend `sudo` to each displayed helper command. Native account sign-in stays local; preserve existing credentials. Activation may upload data and requires account/cloud consent. Source is the whole protected read-only USB view. Do not mount/remount or write the backing image.
7. Tailscale account login, public Funnel exposure, maintenance timers, boot-target changes and manual reboot require their displayed approvals. Planning enables none of these.
8. Verify every actual local postcondition: correct image/mount identity, intended units, website authentication challenge/health and selected optional components. Separately verify a synthetic Filen transfer and cloud readback to the intended destination. A service/checkpoint/acknowledgement alone is insufficient. Return to Manager for explicit approved checks.

## Interruption and limits

Stop and preserve checkpoints/recovery evidence. Never erase state, overwrite an existing image, blindly rerun or retry uncertain cloud effects. Existing protected recovery remains authoritative. The deferred Files dialog issue stays deferred unless it demonstrably blocks installation.

The Qt page guides this workflow; it does not execute privileged installation from the laptop. A future graphical privileged dispatcher needs a separately reviewed approval. Physical qualification must record actual outcomes before success can be claimed.

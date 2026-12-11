# Fresh Zero 2 W installation — buttons and commands

**Preparation instructions, not execution authority.** First approve/complete
[publisher signing and independent trust](RELEASE-SIGNING-APPROVAL.md). Then identify
the fresh target independently and explicitly approve its exact physical qualification.
Nothing here authorizes touching the existing working CloudStick.

## What you need

A fresh Raspberry Pi Zero 2 W, a separate OS/storage card with at least
**26GiB +256MiB free after OS installation**, network access, and a physical text
console (display/keyboard). Install Raspberry Pi OS13aarch64 using Imager with user
`pi` UID/GID1000, your chosen hostname/Wi-Fi and SSH. Enter credentials locally.
The accepted installer creates **16GiB only**. Desktop mode requires an already
installed desktop; the installer does not install a desktop. Do not reuse the
working Pi's card, SSH identity or registered-device selection.

The final release directory must contain exactly these required public artifacts:

```text
cloudstick-installer_0.6.0~candidate1_all.deb
release.manifest.json
release.manifest.json.sig
publisher-ed25519.pub
```

Only the first two have been prepared today; the manifest is unsigned. No private
publisher key belongs in this directory or on any Pi. The expected version is
`0.6.0~candidate1`, source commit `9534366f4299019e1e57f63606915564895579ef`,
package SHA-256 `25ea818dcc7de4aaa68148690809fcbbdccf9dc7c2044199cc2310c9e3dbf8c1`.

## Laptop: exact Manager workflow

Use the existing Qt runtime with `tools/launch_manager.py` from the checkout.
After a separately approved authenticated laptop package install,
`cloudstick-manager --installation` is the installed equivalent. Run as your regular
user. A saved-agent/readiness failure stops the launcher; do not switch agents or keys.

1. **Installation → Open Devices → Add Device.** Manual entry avoids an unrelated
   network scan. Give the fresh device a distinct name, its actual local address,
   username and port; leave Tailscale empty until that fresh device is enrolled.
2. Click **Next**. Obtain the fresh Pi's public host key and fingerprint at its
   physical console, for example `cat /etc/ssh/ssh_host_ed25519_key.pub` and
   `ssh-keygen -l -E sha256 -f /etc/ssh/ssh_host_ed25519_key.pub`. Paste only the
   public key and independently confirmed fingerprint. **Preview derived fingerprint**
   is a comparison aid, not independent trust. Tick **I checked the fingerprint
   independently**, click **Next → Save device**.
3. Select that fresh device, route **local**, and your explicitly chosen **SSH sign-in**.
   Click **Test connection** only under the fresh-target approval. Back in
   **Installation**, click **Check selected device**. Stop if compatibility fails;
   do not bypass safeguards. Registration itself neither connects nor authorizes install.
4. Under **Choose preferences**, set descriptive device label and shared folder
   (example `qualification`). For a minimal first install leave optional Filen and
   Tailscale account checkboxes off and operating environment **preserve**. Imager
   controls the actual hostname. A selected optional service still needs its account/
   activation consent later. Enter website credentials only at the physical console.
5. Under **Authenticate the installation package**, enter paths for the `.deb`,
   `release.manifest.json`, `release.manifest.json.sig`, `publisher-ed25519.pub` and
   the expected version/commit above. Personally compare the publisher public-key
   fingerprint with its independent record. Tick **I independently verified this
   publisher key and expected release identity**.
6. Click **Authenticate and stage package**, require success, then **Review
   installation plan**. This performs local verification/staging/planning, not a
   Pi installation. There is no automatic remote root-install button.

## Fresh Pi: separately approved physical-console actions

Only after fresh-target identification and explicit authorization for transfer,
package bootstrap, dependency/service/storage creation, console/root prompts and
any required reboot:

1. Copy the authenticated artifact and three public verification files to a new
   private release directory on the **fresh** Pi using verified transport or approved
   removable media. Keep the package's exact original filename above. The laptop
   staging cache uses `SHA256.deb`; when copying its verified bytes, give the target
   the canonical filename because release verification checks the basename.
   Never transfer the publisher private key. Do not use the working Pi as a relay.
2. On the trusted laptop, the Qt staging step must already have passed the existing
   installer verifier. Its explicit command equivalent, run from the trusted checkout
   with the four files in the current release directory, is:

   ```sh
   /usr/bin/python3 -I -B "$HOME/orca/workspaces/cloudstick-direct/unified-installer/installer/setup/unified_install.py" verify-release --package ./cloudstick-installer_0.6.0~candidate1_all.deb --manifest ./release.manifest.json --signature ./release.manifest.json.sig --trusted-public-key ./publisher-ed25519.pub --expected-version '0.6.0~candidate1' --expected-commit 9534366f4299019e1e57f63606915564895579ef
   ```

   Require exit0 and `publisher_authenticated:true`. Before bootstrap on the fresh
   Pi, use the OS's existing OpenSSH/hash tools rather than executing anything from
   an unauthenticated package. Compare the publisher fingerprint at its physical
   console against your independent record. In the new private release directory:

   ```sh
   /usr/bin/ssh-keygen -l -E sha256 -f ./publisher-ed25519.pub
   ( set -C; printf 'cloudstick-release namespaces="cloudstick-release" ' > ./allowed_signers )
   cat ./publisher-ed25519.pub >> ./allowed_signers
   /usr/bin/ssh-keygen -Y verify -f ./allowed_signers -I cloudstick-release -n cloudstick-release -s ./release.manifest.json.sig < ./release.manifest.json
   sha256sum ./release.manifest.json ./cloudstick-installer_0.6.0~candidate1_all.deb
   stat -c %s ./cloudstick-installer_0.6.0~candidate1_all.deb
   ```

   Stop immediately if any command fails; in particular never append if the
   no-clobber `allowed_signers` creation refuses. Require signature verification
   exit0, manifest SHA-256
   `02d052e3d5a7ad54e08aeb22371ad9bb07193f20f2bf05e1207da39ff60258f4`,
   package SHA-256 `25ea818dcc7de4aaa68148690809fcbbdccf9dc7c2044199cc2310c9e3dbf8c1`
   and size338534. These bind the exact canonical manifest already verified by the
   existing installer, without a circular dependency on package-provided code.
   Recheck immediately before `dpkg`, keep the directory private and avoid concurrent
   writers. This is an approved manual bootstrap procedure, not an atomic guarantee
   against a malicious same-user process.
3. At the fresh Pi's physical console, approve sudo explicitly and install only
   those verified bytes:

   ```sh
   sudo /usr/bin/dpkg -i ./cloudstick-installer_0.6.0~candidate1_all.deb
   ```

   This places inert root-owned files; it does not activate CloudStick. Do not use
   an automatic dependency/network fallback if bootstrap fails; preserve the output.
4. Disconnect the scanner/mass-storage data connection. Use a physical tty, not
   SSH or Qt Terminal. If required by the reviewed plan, run:

   ```sh
   sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py configure-usb-boot
   ```

   Approve the existing boot prompt only for this fresh Pi. If it reports a change,
   retain its backup, perform the separately approved manual reboot and reassess.
   Never repeat boot changes or bypass a readiness stop.
5. Run the plan's exact command. Minimal local-only example:

   ```sh
   sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py install-core --shared-folder qualification --tailscale-mode local
   ```

   Confirm **INSTALL-LOCAL-CLOUDSTICK**. Existing dependency/root approval prompts
   remain. At preparation confirm **PREPARE-NEW-CLOUDSTICK**, choose the website
   username and enter distinct website/maintenance passwords twice locally. At
   commissioning confirm **COMMISSION-LOCAL-CLOUDSTICK**. Leave optional maintenance
   consent disabled unless separately approved; never type an approval blindly.
6. The sequence is **dependencies → Tailscale client → prepare → commission**,
   with required postconditions at each stage. Tailscale client installation is a
   core prerequisite even for local-only mode; account connection/Funnel are not
   implied. Any interrupted/existing checkpoint stops for review—no automatic retry.
7. For selected options, use the exact generated plan commands: Filen
   `configure-filen` (destination), `authenticate-filen`, `activate-filen`; Tailscale
   account connection requires its browser authentication, and `activate-funnel`
   separately exposes a public website. Desktop/headless target changes require
   their own consent and manual reboot. Enter cloud credentials only in their
   official local/account flows, never JSON/chat.

## Verify before normal use

Require the existing console postconditions and real optional-component results.
The core sequence checks dependencies, Tailscale client and prepared/commissioned
state; it still explicitly says physical qualification remains required. Verify
the expected image identity, read-only USB view, units and website authentication.
Do not connect the scanner or import patient/QA data for initial qualification.

Return to the laptop **Devices → Test connection** and then **Overview → Refresh status**
for explicitly authorized readings of the newly installed fresh Pi. **Read this
computer's installation status** on the laptop is its local checkpoint, not the Pi's
installation result. A plan, closed terminal, exit0 or completed checkpoint alone
does not establish a successful physical installation.

Stop on unexpected identity, existing CloudStick/image/state, unavailable trust,
failed postcondition or uncertain effects. Preserve checkpoints/backups and report
the exact failure; never erase them or blindly replay installation.

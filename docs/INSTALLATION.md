# Unified CloudStick Direct installer candidate

Use a **fresh test Pi**, never the working CloudStick. This product reuses the
Direct payload, protected installer, native Filen integration and Qt Manager.
It is not an upgrade tool. Physical installation has not been qualified.

The owner accepted candidate9534366 and requested reuse of its retained package.
For the current signing approval boundary and exact button/console sequence, use
[Publisher signing approval](RELEASE-SIGNING-APPROVAL.md) and the
[Fresh-Pi walkthrough](FRESH-PI-WALKTHROUGH.md). Do not rebuild that accepted package.

## Build without installing

```sh
bash installer/packaging/build_deb.sh --output /new/output/cloudstick-installer_0.6.0~candidate1_all.deb
python3 -I -B installer/packaging/verify_deb.py /new/output/cloudstick-installer_0.6.0~candidate1_all.deb
```

Existing outputs are refused. No services start. The package includes the original
manifest-selected payload, setup/agent code, QML, terminal assets/licenses and
launchers. Core Pi setup needs system Python, not Qt/WebEngine/Tk. Laptop Manager
uses an existing approved PySide6 runtime; nothing installs it automatically.

**Signing remains an external requirement.** The `.deb` is an unsigned development
candidate. A permanent publisher identity/key is not configured. Before bootstrap,
obtain a real signed manifest and independently trusted Ed25519 publisher key,
expected version and source commit. A hash is not a signature; disposable test
signers are not production trust. Do not execute an unauthenticated package.

## Laptop wizard and headless commands

From the checkout run the existing Qt Python with `installer/manager/dashboard.py`,
then open **Installation**. After approved authenticated package installation,
`cloudstick-manager --installation` or the **CloudStick Direct Setup** desktop entry
opens that page. `CLOUDSTICK_MANAGER_PYTHON=/absolute/path/to/python` can select an
existing runtime.

1. In **Devices**, discover/register the fresh Pi, independently verify its SSH
   identity, and explicitly test its route and compatibility. Nothing connects or
   installs automatically.
2. Choose label, shared folder, optional Filen/Tailscale and operating mode.
   Capacity is **16 GiB only**. The label does not change hostname. Wi-Fi/hostname/
   user are set in Imager; desktop mode requires an already installed desktop.
3. Supply package, signed manifest/signature, independently trusted publisher key
   and expected version/commit. Acknowledge that independent trust, then authenticate
   and stage the package. Staging is a local verified copy, not root authorization.
4. Review the fixed console commands. Website username and distinct website/
   maintenance passwords are entered only at the protected fresh-Pi console.

Installed headless equivalents:

```sh
cloudstick-setup --help
cloudstick-setup stage-release --package PACKAGE --manifest MANIFEST --signature SIGNATURE --trusted-public-key TRUSTED_KEY --expected-version VERSION --expected-commit COMMIT --staging-dir NEW_PRIVATE_DIRECTORY
cloudstick-setup plan < reviewed-settings.json
cloudstick-setup status --checkpoint-dir /var/lib/cs-direct-installer-state
```

Plan JSON requires `release_sha256`, `shared_folder`, `enable_filen`,
`enable_tailscale`, `filen_destination`, `operating_mode`; optional `device_label`
and integer `capacity_gib:16`. Disabled Filen requires an empty destination.
Unknown fields/credentials are rejected. A plan is not installation approval.
Local status is not a selected remote Pi's result or proof of live postconditions.

## Separately approved fresh-hardware qualification

These actions require a fresh test device and explicit live/root approval; none
were performed during development.

1. Image OS **13 aarch64** for a **Zero 2 W**, with `pi` UID/GID1000, Wi-Fi,
   hostname and SSH configured in Imager. Keep **26 GiB + 256 MiB free** on root.
   No existing CloudStick installation/image may be present. Use synthetic data.
2. Authenticate the real signed release independently. Copy only its staged
   artifact through verified SSH to the fresh Pi; recheck expected bytes/hash before
   administrator-approved package bootstrap. Package installation places inert
   root-owned files; it does not activate the payload.
3. Use a **physical tty console** with USB data detached. Follow the plan's
   `configure-usb-boot` command if required, retain its backup, manually reboot
   when instructed, then reassess. SSH/graphical terminals do not satisfy this gate.
4. Run the exact reviewed core command, for example:

   ```sh
   sudo /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup/privileged_helper.py install-core --shared-folder qualification --tailscale-mode local
   ```

   Existing root/dependency/account/preparation/commissioning prompts remain.
   Checkpointed stages are dependencies → Tailscale client → prepare → commission,
   with required postconditions. Password verifiers retain their protected modes.
5. For selected Filen, follow configure → authenticate → activate. Native automatic
   backup uses the read-only USB view independently of the website. Tailscale login
   and **public Funnel exposure** need separate consent. Core setup does not silently
   enable Guardian/clock maintenance timers. Requested boot-target changes use the
   existing confirmed helper and require a later manual reboot.
6. Verify core postconditions, units, protected website challenge, image identity/
   read-only mount and selected optional integrations at the fresh Pi console.
   Record actual outcomes before returning to Manager for explicit checks. Neither
   checkpoint completion nor terminal exit0 alone proves installed-device success.

On interruption, unexpected existing paths, failed stage or uncertain state,
**stop and preserve checkpoints for local review**. Never erase state, overwrite
an existing image or blindly rerun. Existing recovery remains authoritative.
Record release identity/hash and sanitized stage results. Publish no credentials,
private endpoints, patient files or actual QA reports.

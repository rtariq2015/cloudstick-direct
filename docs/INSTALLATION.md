# Install CloudStick Direct

For the graphical SD-card workflow, use the [candidate4 SD walkthrough](SD-CARD-INSTALLATION.md).
The laptop stages the verified candidate3 package; the Pi completes native setup.
Exact device/admin approval and physical qualification remain required. The console
procedure below remains an advanced path with its existing safeguards.

This is a **fresh-install test candidate**, not an upgrade or a physically qualified production installer. It reuses the Direct payload, Qt Manager, protected console engine and native Filen integration. Never reinstall your working CloudStick.

## Laptop Filen account setup — local Candidate6, not released or installed yet

The current local candidate reuses the installed **Filen Rust CLI0.3.1**. Its native
email/password/2FA prompts appear inside the Manager; this is not a separate graphical
credential form. Account sign-in and automatic backup are separate approvals.

After an explicitly approved update of the laptop and prepared test Pi:

1. Safely eject and disconnect USB data; keep separate Pi power connected.
2. In Manager **Terminal**, select the independently enrolled test Pi, explicit route,
   and **Password (ask when connecting)** (or your already configured SSH key).
3. Click **Connect Filen**, review the target, and confirm. Enter the Pi administrator
   password in the tab when requested; answer `yes` to the sign-in confirmation.
   Enter Filen email, password and any requested 2FA privately in that same tab.
   Follow the native consent to save its private authentication file. Do not send
   credentials or authentication output in chat or diagnostics. Stop on any error.
4. Before uploading, confirm the intended account and a separate empty test cloud
   folder. Click **Enable Filen backup**, review the target, and check the exact source
   and destination printed in its tab before answering `yes` to enable uploads.
   Do not reuse the original working Pi's destination. Only synthetic files are admitted
   for current qualification. Existing credentials or service configuration cause a stop,
   not automatic replacement. A lost connection has uncertain effects: do not replay.
5. Independently download the synthetic cloud copy and compare its bytes/SHA256.
   Signed-in and active-service states alone do not prove a backup.

The client needs reusable private authentication on the Pi for unattended backup;
that file is sensitive login material protected with mode0600, not a password hash.
The Manager does not save account passwords in settings or pass them in command-line
arguments. Core/default physical-console requirements remain; these new explicit
SSH operations cover Filen account setup only. No live success is established yet.

For Tailscale, the intended guided action opens the device authorization URL in the
**laptop** browser, preserving existing enrolled state. Its new GUI action is not
implemented by this Filen change; no reauthentication is needed for an already connected Pi.

Design references: [Filen authentication](https://docs.filen.io/docs/cli-rs/auth/),
[Filen CLI usage](https://docs.filen.io/docs/cli-rs/usage/), and
[Tailscale up](https://tailscale.com/docs/reference/tailscale-cli/up).

## Download

Get the package, `release.manifest.json` and `SHA256SUMS` from [candidate3](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.6.0%2Bcandidate3).

Normal setup uses the selected GitHub release and SHA-256. You do not generate a publisher key, enter a signing passphrase or back up a signing key to Filen. SHA-256 checks agreement with GitHub metadata; it provides less independent publisher assurance than a separately trusted signature. **Advanced signed publisher release** remains available and never silently falls back to checksums.

## Laptop: buttons to click

Use your existing approved Qt runtime with `tools/launch_manager.py`. After an explicitly approved package install, the desktop **CloudStick Direct Setup** entry or `cloudstick-manager --installation` opens the same page. The package does not bundle or automatically install Qt/WebEngine dependencies. Core Pi installation uses system Python without Qt.

1. Open **Installation**. Leave **Package source → GitHub release · recommended** selected.
2. Click **Load releases**, select the candidate, then **Resolve selected release → Download and verify**. Review the identity shown. No available release means download stays disabled. Local qualification can instead use **Local candidate · qualification**, package/manifest paths and **Verify SHA256 and stage**.
3. Click **Continue**. Use **Open Devices** to register the fresh Pi and independently confirm its host key at its physical console. Select its route and authentication. Explicit compatibility checks contact that device only under live approval; registration itself does not connect.
4. Choose a device label, shared-folder name, fixed **16 GiB** virtual USB capacity, optional Filen/Tailscale and existing desktop/headless boot target. Imager sets Wi-Fi, hostname and Pi login. Website credentials are entered later at the protected console.
5. Click **Prepare protected-console plan**. Review the fixed instructions. The wizard guides and records acknowledgements; it does **not** run privileged installation from the laptop. An acknowledgement never means “installed”.
6. Follow [the fresh-Pi walkthrough](FRESH-PI-WALKTHROUGH.md), with the required explicit administrator, storage and account approvals. Stop on failure or uncertain state; preserve checkpoints instead of replaying.

## Filen backup is included in setup

Enable **Include native Pi Filen automatic backup** and enter the intended cloud destination. The existing protected console flow configures native Filen, preserves existing credentials, offers local sign-in and activates backup with account/cloud approval. If configuration already signed in, skip the deferred authentication step.

The source is the whole read-only `/mnt/cloudstick_ro` view, independent of the website. A valid destination does not prove the intended cloud folder/account exists. An active service does not prove backup completion. Separately confirm a harmless synthetic transfer and independent cloud readback. Never put credentials in Manager, reports or GitHub.

## Build without installing

```sh
bash installer/packaging/build_deb.sh --version '0.6.0+candidate3' --output /new/output/cloudstick-installer_0.6.0+candidate3_all.deb
python3 -I -B installer/packaging/verify_deb.py /new/output/cloudstick-installer_0.6.0+candidate3_all.deb
```

Existing outputs are refused. Builds do not run package scripts or services. The original manifest-selected Direct payload is retained; historical experiments and private data are excluded. [Qualification evidence](SIMPLE-INSTALLER.json) records actual counts, hashes and limits.

## Headless equivalents

```sh
cloudstick-setup list-github-releases
cloudstick-setup resolve-github-release --release-id RELEASE_ID
cloudstick-setup verify-checksum-release --package PACKAGE --manifest release.manifest.json
cloudstick-setup stage-checksum-release --package PACKAGE --manifest release.manifest.json --staging-dir NEW_PRIVATE_DIRECTORY
cloudstick-setup plan < reviewed-settings.json
```

`fetch-stage-github-release --staging-dir NEW_PRIVATE_DIRECTORY` receives the frozen resolver descriptor wrapped as `{"descriptor": ...}` on standard input. Fixed repository/HTTPS origins, identity, byte limits and deadline are enforced. Staging grants no root or installation authority. Signed commands and signed agent admission retain their original requirements.

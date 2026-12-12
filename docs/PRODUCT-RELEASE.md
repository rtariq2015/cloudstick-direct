# CloudStick Direct 0.7.0-preview.5

This development prerelease brings the Manager, SD preparation, account helpers and release selection together. It is not a stable release or a completed fresh-hardware qualification.

## Download and open

Open the [preview release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.5). The laptop package is `cloudstick-installer_0.7.0.rc5_all.deb`. Install it through the operating system's package installer after checking the release's SHA-256 information and approving administrator access. Close the Manager before a manual package update. Normal users need no publisher signing key or passphrase.

The public asset filename uses GitHub’s portable dot form; its actual Debian version is `0.7.0~rc5`. The Manager retains the canonical Debian filename while verifying identical bytes. Preview1 had a confirmed GitHub asset-name download issue and is superseded.

The package currently requires an existing qualified Linux x86_64 Python3.12 environment with PySide6/Qt6.12.1. A successful launch remembers that runtime privately for subsequent launches. Fresh-laptop runtime deployment and Windows packaging are not qualified. Do not install another runtime merely to troubleshoot an unknown problem.

## Prepare a new CloudStick

1. Prepare Raspberry Pi OS with Raspberry Pi Imager, including the intended user and Wi-Fi settings.
2. Insert only the intended test SD card into the laptop and open **Install a new CloudStick**.
3. Choose **Start setup**. Manager checks the release, downloads the matched components and verifies the installed Manager files before offering SD card selection.
4. Select and validate the exact removable card. Enter essential preferences and fresh local website credentials. Review the target and planned changes before administrator approval.
5. Follow actual preparation progress and safe-eject instructions. Insert the card into the Pi and power it on.
6. Use **Check my Pi**, reconnect to the identified Pi, and follow guided account setup. Tailscale uses its official browser authorization; Filen uses native protected authentication prompts, including MFA when required.
7. Select/create the intended private backup folder, separately approve uploads, and run diagnostics. Optional public website access has a separate exposure approval.

The laptop stages the unchanged admitted Pi core plus the matched account-helper package. The Pi installs dependencies and configures hardware natively. OS settings, partitions and an admitted inert installer are preserved. Secrets are not put on the boot partition or into diagnostic exports. Do not reprepare a working card or modify an existing device without a reviewed preservation plan.

## Updates and recovery

**Updates** shows installed and available product versions, preview/stable channel and release notes. Checks are nonblocking. Automatic downloads are optional; installation is always explicit. Updates are blocked during active operations and while a prepared card awaits safe ejection.

Choose **Update this laptop…** after the download is verified. The Manager verifies the existing installation and recovery package, saves private settings, and opens the operating system package installer. Complete its administrator approval, then use **Verify update and restart**. The Manager checks installed files and settings before restart. Verification after handoff confirms the installed package before restart. Development builds such as `0.7.0~gui3.1` transition to Preview 5 through the native package installer.

After an interruption, choose **Review interrupted update**. It checks whether the new package or intact previous package is present; it never blindly replays installation. Unknown partial states require the supplied recovery folder and support guidance. Registered devices and preferences are preserved. Laptop updates never automatically update or restart a Pi.

SHA-256 verifies downloaded bytes against selected GitHub metadata; it is not independent publisher authentication. No unattended privileged update mode is enabled. Immutable-release/attestation status must be checked for the actual published release; this preview does not claim signed provenance.

## Completion and support

Diagnostics distinguish healthy observations, failures, unavailable readings and functions not tested. A first-boot completion receipt records prior commissioning, not current integrity or cloud-transfer proof. The configured website address appears only when the selected-device checks support it. Passwords are not redisplayed. Sanitized support export excludes credentials, tokens, private keys, addresses, account identities, logs and file contents.

Existing dated physical evidence includes synthetic USB/website transfers and independent Filen downloads after reboot and Wi-Fi restoration. Queued-offline files, live mount-loss, power loss, large transfers, new-preview physical installation and privileged update recovery remain unqualified. Native account prompts still require user interaction. See [consolidation results](PRODUCT-CONSOLIDATION.md) and [current status](PROJECT-STATUS.md).

See the [Preview 4 captures and qualification](REFERENCE-OVERHAUL.md) for Light and Dark images, comparisons and tests. [Preview 3 evidence](UX-REFINEMENT.md)

See the [Preview 5 menu and discovery qualification](UI-STABILIZATION.md) for the current test evidence.

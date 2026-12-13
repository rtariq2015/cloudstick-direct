# Graphical setup and qualification

## First launch on the Manager branch

These changes are in the draft after Preview 7. The published release still requires an existing runtime. The new desktop installer targets Zorin OS 18 on 64-bit Intel or AMD computers. Windows is outside this build.

Open the desktop Debian package in the graphical software installer and approve installation. Open **CloudStick Direct Manager** from the app menu. On a clean desktop choose **Set up Manager**. Allow internet access to PyPI for about 90 MB of pinned components. The app checks each file and tests the result before continuing. Advanced terminal tools require the additional renderer available in the earlier qualified environment.

Choose **Connect to an existing CloudStick** to avoid preparing another card. Import the public pairing file from trusted media or obtain the device public key directly from its administrator. On newly prepared cards the first startup can export the public key on the boot partition. Shut down safely before removing a card. Do not trust a file received from an unverified address. A missing search result can mean network isolation or a device that does not advertise.

For a new test device, start with Raspberry Pi OS 13, 64-bit, an existing pi user and network access. Use **Installation** for instructions and protected card inspection. Home remembers completed checks for each saved identity. A saved check is historical. Keep the device powered separately when safely ejecting and disconnecting USB data.

**Files → Open USB files** lists the protected read-only drive. Choose a download folder on this computer and select files to save. Review conflicts before confirming. The app rereads each downloaded file before showing a verified result.

For maintainers, the offline build entry is `python3 -I -B installer/packaging/verify_deb.py --build-desktop OUTPUT.deb`. It checks the archive without installing it. Keep the architecture-independent Pi helper build separate. The source stamp and package metadata do not publish a new version.

## Manager account setup

The Manager branch after Preview 7 requires matching device helpers. On a prepared test CloudStick, safely eject the USB drive and disconnect the data cable while keeping separate power and network access. Select the CloudStick in **Devices**. Open **Backup → Set up cloud backup**. Manager reads the existing settings before offering changes.

- **Filen** asks for the device password if needed, then offers a private sign-in only when needed. The device saves protected account access. The desktop clears the entry field after submission. A second factor appears only on the supported challenge. A rejected sign-in stops without resubmitting credentials.
- **Folder** shows the suggested destination and up to 60 supported top-level folders. Choose an empty folder dedicated to this device or create one. Review the device, USB source, account and destination before turning on uploads. A prior folder creation claim restricts recovery to checking an existing folder.
- **Existing backup** checks the installed unit before offering pause or resume. A saved account binding permits renewal for the same email. An expired legacy account without that binding needs administrator review. A local pause is still available if cloud access fails. Resume requires cloud access.
- **Check a USB backup** writes one small sample to the selected FAT USB drive on the test computer. Safely eject and unplug USB data, allow five minutes for a scan and choose **Verify USB backup**. The protected source and a fresh native Filen download must both match the original. A running service and a readable folder cannot establish a completed transfer.
- **Private access** checks this computer separately and opens the official Tailscale sign-in page for the selected CloudStick. Manager reads the CloudStick’s online state again before reporting success. A private route from this computer is a separate connection check.
- **Optional public website** has separate approval. Open and copy controls require the installed origin, expected route and HTTPS authentication challenge to match. An authenticated sign-in and download remain separate checks.

The new page uses Qt Quick without a terminal view. The private prompt adapter targets the pinned [Filen authentication flow](https://github.com/FilenCloudDienste/filen-rs/blob/b38214667fe5b998e7267e050c5ed21b367bc5ff/filen-cli/src/auth/mod.rs). The isolated x86-64 client reached export consent, email and password, then cancelled. Successful authentication, MFA and backup tests used fixtures. No Pi or provider was contacted.

## Supported settings and recovery

In **Settings**, choose the name displayed on this computer, review connection preferences or choose the download folder. For Filen, use **Manage** to check access or review pause and resume. The supported configuration watches for changes with a one-minute delay and scans every five minutes. It does not report the last successful upload or the number of waiting files. A successful USB test covers only the individual sample.

Wi-Fi is set during operating-system preparation. Changing the network remotely and moving an existing backup to a different account or folder require recovery support. Manager keeps the current profile and history intact. Private access and the optional password-protected website have separate reviews.

**Updates** manages the app on this computer. After an interruption, choose **Check current update status**. Manager compares the installed package and saved preferences with the retained records before offering a next action. Keep recovery files if the outcome is uncertain. There is no qualified in-place Pi update. Never prepare a new card to update a working device.

The earlier website heading **Backup & Recovery** refers to local device archives. Newly configured public sites using the admitted template display **Device recovery copies**. For Filen, use **Backup** in Manager. Existing sites are unchanged.

## Source qualification after Preview 7

The source at [ad8789a](https://github.com/rtariq2015/cloudstick-direct/commit/ad8789a938e828d38507fb48d6d5a6e1a52dc946) was built into two disposable, unpublished test packages. Both retained the existing version metadata. Do not substitute either for release assets.

| Local verification artifact | SHA-256 |
| --- | --- |
| Desktop amd64 | `2d295df8e5ecbbcc08fcd958b15633ab985f0d315ee9ad96bfb2565a14f7dd7c` |
| Architecture-independent helper | `107cac1c6df2b69bd8aa84fdcc3df612ec52b4097241a25cc3e69e2be7309796` |

The package verifier checked 237 files in each build and the original 47 payload files. The extracted desktop app opened Home, Files, Backup, Installation and Account setup offscreen with cached pinned components. A separate disposable local SSH transfer compared uploaded and downloaded sample bytes. Neither check established that a clean machine can download components or that a Pi can authenticate and back up a USB file.

Focused suites included `test_graphical_backup`, `test_qt_accounts`, `test_pairing`, `test_qt_manager`, `test_qt_files`, `test_qt_fluent`, `test_qt_updates`, `test_desktop_update` and `test_website_origin`. Selected methods and reruns overlap. See the [changelog](CHANGELOG.md) for group counts and limits. The [draft review notice](https://github.com/rtariq2015/cloudstick-direct/pull/12#issuecomment-7563459705) records the skipped CodeRabbit review. Independent read-only reviews are separate from automated GitHub checks.

## Earlier graphical setup evidence

This increment adds graphical private Tailscale setup and separate public website approval. The existing console actions remain available under Advanced. It leaves the published Preview 2 release and Candidate3 Pi core pin in place.

## Connect Tailscale and publish a website

Choose the saved device and route in **Account setup**. Select **Connect Tailscale** and approve the action. If the Pi needs administrator authorization, use the masked field for the Pi password. CloudStick then offers a separate button to connect that device. When Tailscale supplies its official login address, open it using **Open Tailscale sign-in**. After the helper closes, **Run diagnostics** checks the original saved device. The reviewed password-mode correction makes that button work with the same fixed probe as key mode.

**Publish password-protected website** is a separate action. It requires its own consent showing the exact address. The root helper preserves its configuration, prior-attempt and USB guards, verifies the HTTPS route and checks that the website requires authentication. Use diagnostics to see the configured address and its **Open website** button. Authenticated public file access requires a separate functional test.

The GUI uses the existing pinned SSH transport and a bounded, versioned account protocol. The fixed Pi sudo askpass helper turns off terminal echo before sending a challenge. The desktop sends a password only on explicit submission. It does not write that input or render graphical session bytes in WebEngine. A repeated administrator challenge or unexpected structured event stops the action. Helper completion is separate from the resulting diagnostic evidence. Local SD operations now require the desktop Polkit agent and disable the embedded terminal agent.

## Package and evidence

The local desktop test package is Debian `0.7.0~gui2`, SHA-256 `04164e064000eca72d774606743c63d6202adb5048955ffa8f503769b80f982c`. It passed the exact 215-file inventory, 47 unchanged payload files and installed Qt import checks. It is a development package. The new graphical account operations require the corresponding helper on the test Pi.

Focused results include 66 account, transport and protected-helper tests with 30 subtests, 9 diagnostic tests with 9 subtests, 62 SD/wizard tests, and 3 actual Qt account-flow tests. Both graphical account paths passed again at 150% scale. Six tests and two subtests passed with the exact package in disposable SD staging and admission fixtures. The architecture review found and the final scoped review accepted the password diagnostics correction. Device-side sudo still needs testing. The local PTY test checks echo suppression and restoration. Browser and account-process boundaries were simulated. See the [Light authorization screen](screenshots/graphical-accounts/light-tailscale.png) and [Dark 720×600 public approval screen](screenshots/graphical-accounts/dark-public.png). Both are actual Fluent Qt captures with synthetic data.

## Resume after boot and preview diagnostics

After safely ejecting and booting the card, return to **Installation** and choose **Card already prepared? Check my Pi**. Register the Pi in **Devices** if needed, then select it and run **Diagnostics**. Manager uses the pinned device connection. It can report startup, package installation, storage and service configuration, account-runtime setup, recorded local completion or recovery required. The Pi publishes the bounded phase after claiming the one-use installation and records completion after local commissioning. The report gives the status as of the last check. If setup needs review, keep the card for recovery.

New phase readings require a card prepared by the updated bootstrap. Earlier compatible installs can show recorded completion from the existing protected receipt. Earlier installs without either record can still run the device checks. Website use, USB exchange and cloud backup each need their own functional evidence.

In **Diagnostics**, choose **Preview support report** to review the summary or JSON before saving. A new diagnostic snapshot or device selection invalidates an open preview. The saved JSON uses the same allowlisted document and is written to the user's private Manager storage. The preview and file exclude addresses, account details, authentication material, logs and file contents. You can share the file yourself.

## Current local preview

The Debian package `0.7.0~gui3.1` is 415,180 bytes. Its SHA-256 is `e401c89bcfebf25266cbdcd66f854d98c3f07ff47086cf88491abce7f6fc5ccc`. Package verification matched 215 files, approved ownership and modes, 47 unchanged Pi payload files and the qualified installed Qt imports. The owner-approved preview is installed on the qualification laptop. Installed readback matched all 215 files and both saved profiles. The installed Fluent Home window opened with the new controls.

116 focused Python tests passed, 7 skipped and 70 subtests passed. Exact-package admission added 6 passing tests and 2 subtests. 22 Manager, 39 SD wizard and 5 Fluent Qt tests passed. The Fluent tests passed again at 150% scaling. The offline browser smoke passed at two sizes. Background diagnostic reads now share a 16 KiB output limit for key and password connections. Website restart results clear when the device or connection changes. The bounded architecture and delta source reviews exited successfully. Both reviews pinned the exact files they examined and made no live observations. Selected production source scan was non-clean, with 29 Ruff diagnostics and 12 Low Bandit results. No Medium or High Bandit results in that scope. See the [Light setup status](screenshots/boot-status/light-first-boot.png) and [Dark 720×600 support preview](screenshots/boot-status/dark-support-preview.png). Both captures use the actual Qt application with synthetic data.

## Native Filen prompt feasibility

The publisher’s Filen CLI 0.3.1 x86-64 binary matched its release size and SHA-256. In a disposable filesystem and network namespace, the actual CLI produced a structured error with input disabled. With a private terminal it showed the export consent, email and password prompts while JSON output was enabled. A synthetic email was entered. Cancellation at the password prompt exited successfully. The test submitted no password and contacted no account. [Publisher release](https://github.com/FilenCloudDienste/filen-cli-releases/releases/tag/0.3.1) · [Pinned prompt implementation](https://github.com/FilenCloudDienste/filen-rs/blob/b38214667fe5b998e7267e050c5ed21b367bc5ff/filen-cli/src/ui.rs)

This establishes the local prompt transport. Wiring it to graphical controls still requires bounded prompt recognition, operation-specific consent and independent verification of the authenticated account. MFA, wrong-password recovery and successful authentication remain untested in this isolated check.

## Earlier preview limitations at that time

- **Filen and its native prompts.** The package pins Filen CLI 0.3.1. Its documented interactive prompts require a controlling terminal. The exposed password and MFA arguments or environment values are unsuitable under this project's isolation policy. A future private adapter must recognize the exact versioned prompt states, close on an unknown sequence, and verify the protected auth file with the fixed `whoami` probe. Existing Filen authentication, destination review, service and upload consent remain separate. [Filen CLI usage](https://docs.filen.io/docs/cli-rs/usage/) · [Migration guide](https://docs.filen.io/docs/cli-rs/migration/)
- **Settings and repairs.** The website restart is the existing supported repair. Remote settings edits need reviewed schema, containment and rollback before graphical controls can enable them.
- **Desktop runtime.** The current Zorin package metadata did not show the qualified PySide6 packages. It did show an older, incompatible PyQt6 build. The next packaging change should qualify an isolated runtime for the existing launcher and test a stock laptop install. The current package still uses the qualified Python/Qt runtime.
- **Installed Pi updates.** The manifest pins the fresh core and uses a matching Debian installer package as the account runtime after native commissioning. That package is distinct from active files installed by provisioning. A Pi update needs a separately versioned artifact, an exact active-file ownership map and guarded replacement, rollback and verification handlers. The present coordinator and recovery framework have no production handlers for this migration. Its signed admission verifies both owner approval and publisher signatures. The normal GitHub checksum workflow cannot invoke that signed privileged path. Immutable releases and attestations are useful additional provenance signals once release policy and verification are reviewed. [GitHub immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) · [Release verification](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/verify-release-integrity)

The earlier GUI-first build, Debian `0.7.0~gui1`, was superseded on the qualification laptop. The graphical helper on a Pi, live Tailscale and Filen accounts, fresh SD operation and Pi update recovery require separate physical qualification and approval.

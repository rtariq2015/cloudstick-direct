# Update your Pi from CloudStick Link

This is a test build for a single paired Raspberry Pi. It pairs Link dev20.16 with the existing Pi updater, dev20.8. These two components have separate version numbers. The update changes the CloudStick application on the Pi. It leaves Raspberry Pi OS and the SD card layout in place.

## How to use it

1. Open **CloudStick Link → Updates** on the laptop. Check that the address at the top belongs to the intended Pi. At home, use your usual private network. Away from home, both devices need access to the same Tailscale network and Link must be paired at the correct address.
2. Select **Check Pi**. Link uses your existing verified connection. With a saved Pi login it can sign in without prompting. Otherwise, sign in only in the laptop terminal. The Pi reads the installed app and setup versions and checks GitHub for a verified, compatible release. Checking leaves the installed software alone.
3. If an update is offered, close any files on CLOUDSTICK, safely eject the drive and allow any backup to finish. The cables can stay connected. Select **Update Pi**, check the address and versions in the question and confirm once.
4. Leave power and internet connected. Once the Pi accepts the request, it can finish on its own. The Pi downloads the installation and recovery files directly from GitHub, checks them, then installs and tests the new version. USB, backups and the website may briefly pause.
5. Look for **Updated and verified on your Pi**. After a lost connection, open **Updates → Check result**. Link checks the earlier request without sending a second installation. After success, Link checks the services again.

**Check Link** checks for a laptop update separately. **Private update** still accepts the existing signed offline file. Checking for a Pi update does not enable scheduled installs, change website sharing or require a public website.

## Signing in

If Link asks, enter **your Pi password** in the laptop terminal. Nothing appears while you type. Press Enter once. The Pi can ask for that same password again to check the installed software. Only enter it in the sign-in window you just opened.

On a Pi that accepts both passwords and keys, manual sign-in now asks for the password first. Key-only setups still use SSH keys. To avoid typing each time, you can choose **Pi login** in Link and save the password in your laptop’s password manager. Saving is optional and applies only to that verified pairing.

## If the update stops

- **Sign-in stopped** means the window closed or could not connect. Check **Settings → Connection details** on the Pi and confirm that SSH is running. Check **Pi login** in Link. If **Check result** appears, use it before asking to install again.
- **Verify the SSH identity** means the laptop cannot confirm this card’s identity. A fresh card can have a different ID. Compare the full fingerprint in **Connection details** before trusting the new card.
- **None offered** means GitHub has no compatible update for this version. Keep using the installed version.

- **Newer updater needed** means the card needs a one-time installation of the new Pi updater. An older card can report its versions, but the new button requires both components. Keep your existing card.
- **Could not verify** means the Pi did not find a trusted, usable release. Check that its clock and internet access are working. A draft or a laptop-only installer cannot serve as the Pi update.
- **Release changed** means the information you approved no longer matches. Check again and review the new offer.
- **Busy drive** means finish backups and use safe eject. Leave the Pi powered. Link never forces the drive offline.
- **Restored** means the most recent step failed and the Pi went back to the previous working version. In a multi-step update an earlier successful step can remain installed.
- **Unknown or interrupted** means success is unconfirmed. Check the result and installed version. If recovery is still pending, leave the power on and check the Pi before proceeding.

## Reproduce the candidates

From the development checkout, use a new output directory as a regular user. These commands build and compare the two files locally. They do not install or publish anything.

```sh
out="$(mktemp -d)"
manifest="$PWD/release/link-updates/SHA256SUMS"
python3 -IB device/cloudstick-os/automation/build.py "$out/cloudstick-updater_0.7.1~rc42.16~dev20.8_arm64.deb"
python3 -IB device/cloudstick-os/laptop/build.py "$out/CloudStick-Link-dev20.16_all.deb"
(cd "$out" && sha256sum -c "$manifest")
```

The hashes identify the test packages. The release process and the Pi's existing GitHub verification remain separate. No automatic update from a public release is implied by these local builds.

## Link dev20.16 checks on January 1, 2027

An offline ARM virtual Pi running OpenSSH reproduced the early close with Link dev20.15. Six unrelated test keys used up the sign-in attempts. On the same setup dev20.16 asked for the password once, connected and received the test reply. A key-only server also worked. The Pi and test client used an isolated loopback connection. The reply was simulated.

The packaged laptop app passed 192 tests. A separate terminal test verified hidden input, cancellation and refusal of a different host identity. The desktop recovered a simulated interrupted update without resending it. An isolated package database upgraded dev20.15 to dev20.16 and restored dev20.15 with the sample pairing unchanged. No physical Pi test or system installation was performed for this build.

## Earlier checks for Link dev20.15 on January 1, 2027

- **Virtual Pi.** The offline ARM guest completed setup from the [dev22.1 card image](../dev22.1/README.md). That image contains the dev22 desktop and dev22.1 setup software. Updater dev20.8 replaced dev20.7.1 in place. A version check read the release information without downloading the installers.
- **Recovery.** The test interrupted an installation. The Pi restored the exact previous packages, preserved the test backup queue and refused to repeat the failed release. A separate approved test offer installed dev23. The Pi finished after the requesting process disconnected. Its confirmation was readable by a regular user and survived a restart without a second installation.
- **Laptop.** An isolated package database upgraded Link dev20.14 to dev20.15 and restored dev20.14 with the sample pairing intact. A separate desktop test simulated a lost reply from the Pi. Reopening the window retrieved the result without sending another install request. Both installer builds reproduced the hashes recorded at the time.
- **Regression checks.** 655 passed across the packaged desktop (186), updater and USB (208), virtual Pi checks (38), website (57), backup (117), initial setup (23), packaging (10) and development tools (16). One optional tool check skipped in the combined run passed separately and is counted once. The website also passed offline browser checks at 390 and 1440 pixels.
- **Limits.** The virtual Pi used a local release fixture, a test signer and simulated USB storage. The desktop used a simulated login and connection. This run did not exercise live GitHub downloads, a real Wi-Fi or Tailscale connection, physical power loss or real cloud backups. The installed laptop app and physical card were unchanged.

The focused tests are [Pi update decisions](../../device/cloudstick-os/automation/test_hub_update.py) and [Link controls](../../device/cloudstick-os/laptop/test_update_center.py). The lab ran `python3 -B -m unittest discover -s . -p 'test_*.py' -v` from the automation directory with CloudStick's test modules on the import path. The isolated desktop runner used Xvfb and the extracted Link package with `test_link_app`, `test_link_upgrade`, `test_usb_reconnect`, `test_usb_eject`, `test_pi_login` and `test_update_center`.

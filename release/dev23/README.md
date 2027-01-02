# CloudStick OS dev23 and CloudStick Link dev20.14

This local test build lets you choose the first part of the website address on your Pi. Open **CloudStick Home → Accounts → Website name → Edit name**. Preview it before confirming. Changing a public address replaces its old link. A private site stays private.

For an existing public site, check the website once in **Accounts**. Home shows the last verified address. Open **Link → Overview → Check now** on the paired laptop to see the same link. See the [website name guide](../../docs/WEBSITE-NAME.md) for the details.

## Which file do I use?

| File | Purpose |
| --- | --- |
| `CloudStick-OS-42.16-dev23-Zero2W.img.xz` | Fresh installation on a **spare** microSD for a Raspberry Pi Zero 2 W. Choose **Use custom** in Raspberry Pi Imager. Check the card carefully. Writing the image erases that card. See the [setup guide](../../docs/START-HERE.md). |
| `CloudStick-Link-dev20.14_all.deb` | Laptop app for supported Debian-based Linux systems. Close Link first and keep the previous installer for recovery. |

**Keep an existing working card in place.** The virtual Pi used a separate update package with both the old and new files. The image above is for starting fresh. The update trial used an offline test issuer. No update has been authorized for distribution by this test.

## Local results on 2027-01-01T17:51:23Z

- **Fresh setup** completed all three stages on both dev22.1 and dev23. The installed dev23 Setup screen showed Edit name. A normal boot opened the installed system without repeating setup. The local website, Guardian files, storage, default Wi-Fi and clock checks, manual opt-outs and reinstallation of the same updater passed.
- **Recovery** interrupted a dev22.1 to dev23 trial after the new packages and password challenge passed, before confirmation. The packaged recovery services restored the earlier dev22.1 desktop and dev22 helper. The updater declined to repeat the failed offer. This exercises automatic recovery during an update. It does not prove a user-requested downgrade of an already confirmed Pi.
- **Upgrade** installed the same dev23 payload under a new test revision and confirmed it. After another virtual restart the updater left the completed transaction alone. The checks compared the virtual drive and partitions, website settings, synthetic login data, two pending backup files, queue integrity, package versions and starter kit. The website name control stayed locked during each trial. The updater retained the previous packages.
- **Link** used its previous update checker with an isolated package database, simulated dependencies and a real package manager in a temporary folder. The test installed dev20.13, upgraded to dev20.14 and explicitly reinstalled dev20.13. All 62 files matched the original and the sample profile was unchanged. Five combinations of Link and Pi versions ran in isolated desktop sessions with simulated communication.
- **Automated checks** recorded 818 passes including repeats, with one optional native-tool check skipped. Offline website checks covered 1440 and 390 pixel widths. Ruff and Bandit found no new issues in this change relative to the previous local tree. A separate read-only source recheck found no remaining material packaging issue within its scope.
- **Limits** include a virtual ARM machine with four cores, 512 MiB of memory, a 64 GiB virtual card and synthetic 16 GiB USB storage. Printing was disabled and two printer startup units failed. The virtual CPU frequency driver also warned on both versions. No CloudStick service failed the final health checks. No live Pi, installed laptop app, public address, external sign-in or cloud transfer was tested or changed.

## Rebuild the application packages

From the matching local source tree, choose a new output folder. The builder keeps historical releases reproducible, so pass the version explicitly.

```sh
python3 -IB tools/build_dev22.py --version dev23 ./dev23-build
python3 -IB -m unittest discover -s tests -p test_dev22_package.py
```

The [six application hashes](SHA256SUMS) cover the packages, including both the new desktop and its matching helper. The updater, storage core and Wi-Fi recovery package remain at their previous versions. The pinned [recipe change](website.patch) applies in a temporary build tree. The base operating system, full card image and offline test fixtures stay outside the repository. Historical dev22 and dev22.1 builds also reproduced all six of their respective hashes.

| Local test file | SHA-256 |
| --- | --- |
| CloudStick-Link-dev20.14_all.deb | 5c4dc34349b7f96fe5f8c7c36eb76283eea830f6b3af2ce67b0334a931e8a383 |
| CloudStick-OS-42.16-dev23-Zero2W.img.xz | 1004b0df6d7bb97c329ee37356c1319399e7c7b93b5b15d1d4dfecf4c4e7cf75 |

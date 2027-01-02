# CloudStick OS dev22.1 for Raspberry Pi Zero 2 W

This private test build keeps the installation screen visible while it waits for a progress update. A missed reading now shows the last confirmed step. After 30 seconds without a fresh reading, the screen warns you and keeps checking. A reported installation error still appears immediately.

## Which file do I need?

| File | What to do |
| --- | --- |
| `CloudStick-OS-42.16-dev22.1-Zero2W.img.xz` | For a **fresh start on a spare microSD**. In Raspberry Pi Imager, choose **Use custom** and select the compressed file. Writing an image erases the selected card. Check the card capacity before writing. |
| `CloudStick-Link-dev20.13_all.deb` | Optional laptop app for supported Debian-based Linux systems. Keep your existing copy if you already have this version. |

**Already using CloudStick?** Keep the working card in place. This image is for a fresh installation. There is no need to reinstall just to get a different progress display. See the [setup guide](../../docs/START-HERE.md) for the first start and accounts.

## Test results

On 2027-01-01T14:38:44Z the offline virtual Pi completed card preparation, all three installation steps and a normal restart. The guest ran the Setup screen installed from the image. The test checked its file path and checksum at each step and on the Accounts screen. Injected missing readings and package waits kept the bar in place. An interruption warning replaced it immediately. Accounts opened when the installed status reader reported completion.

The normal boot skipped repeat installation, preserved the setup records and drive, and left no failed CloudStick units. Checks covered the local website password prompt, Guardian, the USB monitor, the backup inventory, the updater and both automatic timers. Turning the timers off survived a repeat check and a reinstall of the same updater.

- 266 automated checks passed, plus 10 small-screen repeats. The first desktop run used a mismatched development copy of the Manager for two checks. The complete rerun used both the Manager and the setup reader extracted from the same package. No change to the application was needed.
- The browser smoke used synthetic data at desktop and mobile widths. Offline QEMU simulated four ARM cores, 512 MiB of RAM, 64 GiB of card space and a 16 GiB USB drive. Hardware, real network sign-in, public sharing and a real cloud transfer remain untested here. The emulator reported two printer startup errors with printing disabled in the test harness, plus a CPU frequency driver warning. None came from a CloudStick service.
- This test covers fresh setup. An in-place upgrade, rollback to another version and a live release need separate validation. The [previous dev22 results](../dev22/README.md) apply to that earlier build.

## Build and check the packages

From the source checkout, choose a new directory outside the repository. The original recipe still defaults to dev22. Select dev22.1 explicitly for this fix.

```sh
python3 -IB tools/build_dev22.py --version dev22.1 "$HOME/cloudstick-dev22.1-build"
(cd "$HOME/cloudstick-dev22.1-build/packages" && sha256sum --check --strict SHA256SUMS)
python3 -IB -m unittest discover -s tests -p test_dev22_package.py
```

This command builds the six packages and first-boot files. The base operating system and private test machine stay outside the repository. Only the desktop package changed from dev22. Future update plans must identify both the dev22.1 desktop and the unchanged dev22 helper.

Two local builds matched byte for byte on all six packages and first-boot files. The original dev22 package checksums also matched. A separate readback of the compressed image matched the 5,821,693,952 bytes used as the virtual card base. For the two finished downloads use the adjacent `SHA256SUMS` in the download folder. The [source package checksums](SHA256SUMS) cover the six individual packages.

| Item | SHA-256 |
| --- | --- |
| Compressed card image | `a64516cb44430a7a8df6052a22eae30dad90dbdb2b75f2710ec5de36ae540eef` |
| Uncompressed card image | `5fc6f285353230a7b5fc16e535fd7a58fda8cca41fc62b5b6f8129c5986537d9` |
| Laptop package | `ff6fb5e4d572d05d97ec93857a81b3800caa19d1c56be63b497528dfa40a6717` |

[Structured test record](../../docs/PROJECT-STATUS.json) · [Packaging tests](../../tests/test_dev22_package.py)

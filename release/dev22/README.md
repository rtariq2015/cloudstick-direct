# CloudStick dev22 • virtual Pi qualification

This private candidate combines the setup, Wi-Fi recovery, clock, publishing, website, backup and desktop changes with the matching CloudStick Link app. Testing took place on 2027-01-01 13:01:42 UTC. The live Pi, laptop installation and GitHub releases stayed unchanged.

## Which file does what?

| File | Purpose |
|---|---|
| `CloudStick-OS-42.16-dev22-Zero2W.img.xz` | Fresh Pi setup. Writing this image erases the selected card. Reserve it for a spare. |
| `CloudStick-Link-dev20.13_all.deb` | Companion app for supported Debian-family Linux laptops. Keep this separate from the Pi image. |
| `SHA256SUMS` in the download folder | Fingerprints of those two files for checking a copy. |

The in-place update uses a separate package plan. Its test signatures work only inside the isolated lab. A public update needs its own approved, verified release. Never write an image over a working card to update it.

## What passed

| Test | Observed result |
|---|---|
| New setup | The dev22 image completed card preparation and setup, then booted normally. The website required a password. The Wi-Fi monitor ran on schedule and the clock result was readable by the website. No failed CloudStick service remained. |
| Choices after setup | Both checks started automatically. Turning them off survived rerunning setup and reinstalling the same updater. Automatic software installs stayed off. |
| Upgrade | Starting with the dev21 AutoTimers build, the installed dev20.6 updater switched the desktop, helper, website and backup worker to the dev22 application set. It retained the existing updater and Wi-Fi service versions. |
| Interrupted upgrade | After the new website responded, the lab stopped the update before confirmation. The installed recovery services restored dev21 and the updater declined the failed offer when it was presented again. A fresh offer succeeded and retained both rollback packages. |
| Data and restart | The virtual drive, partition identifiers, website settings, file permissions, synthetic credentials, two queued files and database integrity were checked. A later isolated test boot on the same virtual card confirmed dev22 and did not repeat the update. |
| Invalid updates | The tests rejected a different repository’s release, a test issuer under normal trust and an altered update plan before installation. |

The interruption was injected in software. The trial used a disconnected simulated USB interface, a simulated clock reference, synthetic queue data and local release responses. No real power cut, live cloud transfer, real Wi-Fi outage, SD write, Tailscale session or live GitHub download was tested. The upgrade check used a dedicated test boot. Normal desktop startup was tested on both fresh images. Results apply to the tested dev21 AutoTimers starting point. Older or custom installations need their own compatibility check.

On both normal boots the lab disabled printing with the kernel option `systemd.mask=cups.service`. Two dependent print checks (`cups.path` and `cups.socket`) reported failures. These are operating system messages, separate from the CloudStick service checks.

## Technical evidence

- Local base `0e3c8c75f2155a0dfd2b378922542d499df7e12e` on `rtariq2015/cloudstick-wifi-recovery`. Uncommitted candidate. No new PR, GitHub Actions, CodeRabbit or Pullfrog result.
- QEMU ARM64, four Cortex-A53 cores, 512 MiB, 64 GiB virtual SD, 16 GiB virtual USB. Kernel matched the test card. Both launchers used the reviewed offline profile.
- The installed updater on the fresh image is dev20.7.1. An independent review found that the previous staging package could reject a same-version reinstall. The correction was rechecked in source and exercised in the guest. Only the corrected package is in the candidate.
- The old rehearsal launcher expected a different release pair and stopped before guest startup. The isolated dev21 to dev22 rehearsal pinned the plan, all four app packages, recovery assets, reader code and test profile separately. The original release inventory was preserved.
- Two builds matched on all six packages and the first-boot overlay. All 848 control and file entries were checked for safe paths, ownership and permissions. The decompressed image matched the source SHA-256. The six internal package hashes are in [the build manifest](SHA256SUMS).
- Local checks passed across the Pi desktop (106), Link (169), backup (117), updater (194), Wi-Fi recovery (70), virtual Pi utilities (38), first boot (23), HTTP (57), package recipe (4), shell fixtures (34) and website search properties (2). Total 814, with no skips. The browser file listing passed at 390 and 1440 pixels. QEMU trials are separate from this total.
- The packaging script and tests passed Ruff. The staged Python files had the same diagnostic counts and categories as the inputs. Bandit reported two low-severity subprocess notices in the builder. The builder invokes fixed system tools with argument lists, an explicit environment and a timeout. ShellCheck found no diagnostics for the image preparation and package-build scripts.

### Rebuild the original package set

This recipe reproduces the exact dev22 files from the spare-card test. It applies `restore-progress.patch` only to its temporary copy so later Setup screen changes cannot alter a previously verified download. Use a new package version for the progress fix.

As an ordinary user on the existing Linux build machine, choose an unused absolute output directory outside the source checkout. The recipe works on temporary copies, checks the input fingerprints and refuses to replace an existing build.

```sh
python3 -IB tools/build_dev22.py "$HOME/cloudstick-dev22-rebuild"
(cd "$HOME/cloudstick-dev22-rebuild/packages" && sha256sum -c --strict SHA256SUMS)
python3 -IB -m unittest discover -s tests -p test_dev22_package.py
sh tools/dev/check.sh bats
```

This rebuilds the six packages and first-boot overlay. The base operating system image, local QA fixtures and temporary test credentials are excluded from the repository. The retained test record lists hashes, counts and timestamps. Test on a spare microSD only after separate identification and erase approval.

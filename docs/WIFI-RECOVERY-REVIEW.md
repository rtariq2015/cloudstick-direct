# Wi-Fi recovery and CloudStick Link review

**Hold installation.** The Pi can restart as a USB drive becomes writable, and a failed restart can leave backup unavailable. No real device or customer data was used.

## Reviewed candidate

Pi dev21 and Link dev20.12 on `rtariq2015/cloudstick-wifi-recovery`, reviewed locally on 2026-12-31 UTC. The uncommitted edits are based on `0e3c8c75f2155a0dfd2b378922542d499df7e12e`. The base commit alone does not identify this build.

Two independent, read-only source reviews covered the Pi and Link separately. The coordinator reproduced their four findings and found the shutdown failure below. All five cases used temporary files, simulated observations, a test clock or an isolated desktop. They establish program behavior under the stated inputs. No file loss was observed.

### 1. High risk to data integrity · USB becomes writable during restart

[Restart guard, lines 10–22 and 35–61](../device/cloudstick-os/recovery/restart_guard.py) · [Saving restart intent, lines 100–108 and 153–156](../device/cloudstick-os/recovery/wifi_recovery.py)

Both restart paths accept a disconnected USB controller with its writable medium still loaded. The last drive check happens before the Pi saves several records. Those records and the service locks do not stop the controller accepting a host connection. A computer could begin writing when the Pi is about to shut down.

**Reproduction.** Simulating a loaded host connection before the check blocked the request. Starting detached with the medium loaded and simulating the same connection during the reservation still reached the mock reboot call.

**Acceptance test.** Require an unloaded, safely released drive with capture evidence or prove that writing cannot resume until shutdown. Test late attachment during reservation and after the last check for both restart paths. One more sample alone leaves a gap. Do not force an eject.

### 2. High risk to availability · A failed restart can leave backups stopped

[Shutdown marker, lines 113–114 and 385–393](../device/cloudstick-os/recovery/radio_recovery.py) · [Worker, lines 574–577 and 668–709](../device/cloudstick-os/backup/protection.py) · [Recovery timer service](../device/cloudstick-os/recovery/cloudstick-wifi-recovery.service) · [Manual service](../device/cloudstick-os/recovery/cloudstick-restart-pi.service)

The Pi blocks new work before requesting a reboot. If the reboot command cannot even start, the block remains. Both recovery services then skip further requests, and the backup service cannot start normally. This can leave the Pi running without backups until local intervention.

**Reproduction.** A mock command raised an operating system error before launch. History recorded an uncertain restart. The marker remained and the backup loop exited when it tried to send. The fake provider received no calls.

**Acceptance test.** Distinguish a confirmed failure before submission from a lost reply. Restore normal operation on a proven failure while preventing duplicate automatic requests. On uncertain outcomes retain the safety block until the system can verify that no shutdown is pending. Provide an explicit recovery procedure and show the hold in Link. Test refusal, timeout and successful shutdown separately.

### 3. Medium · A slow file can occupy the backup worker past the limit

[Hashing, lines 78–91 and 494–522](../device/cloudstick-os/backup/protection.py) · [Checkpoint, lines 72–99](../device/cloudstick-os/backup/worker.py) · [Listener, lines 112–123](../device/cloudstick-os/laptop/usb_reconnect_pi.py)

The worker checks its 35-second budget before each file. It can continue reading one large file after the restart requester stops waiting at 45 seconds. This delays backup and recovery. No partial file was accepted as verified.

**Reproduction.** A four-block sample with a simulated 20 seconds per block finished local verification after 80 simulated seconds. The coordinator did not measure physical disk speed.

**Acceptance test.** Check the deadline and cancellation between blocks. Keep only proven results, preserve progress safely for slow files and ensure an abandoned check does not occupy the worker indefinitely.

### 4. Medium · Manual restart depends on a prior history entry

[Link readings, lines 160–162](../device/cloudstick-os/laptop/remote.py) · [Button, lines 821–824](../device/cloudstick-os/laptop/start.py) · [Request, lines 60–70](../device/cloudstick-os/laptop/restart_pi.py)

A fresh paired response with an empty history disables Restart Pi. The optional timer may never have run. A history entry is also insufficient to establish that the current service is installed and ready.

**Reproduction.** In the extracted Link application, a simulated fresh paired check with an empty list disabled the button. Adding a single older boot entry enabled it with all other conditions unchanged.

**Acceptance test.** Check support for the manual service independently of the history list. Allow first use only on a verified compatible Pi. Keep confirmation, identity checks and all Pi safety checks.

### 5. Low · Old history can appear current

[History dialog and refresh handling, lines 485–497 and 895–929](../device/cloudstick-os/laptop/start.py)

**Reproduction.** After a successful reading followed by a failed refresh, the isolated dashboard correctly disabled Restart Pi. Recovery history still showed the previous boot under “Latest check.” An old boot could be mistaken for confirmation of the current request.

**Acceptance test.** Tie the displayed history to the current pairing and last successful reading. Mark cached readings as stale after a failed refresh or new request, or hide them until refreshed. Require new evidence to confirm a later boot.

## Checks and limits

The review verified the saved hashes of the four local packages. All 22 selected packaged modules and units matched the corresponding source bytes and expected ownership and write permissions. The 22 changed or new device source and documentation files matched the original test inventory. Its SHA-256 identifier is `cedfdac9208509b50abb186a7f67a934de312236bb654e17e5a43445e9dd5b93`, computed over compact, sorted JSON mapping relative device paths to SHA-256 digests. These checks establish local correspondence, not release authorization.

Link uses the paired host record, asks for confirmation, checks the pairing again and requests one fixed Pi service. Its recovery history uses a limited set of messages. The review found no evidence of passwords or raw network logs in that history. There was no real SSH connection, password entry, provider request, Wi-Fi drop or physical USB test.

The earlier 382 targeted tests and the three-boot ARM guest exercise covered normal scenarios. Those runs did not exercise all five failure cases. No application changes, release, hardware test or GitHub review were part of this review.

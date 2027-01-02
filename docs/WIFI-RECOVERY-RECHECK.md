# Independent review of the corrected Wi-Fi recovery and Link packages

**Hold the Pi rollout.** Two medium-priority cases can prevent the Pi from recovering on its own. Link also has one low-priority reporting issue. No high-priority security or data-integrity defect was confirmed in this review. The synthetic backup remained intact.

## What changed since the first review

| [Original check](WIFI-RECOVERY-REVIEW.md) | Result on the corrected build |
| --- | --- |
| USB becomes writable during shutdown | Passed the reviewed cases. Both paths require an unloaded drive and a matching captured eject. Plugging the cable back in alone cannot reload the drive under the cooperating locks. |
| Backup stays paused after a failed restart | The command launch failure test passed. An earlier failure can still block future restarts, as described below. |
| Slow file verification | Checks pause between blocks and reject changed bytes. The normal upload retry can invalidate progress. |
| First restart with empty history | Passed. Link checks service capability independently of earlier events and checks again before dispatch. |
| Old history shown as current | Passed the original failed-refresh, expiry, new-request and changed-pairing cases. A separate error message needs improvement. |

## 1. Medium · Offline retries can keep postponing recovery

A file can take several attempts to check. Between checks, the normal backup loop reads the entire file and temporarily gives it a second name for upload. Removing that name after a failed upload changes the file's metadata time. The next safety check then rejects its saved progress, even though the file contents are unchanged.

**Evidence.** The extracted [backup worker logic](../device/cloudstick-os/backup/protection.py#L494-L557) binds progress to the [file fingerprint](../device/cloudstick-os/backup/protection.py#L74-L75). The [worker loop](../device/cloudstick-os/backup/protection.py#L706-L746) calls [the normal send path](../device/cloudstick-os/backup/protection.py#L611-L689) after the checkpoint. In the real loop with an offline fake destination, a 20-block file and nine simulated seconds per hashed block, **0 of 20** checkpoint requests reached readiness. The maximum offset was 16 blocks. Seven offline attempts each required a full simulated 180-second read. The queued file stayed intact and its verified download matched when the destination recovered. These timings model a slow file and do not predict hardware speed.

**Acceptance.** Coordinate upload retries with checkpoint progress. Retain content, identity and final digest checks. Never accept a partial hash or ignore all metadata changes. Exercise the actual worker loop with recurring requests and failed uploads, require eventual progress on unchanged files, and reject a changed or replaced file. Check cancellation and normal backup resumption.

## 2. Medium · A restart that never began can block later requests

The Pi saves its intent before restarting. If it cannot read the current boot ID or create the shutdown marker, that intent can remain recorded as uncertain. No command started and there is no shutdown hold. Backups can continue, but later automatic and manual restarts can remain blocked until the next boot.

**Evidence.** [Preparation](../device/cloudstick-os/recovery/radio_recovery.py#L389-L408) happens before the launch error handler. The [guard](../device/cloudstick-os/recovery/restart_guard.py#L73-L84) and [request handler](../device/cloudstick-os/recovery/wifi_recovery.py#L142-L171) preserve the request. In four isolated cases, a simulated boot ID read error or a full filesystem during marker creation on each restart path caused zero launches. After removing the error, 17 healthy minutes followed by 11 disconnected minutes did not rearm recovery. The next manual request never reached the safety check.

**Acceptance.** Handle definite non-submission before launching the command. Clear only this attempt's saved intent, retain the automatic cooldown and preserve any unrelated marker. Test both failures on both paths, rearming and a later supervised request. A lost reply after launch must still prevent replay.

## 3. Low · Link can hide a history read failure

An empty history, malformed JSON, unsafe permissions and a denied read all produced the same empty-history message in the extracted Link app. The [history reader](../device/cloudstick-os/recovery/wifi_events.py#L42-L54) collapses these cases before the [Link dialog](../device/cloudstick-os/laptop/start.py#L494-L509) displays them. This can obscure why a restart is unconfirmed.

**Acceptance.** Distinguish an empty history from an unavailable one. Preserve the fixed public vocabulary and keep raw errors, filenames and network details private. Missing or invalid history must never grant restart permission.

## Evidence and boundaries

Two independent read-only reviewers examined the active local changes on `rtariq2015/cloudstick-wifi-recovery` at base `0e3c8c75f2155a0dfd2b378922542d499df7e12e`. The base commit alone does not identify this uncommitted candidate. The coordinator verified all 24 device inventory entries against SHA-256 `c4fb791dd0a4c7141e2638fc65c49aab621bef3f67c5cdd674bd55ac1c8de42a` and the four package digests stored in [the build record](PROJECT-STATUS.json) under `development.wifi_recovery_fixes`. All 22 selected package entries matched source, ownership and write permissions.

The coordinator reran 29 focused Pi and backup tests, five Link tests under Xvfb and 288 synthetic USB and network combinations. They passed. Separate failure exercises reproduced all three findings. Earlier results of 395 tests and the three-boot ARM trial remain historical. No fresh ARM boot, real USB activity, Wi-Fi drop, login, provider access, installed software change or publication occurred during this review.

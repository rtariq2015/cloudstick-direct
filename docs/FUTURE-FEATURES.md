# Future feature proposals

**Status:** Every item in this document is proposed, deferred, and not implemented by this proposal. Each requires a separate approved scope, privacy review, and acceptance criteria before development or use. This document records no permanent architecture decisions.

Future work should extend the existing installer, provisioner, website, backup, and recovery code where suitable. Keep device identity separate from secrets, treat capabilities as optional and explicit, and preserve clear version boundaries. These are extensibility considerations, not a commitment to new formats, databases, APIs, or background services.

## 1. Permanent device identification

A future system may assign each device a unique, opaque, persistent identifier for ownership, reporting, and per-device authorization. The identifier should not encode a person, location, network, or hardware details. Avoid collecting hardware fingerprints or credentials to identify a device. Define how identity is created, retained, transferred, and revoked in a separately reviewed scope.

## 2. Multiple CloudSticks through one website

The website may eventually support multiple CloudSticks under one owner account. Each device would need distinct authorization and ownership checks, with isolation that prevents one device or user from accessing another’s data or controls. The interface should represent differing device capabilities explicitly; unsupported or unknown capabilities must not appear available. Multi-device support requires separate privacy, authorization, isolation, and acceptance review.

## 3. Scheduled nightly QA backups

An optional scheduler could run QA backups overnight, with an owner-selected schedule and timezone. A design must define durable behavior for missed jobs, clock changes, restarts, and overlapping runs. Backup acquisition must use a consistent, exclusive window and report when that cannot be obtained. A host that can write to storage continuously must not be described as safely snapshottable. Scheduling does not qualify consistency or authorize access to real QA or patient data.

## 4. Optional Rclone destinations

A future optional Rclone integration could copy backups to an owner-approved Google Drive or NAS destination. Destination authorization and credentials must be handled through private external credential stores, never included in the repository or distributable package. Rclone must remain optional and must not become a default installer dependency. Adding a destination requires explicit authorization, privacy review, and tests of transfer, failure, and recovery behavior.

## 5. Persistent SHA-256 deduplication

Persistent deduplication could identify already completed, verified backup content by SHA-256. Interrupted or unverified files must never count as complete. Filenames and paths are not content identities. Any deduplication design must preserve version and retention expectations and must not automatically delete files or discard history. Define persistence, verification, and recovery behavior in a separately reviewed scope.

## 6. Backup verification, recovery, and version history

Future work may extend existing backup, catalog, reconstruction, activation, and recovery implementations with clearer verification and version history. Historical physical tests and completed labs remain valid evidence for the versions and conditions they actually covered; they must not be erased or generalized into current, end-to-end physical acceptance. Current consistency, verification, and recovery limits must remain visible. Restore qualification, safe activation, and retention rules need separate acceptance criteria and, where applicable, spare-media testing.

## 7. Optional scheduled maintenance and safe reboot

Optional scheduled maintenance could support an owner-defined policy and safe reboot windows. Before acting, it would need to check for active work, storage activity, and backup operations, and handle host disconnect, safe eject, or exclusivity where required. A schedule must not imply authority to control device power or services. Define cancellation, missed-window, and recovery behavior before implementation.

## 8. Centralized device health

A future website view could present bounded, read-only device metadata with timestamps, units, and explicit stale or unknown states. A report’s creation time is not a measurement time; old observations must not be shown as current health. Fleet is unsupported for standalone Pi integration in this project. No new resident daemon is proposed for the current installer milestone.

## 9. Unified QA report tracking and automated downloads

A future workflow could track QA reports and automate downloads with authorization scoped per device. It should record durable, verified completion, provenance, and status, and distinguish failure, interruption, stale data, and unknown state. Development should use synthetic fixtures only. Keep real QA and patient data out of AI and development tools. Any production transfer to an approved storage destination needs its own explicit authorization and privacy handling.

## Installer boundaries and later qualification

The current installer development floor remains the existing installer and provisioner: deterministic pinned staging, complete dependency and configuration preflight, explicit first-install versus unsupported-upgrade handling, repeat and failure safety, trusted executable resolution, and mocked Bats, Python, and ShellCheck checks. Reuse the existing website and private owner-provided Wi-Fi, website, and Tailscale authorization. The desktop-helper gap and writable-FAT consistency risk remain documented; neither is resolved by this proposal.

Reserved extension seams are documentation only. Rclone, multi-device management, and nightly jobs are not implemented or installed by this milestone. Spare-SD commissioning, physical qualification, and release remain separate gates.

Later qualification should include synthetic unit and integration tests; explicit authorization for storage destinations; a safely acquired USB read window; and versioned backup and recovery tests on spare media. Production Pi changes require separate approval. None of these gates is passed or authorized by this proposal.

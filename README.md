# CloudStick Direct

**A small USB drive. A browser-accessible file library. A lightweight Raspberry Pi-powered system.**

![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%20Zero%202%20W-c51a4a) ![Interface](https://img.shields.io/badge/interface-V8.2-blue) ![Status](https://img.shields.io/badge/status-development-orange)

CloudStick Direct presents a standard USB mass-storage device to a host while providing a read-only browser interface for retrieving files. The goal is to keep the system simple, resource-conscious and recoverable without installing a client on the host.

> **Development status:** V8.2 is deployed on the project owner's Pi. The repository is being synchronized with the deployed system; it is not yet a complete reproducible distribution.

## Features and verification

| Component | Status |
|---|---|
| Responsive browser interface, file browsing and bulk ZIP downloads | Deployed; owner tested |
| Automatic display scaling and saved display preferences | V8.2 deployed |
| Local emergency interface and authenticated remote access | Deployed |
| Guardian tunnel recovery | Stopped-agent and reboot recovery tested |
| Clock recovery and maintenance diagnostics | Implemented |
| Storage expansion | Disposable FAT32 test passed |
| Backup/restore transaction engine | Experimental; physical retest pending |
| Production storage activation and power-loss recovery | Not validated |

## Architecture

```mermaid
flowchart LR
    H[USB host] --> G[USB mass-storage gadget]
    G --> I[FAT32 backing image]
    I --> R[Read-only filesystem view]
    R --> W[Lightweight Python web interface]
    W --> T[Authenticated HTTPS tunnel]
    T --> B[Browser]
    M[Local maintenance and recovery] --> G
    M --> W
```

The USB host can write to the backing image. The browser interface is read-only. **A read-only mount is not a consistent snapshot while the host writes.** File consistency remains an important review area.

## Hardware and design goals

- Raspberry Pi Zero 2 W with microSD storage and USB gadget support.
- Low memory overhead; avoid additional persistent processes where possible.
- Standard USB mass storage, FAT32 compatibility and browser access.
- Explicit maintenance authorization, verified backups and recoverable changes.

## Storage Manager (experimental)

The planned storage manager will support capacity selection, offline image preparation, verified backups and restoration. A disposable 128 MiB to 256 MiB FAT32 expansion passed on the Pi, preserving five files and three directories. The original test image hash was unchanged. A later backup/restore test stopped on a loop-attachment check; the correction is awaiting physical retest.

Track progress in [issue #1](../../issues/1). No production expansion is approved by these test results. Actual storage changes require safe host disconnection and local authorization.

## Help wanted

Contributions are welcome, especially in:

- USB filesystem consistency and safe read-only access.
- FAT32 image verification, loop-device lifecycle and crash recovery.
- Low-memory performance measurements and bounded resource use.
- Authentication, maintenance authorization and security review.
- Reproducible installation, rollback and automated testing.
- Accessible, responsive browser UI.

Open an issue to discuss a proposed change. Use synthetic data, document test evidence and submit focused pull requests. Do not test experimental changes on clinical equipment.

## Safety and privacy

This is a development project, not a production-ready medical-data service. Obtain equipment and network authorization before deployment. Never commit credentials, tunnel tokens, live endpoint names, USB images, actual reports or personal data. Do not expose privileged storage operations to unauthenticated remote users.

## Roadmap

1. Import and review sanitized deployed source and versioned installers.
2. Complete disposable backup, restore and interruption tests.
3. Validate offline storage activation and rollback.
4. Integrate storage management into the existing interface with local safety gates.
5. Verify resource usage, reboot recovery and reproducible installation.

See [Issues](../../issues) for development status. Verified behavior is distinguished from planned or experimental features.

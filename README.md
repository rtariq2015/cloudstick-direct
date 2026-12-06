# CloudStick Direct

## Observed-change safeguard candidate — 2026-12-06T14:43:49.053852Z

Owner resolved the operating requirement: conventional USB stays connected and writable during normal operation. Local observed-change safeguards candidate (attempt1/2) adds one 100ms selected-file metadata observation and bounded individual reads, withholding the final advertised chunk on detected change. Pre-header failures return503; failures after headers abort without an appended error. Bulk retains existing traversal/ZIP staging/length/growth/size-time/CRC checks, returning503 for detected file changes, with no sampling wait. This is risk reduction only: unseen host buffering and cached/same-size changes remain possible; no quiet/completion/snapshot/integrity guarantee or USB-wide busy detector. Main board remains14 closed/2 open (writable-FAT consistency and whole-request HTTP duration). Candidate only, pending separate fixed independent review and deployment; no Pi/network/service/auth change, commit or push. Existing bot reviews remain prior-SHA evidence; no new CodeRabbit/Pullfrog acceptance.

Next: Coordinator obtains separate fixed independent review of the exact staged tree; no worker publication or deployment. Preserve previous exhausted HTTP2/2 and completed input-only1/1 budgets; this mitigation uses implementation attempt1of2.

**A USB drive for your equipment. A protected website for your files.**

CloudStick Direct turns a Raspberry Pi Zero 2 W into a standard USB mass-storage device with remote, read-only browser access. Compatible equipment saves files as it would to a USB stick; authorized users browse and download them without installing CloudStick software on the host.

[Latest project status](docs/PROJECT-STATUS.md) · [Next steps](docs/NEXT-STEPS.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Draft baseline PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2)

> **Development prototype — December 6, 2026**
>
> Existing USB storage, website and remote access have historical working-device verification. Thirteen tracked software corrections are installed on the Pi, one installer-tool issue is fixed, and two main findings remain open. Physical backup/restoration and fresh-device installation qualification are unfinished. This is a provisional baseline, not a production release.
>
> **Where to find current work:** development and status updates are collected in **draft PR #2**, on `rtariq2015/milestone-0-baseline`. The default branch stays unchanged until the owner approves a merge.

## A look at the website

![CloudStick Direct overview, captured during the authorized December 6 website review](docs/website-review/overview-desktop.png)

*Sanitized screenshot from the existing website. It shows a dated observation, not live device health.*

<details>
<summary>See Storage Manager on desktop and mobile</summary>

![Storage Manager on desktop](docs/website-review/storage-desktop.png)

<img src="docs/website-review/storage-mobile.png" alt="Storage Manager on a mobile screen" width="320">

</details>

## How it works

```mermaid
flowchart LR
    A["Authorized USB host"] -->|"Saves files normally"| B["Pi Zero 2 W<br/>Virtual USB storage"]
    B -->|"Read-only file access"| C["Password-protected website"]
    C -->|"HTTPS through Tailscale Funnel"| D["Authorized browser"]
```

The original files stay on the Pi. Tailscale Funnel provides remote HTTPS access to the website; it is not a cloud backup service.

**Storage limitation:** reading a host-writable filesystem does not guarantee a consistent snapshot. Files being written can be incomplete or change during a read. This remains an open issue; allow host writes to finish and use safe eject before offline maintenance.


The reviewed observed-change download safeguards are installed: individual downloads briefly sample selected-file metadata and stop detected incomplete/changing transfers; bulk downloads retain their existing change checks and give a retry response. USB stays connected and writable. These checks reduce risk; they do not establish a consistent snapshot or a reliable host-busy signal.

## What is included

| Component | Purpose | Evidence and limits |
|---|---|---|
| USB mass storage | Presents a writable USB drive to a compatible host | Historical 16 GiB working-device verification |
| File browser | Browse original files; individual and bulk ZIP downloads | Historical user verification; new normal individual PDF and one-file ZIP download checks passed; concurrent-write consistency remains unverified |
| Protected remote access | Existing authentication and HTTPS through Tailscale Funnel | Historical working-device observations |
| Control Center and diagnostics | Display operational information and maintenance controls | Existing source and dated website observations; not continuous monitoring |
| Wi-Fi Guardian and clock recovery | Monitor connectivity and attempt bounded recovery | Implemented; full captive-portal/failover qualification remains incomplete |
| Storage Manager | Report capacity and backup status | Historical API/interface verification; not proof of a successful backup |
| Backup and restoration | Create and reconstruct backups with guarded maintenance paths | Simulation/disposable-file tests; real recovery qualification incomplete; live restoration activation not enabled |
| Fresh installer | Stage and provision the existing implementation | Local simulation evidence; fresh-device hardware qualification pending |

## Current progress

| Area | Current position |
|---|---|
| Source recovery | 49 selected original payload paths reconciled across two dated collections; not an atomic whole-device snapshot |
| Confirmed software findings | **13 source fixes installed on Pi + 1 installer-tool fix; 2 open** — see [current status](docs/PROJECT-STATUS.md) |
| Latest installed correction | Wi-Fi trial budget reserves rollback time; source verified, no failover triggered |
| Automated validation | Latest Wi-Fi correction: **30 selected local passes; 22 independent passes**; independent review accepted the scoped change |
| External reviews | CodeRabbit and Pullfrog findings are recorded against their reviewed commits; no fresh current-head approval claimed |
| Baseline publication | One open draft PR; no automatic merge or release |
| Hardware acceptance | Physical backup, restoration and fresh installation remain unqualified |

The [HTTP deadline policy](docs/HTTP-DEADLINE-PROPOSAL.md) is approved, but implementation stopped safely after two attempts without a code candidate. HTTP lifetime and writable-FAT consistency remain unresolved. A separately owner-approved input-only15s header/body mitigation has passed independent review and is installed on the Pi. Source hash, syntax, website service and authentication challenge were verified; it does not cap authentication, handler work or download lifetime.

Fixes are applied in small reviewed changes. A source-code installation, a passing simulation and a successful real-device operation are recorded separately. Read the timestamped [Markdown status](docs/PROJECT-STATUS.md) or [structured JSON status](docs/PROJECT-STATUS.json) for the latest evidence.

## Using an existing device

1. Power the configured Pi and connect its USB data port to an authorized, compatible host.
2. Save files using the host's normal USB-storage workflow.
3. Open your privately configured website address and sign in.
4. Browse and download files through **Files**.
5. Use **USB & Storage** and **Diagnostics** to view the available status information.

Remote access requires connectivity. USB operation still depends on a powered, healthy Pi. Safe eject and host disconnection are required before offline maintenance.

## Installation and recovery

The reference device is a **Raspberry Pi Zero 2 W**, with a suitable microSD card, USB data cable, power and a compatible operating system. The documented deployment uses Debian 13/aarch64 and a 16 GiB virtual USB image; these are reference details, not a guarantee for every device.

The installer is a development candidate. **Do not run it on an existing working device.** Start with [installation requirements and gates](docs/INSTALLATION.md), then [deployment](docs/DEPLOYMENT.md) and [recovery](docs/RECOVERY.md).

A backup stored on the same microSD card cannot protect against physical card failure. Independent backup and recovery qualification remain necessary.

## Project documentation

| Start here | Technical reference |
|---|---|
| [Current status](docs/PROJECT-STATUS.md) | [Architecture](docs/ARCHITECTURE.md) |
| [Next steps](docs/NEXT-STEPS.md) | [Baseline and provenance](docs/BASELINE.md) |
| [Known issues](docs/KNOWN-ISSUES.md) | [Deployed-source reconciliation](docs/DEPLOYED-BASELINE.md) |
| [Changelog](docs/CHANGELOG.md) | [Testing and evidence](docs/TESTING.md) |
| [Roadmap](docs/ROADMAP.md) | [Security](docs/SECURITY.md) |
| [Installation](docs/INSTALLATION.md) | [Deployment and operations](docs/DEPLOYMENT.md) |
| [Recovery](docs/RECOVERY.md) | [External website review](docs/EXTERNAL-WEBSITE-REVIEW.md) |

For ChatGPT or a future development session, begin with [Latest Project Update for ChatGPT](docs/PROJECT-STATUS.md#latest-project-update-for-chatgpt) and [PROJECT-STATUS.json](docs/PROJECT-STATUS.json). GitHub reports development status and dated operational evidence; it does not grant access to or control over the Pi.

## Privacy and authorized use

Use only with authorization from the equipment owner and network operator. Test with synthetic data. Keep passwords, tokens, private endpoints, patient information, actual USB contents and disk images out of this repository.

CloudStick Direct is an independent personal development project. Public HTTPS and password protection alone do not establish regulatory compliance or production readiness.

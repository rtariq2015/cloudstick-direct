# CloudStick Direct

**Plug it in like a USB stick. Open your files in a web browser.**

CloudStick Direct is a personal Raspberry Pi project that turns a small computer into a network-accessible USB drive. It is designed for equipment that can save files to a normal USB stick but cannot install additional software.

> **Current status — December 5, 2026:** Working personal prototype. The USB, website and remote connection are operational on the developer's device. Backup and recovery software is installed, but final physical recovery testing and fresh-device installation testing remain unfinished.

## How does it work?

```mermaid
flowchart TD
    A["Computer or equipment<br/>Saves a file to USB"] --> B["CloudStick<br/>Raspberry Pi Zero 2 W"]
    B --> C["16 GiB virtual USB<br/>Original files stay on the Pi"]
    C --> D["Password-protected website<br/>Browse and download"]
    D --> E["Tailscale Funnel<br/>Remote HTTPS connection"]
    E --> F["Your phone or computer<br/>Open in a browser"]
    C -. "Offline backup, under qualification" .-> G["Separate compressed backup<br/>On the microSD card"]
    classDef device fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef storage fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef pending fill:#fef3c7,stroke:#b45309,color:#78350f
    class B,D,E device
    class C storage
    class G pending
```

Think of it as a regular USB stick with its own small website. The equipment saves files as usual; you can retrieve them through a browser without moving the stick to another computer. The website is read-only for the original files.

## What can I do with it?

| Feature | What it means in everyday language |
|---|---|
| Virtual USB | Your equipment sees a standard 16 GiB USB drive. |
| File browser | Find, view and download files through a website. |
| Bulk downloads | Select several files and download them in a ZIP archive. |
| Remote access | Open the protected website without installing a browser-side VPN client. |
| Guardian | Periodically checks connection and device health. |
| Clock recovery | Helps correct the device clock when normal time synchronization is unavailable. |
| Storage Manager | See USB capacity, available space and backup statistics. |
| Backup and recovery | Software is installed to make and reconstruct compressed backups; real current-USB recovery is still being qualified. |

## Using CloudStick

### If you already have a configured device

1. Power on the Pi and connect its USB data port to an authorized, compatible host.
2. Save files to the USB drive as you normally would.
3. Open your own CloudStick website address and sign in.
4. Choose **Files**, browse a folder and download the files you need.
5. Open **USB & Storage** or **Diagnostics** to check device status.

Use safe eject and disconnect the host before offline maintenance. The live read-only filesystem view is not a guaranteed consistent snapshot while the host is writing. Allow writes to finish; this design still requires consistency qualification.

### If you are starting from scratch

You will need a Raspberry Pi Zero 2 W, a suitable microSD card (the developer uses 64 GB), a USB data cable, power and a supported Raspberry Pi OS installation. A monitor, keyboard and OTG adapter are useful for local maintenance.

A guided baseline installer has been developed. Historical provisioning tests reported eight passes; current isolated validation reports seven passes and one privileged fixture skipped. **It is not a hardware-qualified installation release.** Sanitized source and candidate instructions are available in [draft baseline PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2). Do not run the installer on an existing working device.

See [Project status and technical notes](docs/PROJECT-STATUS.md) for details.

## Where are we in development?

| Milestone | Status |
|---|---|
| USB, website and remote access | Working on the development Pi |
| Networking and memory cleanup | Completed |
| Historical backup compression and space recovery | Completed |
| Backup inventory and website API | Installed and checked |
| Backup and restoration engines | Installed; automated tests passed |
| Baseline installer | Developed; fresh-device qualification pending |
| Safe live restoration activation | Not enabled |
| Full physical backup and recovery test | Pending local console access |
| Sanitized source publication | Draft PR #2 open; independent reviews completed; findings and full acceptance remain outstanding |

The goal is to finish the original single-device personal system before adding more features.

## Frequently asked questions

**Do I need to install software on the computer saving files?**  
No CloudStick-specific software is required on a compatible USB host.

**Does it upload all my files to a cloud storage provider?**  
No. In the current configuration, files remain on the Pi. The tunnel provides network access; it is not a cloud backup service.

**What happens if the internet stops working?**  
Local USB storage can continue independently, provided the Pi remains powered and healthy. Remote browser access will be unavailable until connectivity returns.

**Can I recover my files if the SD card fails?**  
A backup on the same card cannot protect against physical card failure. Keep an independent backup in an authorized location.

**Can I install this today on another Pi?**  
The installer is a development candidate, not a hardware-qualified release. Read the [candidate installation instructions](docs/INSTALLATION.md) and qualification limits before any separately approved fresh-device work.

## Safety and privacy

This is a personal development project, not a certified medical-data service. Obtain equipment, network and data-access authorization before workplace use. Use synthetic files for testing. Public HTTPS and password protection alone do not establish compliance. Do not publish private device addresses, credentials, actual reports or USB images.

[Project status](docs/PROJECT-STATUS.md) · [Issues and feedback](../../issues)
# Recovered source baseline — provisional

For the latest portable project context, read [status for ChatGPT and the owner](docs/PROJECT-STATUS.md),
[structured JSON](docs/PROJECT-STATUS.json), [next steps](docs/NEXT-STEPS.md),
[changelog](docs/CHANGELOG.md) and [status/diagnostics integration assessment](docs/STATUS-INTEGRATION.md).
While PR #2 is draft, use its branch for current reports. Device-health observations
are dated snapshots, not live telemetry or permission to control the Pi.

Milestone 0 now includes the original installer layout, selected website/Guardian
updates and isolated tests. It has not been deployed. Read the
[baseline evidence](docs/BASELINE.md), [installation gates](docs/INSTALLATION.md),
[architecture](docs/ARCHITECTURE.md), [tests](docs/TESTING.md),
[security](docs/SECURITY.md), [recovery](docs/RECOVERY.md),
[deployment/operations](docs/DEPLOYMENT.md), [known issues](docs/KNOWN-ISSUES.md)
and [roadmap](docs/ROADMAP.md). [Deployed-source reconciliation](docs/DEPLOYED-BASELINE.md)
now confirms all 49 inventoried original payload hashes across two dated collections;
the six protected-file access gaps are closed. This is not an atomic whole-device snapshot.
Historical functional claims remain historical;
new read-only source/configuration observations do not renew physical qualification.

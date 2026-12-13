# CloudStick Direct Preview 4

Preview 4 applies the supplied CloudStick design to the existing Qt Manager. It uses shared Light and Dark palettes, a narrower setup frame, device and status cards, and compact file navigation. Follow System uses the existing laptop appearance preference. The product version is `0.7.0-preview.4` and the Debian package version is `0.7.0~rc4`.

## Actual Qt captures

The images show the running application with synthetic device readings, file names and installer operations. They include 1280×840 desktop windows, one 1024×768 laptop capture and a 720×600 window at 150% scaling. The comparisons place the installed Preview 3 UI and the Preview 4 build side by side.

| Page | Light | Dark |
| --- | --- | --- |
| Home | [Light](screenshots/preview-4/light/home-waiting.png) | [Dark](screenshots/preview-4/dark/home-waiting.png) |
| Overview | [Light](screenshots/preview-4/light/overview.png) | [Dark](screenshots/preview-4/dark/overview.png) |
| Devices | [Light](screenshots/preview-4/light/devices-rejected.png) | [Dark](screenshots/preview-4/dark/devices-rejected.png) |
| Installation | [Light](screenshots/preview-4/light/installation-review.png) | [Dark](screenshots/preview-4/dark/installation-card.png) |
| Backup | [Light](screenshots/preview-4/light/backup.png) | [Dark](screenshots/preview-4/dark/backup.png) |
| Accounts | [Light](screenshots/preview-4/light/account-setup.png) | [Dark](screenshots/preview-4/dark/account-setup.png) |
| Files | [Light](screenshots/preview-4/light/files.png) | [Dark](screenshots/preview-4/dark/files.png) |
| Diagnostics | [Light](screenshots/preview-4/light/diagnostics-needs-attention.png) | [Dark](screenshots/preview-4/dark/diagnostics-needs-attention.png) |
| Updates | [Light](screenshots/preview-4/light/updates.png) | [Dark](screenshots/preview-4/dark/updates.png) |
| Settings | [Light](screenshots/preview-4/light/settings.png) | [Dark](screenshots/preview-4/dark/settings.png) |
| Advanced | [Services](screenshots/preview-4/light/services.png) | [Terminal](screenshots/preview-4/dark/terminal.png) |

- Before and after. [Overview](screenshots/preview-4/comparison/overview.png), [Devices](screenshots/preview-4/comparison/devices-rejected.png), [Installation](screenshots/preview-4/comparison/installation-card.png).
- Setup walkthrough. [Welcome](screenshots/preview-4/laptop-installation.png), [Card selection](screenshots/preview-4/light/installation-card.png), [Personalization](screenshots/preview-4/light/installation-preferences.png), [Review](screenshots/preview-4/light/installation-review.png), [Preparation in progress](screenshots/preview-4/light/installation-preparing.png), [Safe eject](screenshots/preview-4/light/installation-eject.png), [Boot](screenshots/preview-4/light/installation-boot.png).
- Exceptions and recovery. [Empty device list](screenshots/preview-4/light/devices-empty.png), [Unreachable device](screenshots/preview-4/light/devices-unreachable.png), [Identity review](screenshots/preview-4/light/device-identity-guide.png), [Previous card operation](screenshots/preview-4/light/installation-recovery-dialog.png), [Support report preview](screenshots/preview-4/light/support-preview.png).
- Compact and connected views. [Card selection at 150%](screenshots/preview-4/compact/installation-card.png), [Review at 150%](screenshots/preview-4/compact/installation-review.png), [Synthetic read-only Files connection](screenshots/preview-4/light/files-connected.png).

## What changed

Overview groups website, USB and backup checks beneath device identity. Four metric cards show the last recorded readings. Processor, memory and system storage use measured percentages. Temperature shows degrees. The backup service and verified cloud transfer remain separate.

Devices pairs saved devices with a focused detail card. A rejected identity gives the user a verification action next to that device. Device keys still require independent verification.

Installation places the current task above Back and its primary action. The reviewed plan and separate card and first-boot approvals still govern the write. Interrupted preparation retains the previous operation record. Safe eject and post-boot checks have dedicated states tied to the existing controller.

Home, Backup, Account setup, Files, Diagnostics, Updates, Settings and Advanced tools share the same visual vocabulary. Files uses a compact connection toolbar and two panes on wider windows. Backup shortcuts open the existing purpose-specific sign-in, destination or activation confirmation. A support report can be previewed and saved from diagnostics. The software update page distinguishes Manager updates from the unavailable in-place Pi upgrade.

## Verification and review

Actual Qt suites exercised 175 test cases across Fluent, legacy setup, SD-card setup, product flow, Manager, Files, Updates and the sandboxed Qt WebEngine terminal. The five Fluent cases also passed at 150% scaling. Tests used disposable card targets, accounts and SSH transports. No account, physical card or running Pi change was required. The compact review was checked with both approval controls and the disabled preparation action.

A read-only visual reviewer verified and opened 11 pinned images against the supplied reference and PC Manager. The reviewer found that the compact review could obscure a consent. The revised layout puts both consents above the action bar and indicates when more details can be scrolled. A separate read-only source review accepted the 26 pinned files for the main UI change. A bounded Files delta review accepted the compact connection toolbar and retained transfer protections. The New folder shortcut remains visible when the workspace is writable. The scope of the reviews was local.

The supplied prototype was exercised in a browser for navigation, wizard forward/back and theme switching. The design comparisons used actual Microsoft screenshots for health checks and hierarchy, navigation, file browsing, settings, updates and first-run account setup. No external screenshot or supplied reference artwork ships in the application. [Microsoft PC Manager](https://pcmanager.microsoft.com/), [Fluent 2](https://fluent2.microsoft.design/), [WinUI Gallery](https://github.com/microsoft/WinUI-Gallery), [Windows 11 Explorer and device settings](https://blogs.windows.com/windows-insider/2023/07/21/announcing-windows-11-insider-preview-build-22621-2050-and-22631-2050/), [Windows Update](https://support.microsoft.com/en-us/windows/deployment/updates-lifecycle/inside-this-update), [Windows 11 out-of-box account setup](https://learn.microsoft.com/en-us/entra/identity/devices/device-join-out-of-box).

## Install and update

Use the Manager package on an already qualified Linux desktop. [Preview 4 release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.4) In an installed Manager, choose **Updates** and use the Preview channel. Review the update before approving the system package installer. Open **CloudStick Direct Manager** from the application menu and confirm the version under **Settings → About CloudStick Direct**. A fresh SD-card setup automatically checks for the matching release.

The preview uses the verified Candidate3 core and matching account runtime in the unified manifest. The currently qualified desktop runtime is Python 3.12 with PySide6 and Qt 6.12.1 for Linux x86-64. [Package and update instructions](PRODUCT-RELEASE.md)

The distributed package has 230 verified files and 47 unchanged original Pi payload files. The extracted package loaded its own QML and dispatched Home-to-Installation in a disposable launch. The exact-package tests passed 18 cases and 13 subtests, with one optional case skipped. All six GitHub asset sizes and digests matched. The production client discovered Preview 4 and verified the downloaded Manager and Pi core. GitHub currently lists the release as mutable.

## Remaining backend qualification

- Filen account sign-in still uses the protected native CLI prompts. Folder review and backup activation use existing protected actions. Independently verify a transfer by downloading and comparing a test file.
- The Manager needs a separately qualified installation on a spare card and test Pi to establish current hardware and account results.
- In-place Pi upgrades and rollback, supported remote configuration changes, and a standalone Manager runtime remain open. Broad automatic repair and unverified Pi update controls are unavailable.

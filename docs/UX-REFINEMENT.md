# CloudStick Direct Preview 3 usability qualification

The installed development build was reviewed page by page using the actual Qt application. Captures used synthetic profiles and device results. The installed build accepted Preview 2 as a newer Debian version even though it came from older application source. Preview 3 recognizes public product versions separately from development package versions. The normal setup path requires the exact verified Manager inventory and matched components. A development build can move to Preview 3 using the laptop’s native installer with explicit approval.

The revised layouts use shared FluentQt controls, page-width limits, prominent actions, and expandable technical details. Microsoft’s guidance informed the visual hierarchy and use of purposeful icons. Qt documents availability of the FluentWinUI3 style on supported platforms. [Microsoft design guidelines](https://learn.microsoft.com/en-us/windows/apps/design/guidelines-overview), [Qt FluentWinUI3 reference](https://doc.qt.io/qt-6/qtquickcontrols-fluentwinui3.html)

## Running application captures

The Light captures use 1280×900. The Dark captures use a 720×600 window with 150% scaling. The captures show synthetic data and fixture outcomes. They do not represent live Pi acceptance.

| Page | User task | Captures |
|---|---|---|
| Home | Start installation, resume the previous setup, or go directly to an everyday task. | [Home](screenshots/preview-3/light/home-waiting.png) |
| Overview | See the selected device, the date of the last reading, the three service summaries, and device readings. Open diagnostics or a verified website. | [Light](screenshots/preview-3/light/overview.png) · [Compact before a check](screenshots/preview-3/dark/overview-waiting.png) |
| Devices | Select a device and see its check result. Rename its display label without changing the pinned identity. Review a rejected identity using an independently confirmed fingerprint. | [List](screenshots/preview-3/light/devices-waiting.png) · [Compact identity rejection](screenshots/preview-3/dark/devices-rejected.png) · [Guide](screenshots/preview-3/dark/device-identity-guide.png) · [Registration](screenshots/preview-3/light/device-registration-dialog.png) |
| Setup | Start one download and verification. Select the SD card, enter preferences, and approve the exact preparation and first boot. | [Welcome](screenshots/preview-3/light/installation-welcome.png) · [Card](screenshots/preview-3/light/installation-card.png) · [Preferences](screenshots/preview-3/light/installation-preferences.png) · [Review and approvals](screenshots/preview-3/dark/installation-review.png) |
| Preparation and recovery | See actual operation state, safely eject, or review the retained record and check an already running Pi. | [Preparing](screenshots/preview-3/dark/installation-preparing.png) · [Safe eject](screenshots/preview-3/light/installation-eject.png) · [Pi boot](screenshots/preview-3/light/installation-boot.png) · [Recovery review](screenshots/preview-3/dark/installation-recovery-dialog.png) |
| Files | Browse two sides, search filenames, and manage supported transfers with a separate write approval. The compact view switches between panes. | [Disconnected](screenshots/preview-3/light/files.png) · [Read-only connection](screenshots/preview-3/light/files-connected.png) |
| Backup and accounts | Check the backup service and find the sign-in, private folder, and activation actions. | [Backup](screenshots/preview-3/light/backup.png) · [Accounts](screenshots/preview-3/light/account-setup.png) |
| Diagnostics | Run a check, focus on failed items, and preview a private support report. Passed, unavailable, and untested checks remain expandable. | [Summary](screenshots/preview-3/light/diagnostics.png) · [Problem](screenshots/preview-3/dark/diagnostics-needs-attention.png) · [Support preview](screenshots/preview-3/dark/support-preview.png) |
| Updates and Settings | Check the installed and published versions, choose update preferences, and find component details in About. | [Updates](screenshots/preview-3/light/updates.png) · [Development build](screenshots/preview-3/light/updates-development.png) · [Settings](screenshots/preview-3/light/settings.png) |
| Advanced tools | Find the detailed service checks and optional terminal. | [Services](screenshots/preview-3/light/services.png) · [Terminal](screenshots/preview-3/light/terminal.png) |

Installed references include the earlier [Overview](screenshots/preview-3/installed-reference/overview.png), [Devices](screenshots/preview-3/installed-reference/devices-rejected.png), [Installation](screenshots/preview-3/installed-reference/installation-welcome.png), and [Updates](screenshots/preview-3/installed-reference/updates.png).

## Verification

- One independent visual review of the representative pages accepted the layout pattern for the other pages. It requested clearer snapshot age, visible identity guidance, a clearer wizard entry, and reachable approvals at compact size. The final captures show those changes.
- The independent source review found no critical or important regressions in the inspected diff. Bounded follow-up reviews confirmed the final presentation changes and the retained SD claim boundary.
- Across the focused Qt suites, 175 tests passed. Five Fluent tests also passed at 150%. The focused Python suites passed 71 tests and 40 subtests, with two skipped. The offline browser smoke passed at both viewport sizes.
- The production-scope scans recorded 30 Ruff findings and nine Bandit findings. The Medium Bandit entry concerns the existing temporary SSH trust file. These scans are separate from the source review.
- The corrupt or uncertain card record remains protected. The recovery dialog guides users to keep the record and check an already running Pi. Starting or ejecting the card again remains gated by the existing controller.

## Published package

Preview 3 contains 220 verified package files and retains 47 original Pi payload files. All six GitHub asset sizes and digests matched. The production release client selected Preview 3 and verified both published components. The Manager package is 418,680 bytes with SHA-256 `4ec8024a0bd254d4809df3468e644e7d1a38b566ccf9ef68762c97abb52d0ef0`. [Preview 3 release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.3)

## Laptop installation

The approved laptop installation exited 0. All 220 installed files matched the package contents, ownership and modes. Both Manager profiles were backed up and matched their original contents. The installed updater verified exact agreement with the published setup manifest. The visible Fluent Home window loaded the new preview controls.

## Remaining work

Filen still uses its protected native authentication prompts. Account identity, the effective backup destination, and a downloaded transfer remain separate verification steps. The backup page shows the evidence available from service checks and leads to the existing account and folder controls. In-place Pi updates and fresh-laptop runtime provisioning require separate implementation and qualification. Live account, spare-card, and physical first-boot qualification for Preview 3 remain separate from these tests.

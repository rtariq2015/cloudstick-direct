# Preview 5 UI stabilization

Preview 5 preserves the Preview 4 design and the existing Qt/PySide6 architecture. The package version is `0.7.0~rc5`. Device enrollment, administrator approval, one-use SD preparation, protected account actions and explicit backup activation continue through their existing controllers.

## Confirmed dropdown defect

The installed Preview 4 Terminal reproduced the blank-looking authentication menu on the laptop’s Wayland session. The control had both expected choices and light text from CloudStick’s Dark theme. Qt FluentWinUI3 painted its popup and row backgrounds with images selected from the desktop’s light scheme. The popup palette was already dark. The image backgrounds made the light options hard to read.

All Manager dropdowns now use the shared CloudStick select. It uses Qt’s customizable controls for the popup and delegate, with theme-bound backgrounds, foregrounds and selection marks. The list fits the window, opens above the control when there is more space there, and scrolls when required. The captured authentication menus show both full option labels. [Qt ComboBox customization](https://doc.qt.io/qt-6/qtquickcontrols-customize.html) · [Qt popup positioning and overlay](https://doc.qt.io/qt-6/qml-qtquick-controls-popup.html)

## Discovery on the laptop

Avahi and its command-line tool were available. The current Wi-Fi had a default route and multicast enabled at the interface. Preview 4 only admitted IPv4 SSH advertisements reported by Avahi. Thus a reachable Pi without such an advertisement was invisible to that discovery path. Its command also had no per-interface option. The inspection could establish this coverage gap. It could not establish which advertisements either Pi sent or whether multicast was blocked between devices.

**Find on local network** reads the laptop’s existing neighbor entries on a single connected private hardware-backed interface. It sends no queries to the listed devices. The actual local cache returned three to four recent addresses while inspected. The address may represent any recently seen device. **Find Tailscale devices** read eight IPv4 peers from the existing authenticated local daemon. **Add manually** moves focus to the enrollment fields. Candidate selection clears any prior identity evidence, and enrollment still requires independent host-key confirmation. A cancelled search ignores late results. Missing tooling, unavailable links or daemon, timeout, and an empty list have distinct results. [Avahi browse options](https://manpages.ubuntu.com/manpages/noble/man1/avahi-browse.1.html)

Scoped live service advertisement qualification remains open. Local discovery uses the existing kernel cache. A Pi absent from that cache may still be reachable by its address or hostname. No subnet or port sweep is included. The application does not treat a listed address as evidence that SSH is enabled or that the device is a Pi.

## Actual open menus and other states

The menu gallery uses the real Qt application and synthetic device data. Both before and after images were captured on the laptop’s Wayland environment. The X11 captures used Xvfb at 720×600 logical pixels and 150% Qt scaling. Each gallery contains 22 open-menu captures, including a scrolled discovery menu, plus the default Account setup screen. Five additional advanced installation menus were opened in each theme.

| Evidence | Actual captures |
| --- | --- |
| Authentication before and after | [Installed Preview 4](screenshots/preview-5/preview-4-before.png) · [Preview 5 Dark Wayland maximized](screenshots/preview-5/wayland-dark/terminalAuthentication.png) · [Preview 5 Light compact X11 150%](screenshots/preview-5/x11-light/terminalAuthentication.png) |
| Device discovery and identity review | [Scrolled candidates](screenshots/preview-5/x11-light/candidateChoice-scrolled.png) · [Rejected identity](screenshots/preview-5/states/devices-rejected.png) · [Verification guide](screenshots/preview-5/states/device-identity-guide.png) |
| Installation | [SD card dropdown](screenshots/preview-5/wayland-dark/sdCards.png) · [Review](screenshots/preview-5/states/installation-review.png) · [Preparing](screenshots/preview-5/states/installation-preparing.png) · [Eject](screenshots/preview-5/states/installation-eject.png) · [Boot](screenshots/preview-5/states/installation-boot.png) · [Recovery](screenshots/preview-5/states/installation-recovery-dialog.png) |
| Account setup and Files | [Default Account setup](screenshots/preview-5/wayland-dark/account-settings-collapsed.png) · [Advanced authentication](screenshots/preview-5/wayland-dark/account-authentication.png) · [File transfer policy](screenshots/preview-5/wayland-dark/filesConflictPolicy.png) |
| Overview, diagnostics and preferences | [Overview](screenshots/preview-5/states/overview.png) · [Diagnostics](screenshots/preview-5/states/diagnostics-needs-attention.png) · [Support preview](screenshots/preview-5/states/support-preview.png) · [Update channel](screenshots/preview-5/wayland-dark/productChannel.png) · [Appearance menu](screenshots/preview-5/x11-light/appearanceChoice.png) |

## Interaction qualification

- **Menus.** Real Qt controls accept mouse and keyboard input. The regression test exercises opening with synthesized Qt touch, visible options in Light and Dark, Escape, click outside, keyboard movement and Enter selection. The actual enrollment dropdown scrolled through a larger list. Physical touchscreen input was not exercised.
- **Navigation and controls.** Walked Home, Overview, Devices, Installation, Files, Backup, Account setup, Diagnostics, Updates, Settings, Services and Terminal using disposable contexts. The existing Home destinations, historical-reading labels, multi-step installer, transfer confirmations, diagnostic report preview, update recovery and protected SSH routes retain their behavior.
- **Terminal and account actions.** Tailscale, Filen and public-website cards now belong only to Account setup. Its connection controls start collapsed. Ordinary Terminal has more usable space and retains its existing SSH actions.
- **Files and Services.** Active transfer progress and cancellation appear above the file panes, with a bounded scroll area for multiple jobs. The optional website restart still requires a verified eligible connection and explicit approval. Its requirements are available under details.
- **Tests.** 178 focused Qt, WebEngine and installer cases, plus 56 discovery and device integration cases. Six Fluent cases repeated at 150% scaling. An initial legacy fixture still mocked the old subprocess entry point. The two affected read-only checks failed against synthetic targets. The fixture now intercepts the bounded probe transport, and all 38 device integration cases passed. The test-only address was absent from the local Tailscale peer list. The existing two-size browser smoke passed.
- **Independent review.** The reviewer checked 16 source pins and seven actual captures. The scoped review accepted readability, positioning, ordinary Terminal separation, local discovery limits and retained enrollment controls. The reviewer used source and visual captures. Automated tests were run separately.

## Release verification

The verified Debian package contains 230 files and preserves 47 original Pi payload files. An extracted-package launch opened the Dark authentication dropdown successfully. The exact-package and release suite passed 18 tests and 13 subtests, with one optional case skipped. All six published asset sizes and digests matched. The production client discovered the preview and downloaded both verified packages. [Preview 5 release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.5)

## Installed laptop qualification

The owner approved the laptop-only upgrade. The released Debian package installed successfully. Readback verified all 230 packaged files, including file contents, modes and root ownership. Both existing Manager profiles and their recovery records were preserved. Manager opened to Home in the laptop’s graphical session.

Installed-package checks used real Qt windows and disposable profiles. The Terminal authentication choices were readable in Light and Dark. The maximized galleries exercised 22 open menu states per theme, including scrolling and Escape dismissal. Five additional installer dropdowns per theme opened at 720×600 with Qt scaling set to 150%. A separate Qt test verified mouse, keyboard and synthesized touch interaction at that scale. Physical touch input remains untested. [Installed Dark menu](screenshots/preview-5/installed-laptop/terminal-dark.png) · [Installed Light menu](screenshots/preview-5/installed-laptop/terminal-light.png)

The Devices buttons listed six local neighbor addresses and eight existing Tailscale peers. The Tailscale list contained the test Pi candidate. The local list missed its saved address initially. After one probe to that address on the directly connected private link, the address appeared in the installed discovery backend. The probe received no ICMP reply. This verifies the neighbor-cache behavior and explains why the saved address was missing from the first result. The laptop’s resolver had mDNS disabled on that link.

The smallest usable fallback is **Find Tailscale devices** when signed in, or entering the Pi’s known address. Selecting the observed Tailscale candidate left identity confirmation pending. SSH identity and service reachability were outside this discovery check. There were no device enrollments, network sweeps, Pi configuration changes or account changes.

## Next qualification

Graphical Filen authentication is the next backend increment. The current native sign-in requires its protected interactive prompts. Safe remote settings changes, Pi upgrades and rollback, and a standalone desktop runtime remain next-stage work.

## Preview 6 device enrollment

Preview 6 moves **Save device** onto the identity verification step. The connection summary stays alongside the public key and independent fingerprint. The dialog closes after registration succeeds. If validation fails, the message appears beside the button. The Tailscale picker fills the private route and preserves the local address. [Light at 150%](screenshots/preview-6/light-verify-and-save.png) · [Dark at 150%](screenshots/preview-6/dark-verify-and-save.png) · [Preview 6 release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.6)

All 24 Qt Manager and 38 device integration cases passed. Two focused Manager cases and the rendered wizard passed at 150% scaling. The exact Debian package verified 230 files, safe root ownership and modes, inert control files, and 47 unchanged Pi payload files. The public client downloaded and verified both release components. The focused release and desktop update suite passed 11 tests with two optional skips. A separate older packaging suite reproduced the same five fixture failures on the Preview 5 baseline. The exact package inventory fixture passed independently.

The independent review accepted the scoped application and visual changes at commit `0e715fa5036b4ee53be95cb186834f0c34e91b83`. It matched all seven supplied hashes and inspected the inert package filesystem. Full inventory and package controls were verified separately. The normal administrator prompt is required for the personally requested laptop upgrade. No Pi or account changes were performed.

### Preview 6 installed laptop check

After local administrator authentication, all 230 installed package files matched the reviewed preview. Both existing Manager profiles and their recovery records were preserved. The actual application opened to Devices. A disposable fixture using the installed Fluent QML rejected an incomplete identity and saved and closed after confirmation. The fixture used synthetic device data at 720×600 with 150% scaling.

## Preview 7 Connect and save

Enter the Pi’s local address, optional Tailscale address and SSH username, then choose **Connect and save**. Manager reuses the independently verified identity of an existing matching device. For a new Pi, Manager asks for its independently confirmed SHA256 fingerprint, reads the selected endpoint’s Ed25519 key and matches it before sign-in. The native password prompt is temporary. Manager saves and selects the device after a verified SSH connection. An existing matching registration is reused. Discovery, SSH key sign-in, optional naming and manual offline registration remain under expandable controls. [Add device in Light](screenshots/preview-7/connect-light.png) · [Add device in Dark](screenshots/preview-7/connect-dark.png) · [Verify identity in Light](screenshots/preview-7/verify-light.png) · [Verify identity in Dark](screenshots/preview-7/verify-dark.png)

Validation covered 26 Qt Manager cases, six Fluent cases, 36 focused enrollment, routing and password cases, and four extracted-package Qt cases at 150% scaling. In a disposable real SSH fixture, the new flow read the host key, performed one password authentication, ran the fixed identity check and saved the verified device. The installed-package validator matched 230 files and 47 unchanged Pi payload files. Both public download components verified.

The independent review accepted the trust boundary and interaction, then cleared a reported saved-route concern after schema inspection and an extracted-package fixture. The fixture confirmed the existing device stayed registered once and used its saved Tailscale route. The laptop remains on Preview 6. Preview 7 local deployment and real-device testing of the revised enrollment await separate authorization. [Preview 7 release](https://github.com/rtariq2015/cloudstick-direct/releases/tag/v0.7.0-preview.7)

### Preview 7 installed laptop check

After local administrator authentication, all 230 files matched the published package and both saved Manager profiles and their recovery records were preserved. Manager opened to Add device with Connect and save visible. Four checks against the installed Qt code passed for independent identity verification, reuse of existing records, cancellation and the Tailscale picker. Those tests used disposable device data at 150% scaling.

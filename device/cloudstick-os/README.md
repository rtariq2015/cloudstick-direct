# CloudStick OS lab

The prototype runs two isolated Raspberry Pi OS Lite guests with separate writable disks. It is for laptop testing only. No flashable production image or remote administration surface is provided. It reuses the existing emulation lab and USB monitor. Do not use the serial console override, lab launcher or guest power-off arrangement on a physical Pi.

## On the test laptop

Open **CloudStick OS Lab** from Applications. Select Studio Pi or Workshop Pi. Starting a stopped guest can take a few minutes. Closing the page leaves the emulators running. Use **Shut down** on each device before shutting down the laptop. To test enrollment, shut down Workshop Pi, remove it from the dashboard, then choose **Add Pi**. This registers the second lab slot again and leaves its disk intact.

## Boundaries

- The virtual Pi boots the console in station.py through a serial-getty drop-in as the unprivileged pi user. It does not launch a desktop. A per-disk random identifier survives a clean restart. The console sends a small report every five seconds. The only accepted control is poweroff through the disposable lab image's existing guest-only permission.
- The private host relay reads the emulator's serial output. The hub keeps labels in a local registry and uses a fixed allowlist of two slots. It listens on the laptop loopback interface and has no arbitrary address, SSH command, cloud or device discovery input. Opening the launcher gives the current browser session access to the lab. Do not forward it or share the launch URL.
- Disk and memory reflect guest OS measurements. USB and internet availability cannot be established in these guests. No backup or remote-access service is configured. A missing report cannot establish a healthy device.
- The local lab runtime includes private launch configuration, QEMU, a read-only template and separate overlays. Keep image files, reports, local browser access keys and machine identifiers out of source control.
- Tests use temporary state via python3 -B -m unittest test_hub in this directory. Integration checks used two running guests and an intercepted unauthorized request test on loopback.

## Proposed physical design

Keep administration separate from public file downloads. A new Pi should show a time-limited pairing request on the directly connected monitor. Verify the intended device on both ends, use established authenticated transport, and authorize each device independently. Renaming must not change identity. Revoking access must leave the device's files intact. Start with read-only status. Require explicit selection and confirmation before any control action. Never copy a shared device identity or account credentials into an SD image.

For first boot, provide a local Wi-Fi picker and browser for captive portals on the Pi's own display. Validate RAM use and real portal compatibility before picking the browser. Manage the USB input and drive roles separately. Keep the device usable without internet and preserve all eject and storage checks.

## Per-device service readings

The station samples the file website, Guardian timer, USB monitor, Filen and Tailscale services in one bounded systemctl call. A missing reading is unknown. Older lab guests without service fields remain usable. Filen stays unverified until a separate file comparison. A running service alone cannot verify a backup or prove that a drive is safely ejected. The dashboard clears readings when a report expires. Run python3 -B -m unittest test_hub here to check the registry, expired reports and partial service results.

## Shared status in Manager and the private dashboard

Both clients use [the schema 1 projection](../../installer/manager/cloudstick_status.py). For a lab guest, place that file alongside station.py, readings.py and status_report.py in the trusted station directory. The source checkout resolves the same module directly. Older guests continue to show their available services. New fields without evidence remain unknown.

Manager collects website responses and checks the read-only FAT mount with findmnt during an explicit check. The station reads the kernel mount table without polling the website. Each field carries a source and a reason when no value is available. A missing or changing boot identity invalidates the collection. Boot IDs stay on the guest. The Pi clock can drift offline, so the dashboard expires online readings 20 seconds after local receipt. Manager displays a dated snapshot until another check or device change.

The USB event is the last reported transition from an active monitor. It cannot establish safe removal or authorize a restart. Filen service state cannot establish that files were uploaded. The support export and public file website receive no new fields. Run `python3 -B -m unittest test_status_report test_hub` from this directory.


## CloudStick Home desktop companion

Build the ARM64 desktop candidate locally with `python3 -IB firstboot/build_desktop.py /new/output/cloudstick-first-setup_0.7.0~rc25_arm64.deb`. It uses GTK 3 and librsvg from the browser kit, the same read-only service and mount readers as the lab, and the existing NetSurf wizard. The packaged Home launcher never imports the lab console or its power controls.

The XDG autostart entry runs at graphical login for the prepared pi account with DISPLAY. It shows the CloudStick splash, then opens unfinished setup or Home. Closing the wizard keeps its progress. Choose **Pi desktop** to exit and **CloudStick Home** in Applications to return. The Wi-Fi sign-in action opens the guest network landing page. It cannot confirm internet access. File service status cannot confirm uploads.

A laboratory Xvfb launch can check the installed command and screenshots. It does not validate the physical desktop compositor, early boot graphics, a captive portal or the real display. Keep the standalone companion separate from the complete Preview 24 kit.

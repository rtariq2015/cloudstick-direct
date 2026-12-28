# CloudStick website candidate

Build with `python3 -B device/website/build.py /path/to/new/server.py` from the development checkout. The output is a self-contained candidate based on the checksum-pinned website and the installer’s recovery wording. Existing website credentials, origin configuration, HTTP guards and provisioning remain separate. Do not replace a configured server with this template. The installer still selects the previously admitted payload.

For a regression run from tests, set HTTP_INPUT_SOURCE to the absolute generated server path and run `python3 -B -m unittest test_http_input_deadlines test_http_cooperative_deadline`. Use a disposable ARM guest with the original service, Guardian dependencies and synthetic read-only FAT volume for the integration test. Check the 401 challenge on port 8091. Use the local 8092 endpoint inside the guest to check listing, search, file download, USB absence, HTTP 503, recovery on remount and service stability.

Run browser_check.py with the project's Playwright environment and a directory of synthetic guest responses. Supply files.html (root listing of five items including Notes.txt and folders Empty and Projects), search.json (search for Plan), empty.html, folder.html (Projects containing Plan & review.txt) and offline.html (missing mount). All browser traffic is intercepted. The screenshots contain test names only. This test does not log in or contact a public website.

## Future setup on a monitor

The preferred first boot uses a monitor directly connected to the Pi via mini HDMI. Provide a local Wi-Fi picker and a real browser on the Pi for any captive portal. Keep this out of the public file service. Use an input device through a hub while the USB drive is not exported, or previously paired Bluetooth input. Do not change USB roles while a host has the drive mounted. Verify internet access on the Pi before starting online setup. Preserve an offline option and a way to reopen sign-in when authorization expires. Test browser compatibility and memory on real hardware before selecting the graphical environment. This is a design requirement only.

## Overview and device dashboard

Overview uses the existing health and storage endpoints. Device readings, local recovery inventory and a Filen file comparison provide different evidence. The website cannot verify a remote file. Only Manager performs that check. An unavailable inventory must clear the previous count. Opening USB & Storage refreshes its audit. The Overview shortcuts use existing page navigation and preserve keyboard focus.

For browser_check.py include health.json and storage.json from the same synthetic guest as the HTML, from the health and storage-manager actions respectively. Use only synthetic data. The test exercises navigation, stale readings after a failed refresh, recovery, theme and density changes, plus file controls. Captures are replayed offline and do not prove real network connectivity.

The private two-device dashboard lives in device/cloudstick-os. Never expose that dashboard or its device controls through the file service. An isolated lab may install the generated website over a disposable unconfigured template after saving the previous version. A configured device requires a separate origin-preserving upgrade.

Preview 23 qualification uses a separate fresh-core build derived from the verified baseline. Its manifest includes the generated website. The original Manager upgrade template remains unchanged. Preview 23 waits for a pending storage audit before starting the Overview health deadline. Storage inventory runs on request. Browser coverage includes a delayed audit followed by immediate navigation to Overview.

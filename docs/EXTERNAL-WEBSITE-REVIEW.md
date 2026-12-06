# External website observation and review

Updated: **2026-12-06T01:22:31Z (UTC)**. Milestone 0 remains provisional. Source/report
head before this report: `cdc5ba59e6db5750bec0b9165d9f9abfcffda3f0`.
Owner-authorized bounded observation used the existing signed-in Orca browser;
the owner entered credentials. No credentials, private endpoint, file listing,
stored-file contents, raw logs or browser session state are distributed here.

## Supported communication approach

Use the existing website in Orca for coordinator observation, then publish selected
safe evidence through the existing GitHub Markdown/JSON reports. An owner-authorized
ChatGPT conversation can read that packet and provide advice. Its browser/session
does **not** inherit the website login from Orca. No AI is integrated into the
application, no diagnostic engine is replaced, and no messaging service, API,
database, background collector or subscription is added.

Direct interactive access from another ChatGPT session depends on its available
browser and separate owner-controlled sign-in; it was **not** verified in this
assessment. Existing shared website authentication is not a restricted observer
role. It exposes file access, and authenticated bulk-download POST remains allowed.
Remote maintenance POST is rejected by the existing public handler; the local
listener must not be exposed as a bypass. Safe observation is a coordinator policy,
not a new server-enforced permission tier.

OpenAI describes browser availability/sign-in and screenshot interpretation in its
[cloud browser guide](https://help.openai.com/en/articles/20001280-using-cloud-browser-in-chatgpt)
and [image-input guide](https://help.openai.com/en/articles/8400551-chatgpt-image-inputs-faq).
Those general capabilities do not prove this device was inspected by ChatGPT.

## Observed coverage and limits

| Area | Direct observation | Limit |
|---|---|---|
| Authentication/availability | Owner signed in; existing CloudStick Direct tab loaded. Separate unauthenticated HTTPS request returned 401 with valid TLS | No credentials read/exported; no authentication attack or session-isolation test |
| Overview | Resource cards rendered; 1535×711 desktop layout had no horizontal overflow | One health fetch; displayed values, not independently calibrated sensors |
| Navigation | Overview, Network, Remote Access, Guardian, Clock, USB & Storage, Diagnostics, Maintenance, Logs & Support and Settings opened | Source checked before navigation; no maintenance/unlock/settings actions executed |
| Files | Existing interface and controls present at entry | No stored file opened, folder traversed, selection/download performed or file-list screenshot published; full file usability remains unverified |
| Storage Manager | One read-only status request completed, capacity options and backup inventory displayed; Apply Storage Changes disabled | Image metadata/status only; no image contents, resizing, backup creation or restore |
| Diagnostics | Existing suite run once; **17/17 checks reported passing** at 01:22:31Z | Operational diagnostics, not 17 new automated tests or hardware qualification. Wi-Fi profile text excluded |
| Maintenance/support | Locked-access presentation and support instructions viewed | No unlock, service restart, Guardian run, clock correction, repair, report generation or log download |
| Mobile | USB & Storage at 390×844 had no horizontal overflow; menu opened and aria-expanded changed to true | Local viewport emulation only, not physical-phone/browser coverage; desktop viewport restored |
| Errors/performance | Initial embedded-browser blank page preceded successful owner sign-in | Cause not proven; no induced failures, reload loop, load test or performance benchmark |

Measurements are snapshots, not ongoing health. Overview displayed approximately
186/415 MiB available/total RAM, 159 MiB swap used, 39.7 °C and -56 dBm signal during
the 01:20Z observation. Storage displayed **16 GiB** virtual capacity and **30.76 GiB**
available SD space at 01:21:34Z. The mounted filesystem reported 15.97 GiB usable
total and 15.95 GiB available; filesystem capacity and backing-image capacity are
different quantities, so this alone is not a defect.

Published backup inventory displayed zero compressed backups, zero catalog entries,
zero invalid entries and 0.00 MiB archive storage. Its displayed inventory time was
December 5, 8:17:33 PM in the browser's local format. This is a published snapshot,
not a fresh independent scan or proof that backups/restore work. The interface
explicitly says checksum verification is separate, backup creation needs physical
console access, and restoration is disabled.

The diagnostic display reported active gadget/UI/refresh timer/Tailscale/network
manager/SSH/Guardian timer/clock timer, a USB refresh nine seconds earlier, Internet
HTTP 204, NTP synchronization and automatic recovery enabled. Local website was
HTTP 200; the public probe was expected HTTP 401, 207 ms, checked 29 seconds earlier.
These are UI-reported checks, not authenticated download, failover, captive-portal,
filesystem consistency or physical recovery qualification.

## Privacy-reviewed visual evidence

These are actual viewport screenshots of safe pages, inspected before publication.
They contain aggregate metrics and controls, not private files/endpoints or login
state. Storage views are scrolled viewport captures, not complete page captures.
No synthetic screenshot is represented as a production observation.

![Desktop Overview](website-review/overview-desktop.png)

![Desktop Storage Manager](website-review/storage-desktop.png)

![Mobile Storage Manager](website-review/storage-mobile.png)

## Findings and bounded improvement plan — proposals, not implementation

| ID / priority | Evidence and interpretation | Recommended bounded change |
|---|---|---|
| W1 / medium | Public Guardian/Clock/Storage views show enabled action buttons such as Run Guardian now and Restart refresh, while the existing public POST handler rejects maintenance. No action was clicked | Explain remote restrictions and separate observation controls from privileged actions; verify current handler behavior in isolated tests before any UI correction |
| W2 / medium | Overview resource cards do not display a sample timestamp. Storage's backup panel does display an inventory timestamp and integrity disclaimer | Add an explicit observed-at/stale/unknown presentation using existing responses; do not imply continuous healthy status or add polling |
| W3 / low | Storage Manager is initially empty until Refresh storage status is clicked | Show an initial not-yet-loaded message and clear one-shot load action; no automatic repeated collection |
| W4 / low | Source `runChecks` always requests the complete diagnostics endpoint, then filters results for component pages | Explain full-suite scope/cost of component Run checks; do not claim it is a cheap single-component test |
| W5 / medium | Overview says USB access: Read-only. Host USB writes remain supported; only the website view is read-only | Label it Read-only browser access, and retain the concurrent-write consistency warning |
| W6 / low | UI says 8.2; source has other component versions and no verified installed Git SHA | Identify UI/component label honestly; propose a reproducible installed-version stamp only in separately approved development |
| W7 / medium | Remote Access help tells a remote user to use a loopback local website if the tunnel is down | Explain that loopback belongs to the device/local administrative context; it does not lead a remote user's browser to the Pi. Do not expose the local listener |

The screenshots support a consistent dark theme, clear grouped navigation and usable
metric cards at the tested sizes. No full accessibility, contrast, keyboard, file
interaction or performance audit was completed; no missing feature is inferred
merely because it was not exercised.

Prioritize existing data-integrity, backup/recovery and source-access blockers above
cosmetic changes. This report does not reproduce or resolve earlier code findings,
reset attempts, approve fixes, qualify hardware or complete Milestone 0.

## Advisory comparison and next action

One sanitized status packet was sent to the owner's selected ChatGPT conversation.
It reported reading the public PR/status/known-issues/review documents, agreed with
the provisional status, and recommended bounded safe-page observation, sanitized
screenshots, explicit evidence classes and no new infrastructure. That advice is
consistent with this assessment. Its document-retrieval claim is advisory evidence;
it did not authenticate to or inspect the live website.

Next: obtain a bounded advisory response to this visual packet, compare it with the
source and existing findings, and request the owner's specified supplemental
Pullfrog analysis of this report/plan on PR #2. Record exact reviewed SHA and actual
result; run success is not approval. No automatic implementation, merge or live
change follows. Existing six protected-source gaps remain a separate blocker.

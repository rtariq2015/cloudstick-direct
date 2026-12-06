# External website observation and review

## Later source-access update — 2026-12-06T01:54:58Z

Approved R1 recovered the six protected files, all equal to original exports and
the public candidate. All 49 inventoried hashes are confirmed across two dated
collections. Source-recovery steps in the earlier ChatGPT/Pullfrog plan are complete
within that inventory. Earlier advice and screenshots retain their actual times;
no website change or new physical qualification occurred. See
[current provenance](DEPLOYED-BASELINE.md). The remainder is the earlier website/
advisory record, not a new live review.

Updated: **2026-12-06T01:33:49Z (UTC)**. Diagnostics observation: **2026-12-06T01:22:31.550Z**. Milestone 0 remains provisional. Source/report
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

The follow-up visual exchange is now complete. Three screenshots were attached
directly to the owner's selected conversation, and its response explicitly
discussed them and the exact `b1bafa4` report. It agreed with W1–W7, recommended
retaining the design and architecture, and distinguished screenshot evidence from
reported source behavior. Its visible model selector said 6.2 Medium; the actual
runtime was not independently pinned. This is owner-requested external advice,
not a fixed-launcher full-code review or deployment acceptance.

The requested supplemental Pullfrog review targets exact report head
`b1bafa4692921709c432db112ce1423975c412c2`, via
[review request](https://github.com/rtariq2015/cloudstick-direct/pull/2#issuecomment-7449205961)
and [Actions run](https://github.com/rtariq2015/cloudstick-direct/actions/runs/47593273571).
Its [COMMENTED review](https://github.com/rtariq2015/cloudstick-direct/pull/2#pullrequestreview-6207467418),
submitted at **2026-12-06T01:32:23Z**, found **no blocking reporting issues** and one
nonblocking correction: report preparation time had been labeled with the diagnostics
observation time. This factual label is corrected in the final report; individual
observation times remain unchanged. Scope was report/plan accuracy and relevant
source references, not another full-baseline audit or automatic fixes. Existing
six-source gaps, unresolved full-code findings and exhausted budgets remain.

Pullfrog explicitly could **not visually inspect the PNGs** on its configured
model. Coordinator visual inspection and ChatGPT's attached-image response provide
the visual evidence; Pullfrog checked text/source and image properties. Its runtime
self-report was `deepseek/deepseek-pro`, effort 0.5, with `deepseek-v4-pro` in the
integration footer; those labels are not independently pinned runtime evidence.
The requested mobile viewport was390×844; the PNG is390×843, a capture rounding
difference, not evidence of a layout defect.

One source paraphrase in the Pullfrog review needs qualification: the public
handler does **not** permit maintenance merely when Origin and repair headers
match. `ProtectedPublicHandler.do_POST` authenticates, allows only
`/api/bulk-download`, and rejects other POST paths with403 before the local-control
handler can process maintenance. The review's origin/header description conflates
that public restriction with checks in the inherited local-control handler.
No runtime maintenance request was made to test or bypass either boundary.

The final report/comparison is a later factual update; the review is bound to
`b1bafa4`, not blanket approval of a later head. No further review/fix run is
triggered solely to refresh this status. Prior CodeRabbit findings remain bound to
`a4ff665`; this supplemental review does not dismiss them or authorize merge.
The Actions run completed successfully in4m6s, but its separate
**`pullfrog-approval` check concluded FAILURE** on `b1bafa4`. No-blocking-issues
wording in the advisory is not an approved check, and this later factual correction
does not retroactively turn the old check green.

## Coordinator comparison and proposed next-step plan

1. **Keep source recovery and data integrity first.** Prepare a precise protected-file
   acquisition proposal without executing it. Existing download/FAT/backup/recovery
   findings need separately approved focused work and relevant isolated regressions;
   visual polish cannot resolve them or justify baseline acceptance.
2. **One small essential UI proposal:** combine W1/W7 remote restrictions and local-context
   help, W5 browser-only read access wording, and W2/W3 explicit sample/not-loaded/
   stale/unknown states. Acceptance: preserve server restrictions and host writes;
   failed/stale data cannot masquerade as current; no maintenance execution,
   continuous polling, added service or UI redesign.
3. **Explain existing work accurately:** W4 component checks request the full suite;
   W6 labels identify a UI/component version, not a verified release SHA. Acceptance:
   truthful labels and diagnostic cost, no fabricated version or extra requests.
4. **Defer optional Overview expansion.** ChatGPT suggested reusing empty space for
   existing status summaries, but identified it as optional. No defect is established
   by unused space; do not add duplicate fetches, a replacement diagnostic engine or
   scope merely to fill the screen.
5. **Preserve conservative safety wording.** ChatGPT suggested changing Attached or
   unverified to Attachment not confirmed. Source returns false for both attached
   and not-proven-detached states. Retain that distinction: any wording must make
   clear that the host is **not confirmed detached**; it must never imply safe
   exclusive storage access. Zero published backups is inventory, not protection.

These are proposed acceptance criteria, not implementation or live approval.
Source-gaps, existing code findings, owner merge review and separate hardware
qualification remain outstanding. Stop after recording the supplemental review and
one combined plan; do not start another comprehensive audit or automatic fix loop.

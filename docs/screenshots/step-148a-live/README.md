# Actual Step 148A-Live screenshots

These are actual renders of the existing Tk application with real, validated Pi responses through the registered private route. They are not synthetic fixtures or AI-generated concepts. Measurement request: **2026-12-10 01:53:02–01:53:04 UTC**; captures: **01:53:05–01:53:06 UTC**. Each render is 1440 × 1000, captured in an authenticated private Xvfb display using existing packages.

Addresses, SSH username, host key and fingerprint were replaced in presentation fields only. The actual registry and routes remain intact; metric/service values and timestamps were not changed. The Devices image is intentionally scrolled to show the controls/result, and Services is the lower part of Overview.

| Light | Dark |
|---|---|
| ![Actual Light Overview](light-overview.png) | ![Actual Dark Overview](dark-overview.png) |
| ![Actual Light unit states](light-services.png) | ![Actual Dark unit states](dark-services.png) |
| ![Actual Light Devices result](light-devices.png) | ![Actual Dark Devices result](dark-devices.png) |

**Limits:** These are dated snapshots, not a current or continuous connection indication. Root filesystem storage is distinct from virtual USB capacity. All eight raw unit states were active; the generic Running label includes waiting timers, a listening socket and an exited oneshot. No application-level website/backup/scanner test was performed. Private Tailscale worked; direct LAN transport was unavailable. [Full qualification, measurements, comparisons and image hashes](../../MANAGER-LIVE-QUALIFICATION.json).

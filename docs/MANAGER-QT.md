# Qt Manager

The Manager normally opens the production PySide6 / Qt Quick frontend. Run from
this checkout using the already approved Python environment containing
PySide6-Essentials 6.12.1 and shiboken6 6.12.1:

```sh
"$QT_PYTHON" -B tools/launch_manager.py
```

`QT_PYTHON` must name that existing Python executable; it is not a launcher
installed by this change. No packages are downloaded or installed automatically.
Run as the ordinary laptop user with a graphical session. The Qt runtime must
provide QtQuick, QtQuick.Controls, QtQuick.Layouts and the appropriate existing
platform plugin/display libraries. Qt Quick uses the Basic controls style.

This explicit launcher uses only the already-registered user-manager SSH agent,
checks readiness in the new Manager environment, and supplies that same reference
to the child. A stale inherited socket cannot override the registered choice.
Invalid, missing, ambiguous, empty or changed agent context stops before GUI
startup with a local error. It never searches for an agent, creates or unlocks
keys, changes registration, or connects to a device. See
[the launch-context evidence](MANAGER-AGENT-LAUNCH.json).

The original direct entrypoint remains available for offline inspection and
password-only use when an SSH agent is unavailable:

```sh
"$QT_PYTHON" -B installer/manager/dashboard.py
```

Direct launch retains the original inherited-context checks; it does not silently
adopt another agent. The new launcher does not update already-running processes
or install a desktop shortcut, service, hook or global environment setting.

An explicit compatibility fallback keeps the original Tk Manager:

```sh
python3 -B installer/manager/dashboard.py --legacy-tk
```

Missing Qt returns exit 2 with instructions before creating the registry. It does
not silently launch Tk. Root is rejected before registry creation. The existing
Tk modules remain present for compatibility and for the password helper; Python
must retain its existing Tk support. No desktop file or global launcher changes.

## Existing functionality

Overview and Devices share device, route and session-only authentication choices.
Reload rereads only local registration. Refresh status, connection and compatibility
checks each require an explicit click, exactly one selected device and the one
shared job slot. Ctrl/Shift or keyboard selects Devices rows; several selected
rows disable checks and never fan out requests. Changing device, route or auth
invalidates pending results. Cancel discards the pending result; password
cancellation stops its owned SSH/helper group. Key-mode work finishes within the
existing backend bounds before the shared slot becomes available again.

Enrollment has three stages: connection details, independent identity verification,
and review/save. Explicit local discovery offers untrusted candidates for opt-in
copying; it never verifies their identities. The public Ed25519 host key, separately
confirmed SHA256 fingerprint and acknowledgment remain mandatory. Preview derives
a fingerprint locally and does not fill the independent value. Save is offline.
If optional private-route saving fails after registration, the result says so;
retry Save private address separately. Saving an address does not configure or
connect Tailscale. Connection and compatibility results retain manager receipts,
route and the existing bounded assessment fields. Installation remains unavailable.

Password entry continues through the **unchanged external, themed masked ASKPASS
helper**, not QML. No password value enters the Qt bridge, QML, arguments,
environment, files or logs. Password mode requires the existing authenticated local
X11/Xwayland display and Tk support, even if the main Qt window uses another Qt
platform. It never configures server authentication or unlocks an SSH agent. The
existing one-prompt-per-route / maximum-two-route and timeout limits remain.

Metrics are last-read backend values, never live health: CPU percent, RAM and root
filesystem usage, sensor Celsius, boot target, uptime seconds, and eight managed
units using the existing service presentation. Manager receipt time is distinct
from device measurement time. Unknowns remain unavailable. Root disk is not virtual
USB capacity; virtual USB capacity and history remain unavailable. No synthetic
values or demo switch exists in normal runtime.

Settings persists Light, Dark or Follow system through the existing Appearance
backend. System appearance resolves on startup, explicit selection/resolve and
window focus, with no theme polling. Theme changes retain valid readings and
selection/route/auth. Main, Devices, enrollment and results use Qt; the ten sidebar
pages remain, with unsupported actions clearly disabled. Minimum size is 720×600.

## Offline functional validation

Use a disposable private HOME and XDG_RUNTIME_DIR (both mode 0700), and the approved
Qt Python. Tests use actual QGuiApplication/QML/QTest with software rendering;
process/network calls are intercepted, registry data and host keys are synthetic.
For example, after setting those disposable directory variables:

```sh
env -i PATH=/usr/bin:/bin HOME="$TEST_HOME" XDG_RUNTIME_DIR="$TEST_RUNTIME" \
  QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QSG_RHI_BACKEND=software \
  PYTHONDONTWRITEBYTECODE=1 "$QT_PYTHON" -B -m unittest discover \
  -s installer/manager -p 'test_qt_manager*.py' -v
```

These tests establish local frontend behavior only. The coordinator separately
owns canonical legacy regressions, actual final screenshots and independent
code/security/visual review. No live device acceptance is implied.

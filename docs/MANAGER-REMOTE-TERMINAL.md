# Remote terminal

The Terminal page is an interactive SSH account shell, separate from the
read-only dashboard. Commands you type have the registered account's permissions.
Connecting sends no application-supplied remote command, enables no forwarding,
and does not automatically elevate privileges or reconnect.

## Open a session

1. Open **Terminal** and select an already registered device.
2. Select **local** or **tailscale** explicitly. The terminal does not try another
   address if the chosen route fails.
3. Choose **SSH key** or **Password (ask when connecting)**, then **Connect**.

Key mode uses the existing available SSH agent; the Manager does not create,
unlock or add keys. Password mode opens the existing separate masked sign-in
helper, identifying the frozen device. The password goes directly to OpenSSH and
is not stored in the registry, Qt page, browser renderer, command arguments or
terminal transcript. Password prompting requires an authenticated local
X11/Xwayland display. Never paste a login password into the terminal workspace.

Only independently enrolled host identities are accepted. An unknown or changed
host key is rejected; retrying does not grant trust. Register or verify identity
through the existing Devices workflow before connecting.

## Controls

- **Disconnect** closes the owned SSH session. **Reconnect** starts a fresh
  connection only after cleanup and an explicit click.
- Separate tabs retain their own device, route and authentication selection.
  Changing the dashboard selection does not retarget a terminal.
- **Copy** / **Ctrl+Shift+C** copies selected text. **Paste** / **Ctrl+Shift+V**
  uses the native clipboard; multiline or control-containing text requires
  confirmation. **Ctrl+C** remains the terminal interrupt key.
- Use scrollback, **Clear scrollback**, and the on-screen Esc/Tab/arrow/interrupt
  controls when accessing the laptop remotely. Resizing updates the remote PTY.

The terminal renderer uses local, pinned xterm.js assets inside sandboxed Qt
WebEngine. It exposes no public HTTP/WebSocket administration service, loads no
CDN assets, and blocks remote clipboard escapes and automatic link opening.

## Status and limits

The native status reflects the owned SSH process lifecycle. Authentication is
shown as **unconfirmed** because the application does not treat terminal text or
server banners as proof of successful sign-in. OpenSSH still performs actual
authentication and strict enrolled host-key verification. Its messages appear in
the terminal; a process exit is reported without guessing the failure category.

Up to four session tabs are supported. Because there is no separate confirmed
authentication signal, only one password-authenticated session is allowed at a
time; finish it before opening another password session or dashboard password
check. Key sessions can remain separate. This conservative limitation is explicit.

Scrollback is limited to 5,000 lines. Per-session transport output is bounded to
1 MiB with consumption acknowledgements and backpressure; pending input is
bounded to 64 KiB. No terminal transcript is persisted by the Manager. Commands
or applications on the remote host may have their own history/logging behavior.

Disconnecting cleans up the Manager's owned local SSH/helper processes; it cannot
promise to terminate remote jobs that a user deliberately detached. Unverifiable
local cleanup is reported and prevents reuse, rather than claiming success.

The existing isolated Manager runtime needs the separately approved pinned Qt
Addons/WebEngine packages. The application never installs dependencies itself.
See [implementation and qualification evidence](MANAGER-REMOTE-TERMINAL.json).
Actual Pi qualification is a [separate unexecuted proposal](MANAGER-TERMINAL-LIVE-PROPOSAL.md).

## Launch

On the configured development laptop:

```sh
cd ~/orca/workspaces/cloudstick-direct/unified-installer
/home/home/orca/projects/cloudstick-direct-coordination/qt-ui-comparison-20261210/runtime/bin/python -B tools/launch_manager.py
```

Development and tests use disposable synthetic devices. Opening the Manager does
not automatically connect to a registered device.

The launcher explicitly selects the validated saved desktop agent, checks
readiness in the same child environment and stops if that registration is not
ready or changes during startup. It does not repair or switch agents automatically.
This prevents an old inherited socket from overriding the saved choice on a new
launch. Existing open windows are unaffected. For offline/password-only use
without a ready agent, the original `installer/manager/dashboard.py` entrypoint
remains available with its unchanged authentication behavior.

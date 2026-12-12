# Approved Manager launch-context correction

The owner approved this proposal after commit27ca3d9. The scoped wrapper is implemented and locally tested; final independent review/publication is recorded in [the implementation evidence](MANAGER-AGENT-LAUNCH.json).

Launch with the existing Qt Python:

```sh
"$QT_PYTHON" -B tools/launch_manager.py
```

The wrapper explicitly selects only the existing validated user-manager SSH agent, checks readiness in the same child environment, revalidates the saved registration/socket identity and execs the fixed Manager entrypoint. It refuses unavailable/ambiguous/empty/changed context without looking for another agent. The original resolver remains fail-closed on invalid inherited context; no SSH trust/key checks change.

No agent creation/unlock, private-key loading, configuration update, installed shortcut, daemon or automatic target connection is added. The correction applies to new launches through this wrapper, not existing process environments. No reboot/login persistence or actual current-desktop launch is claimed. Direct `installer/manager/dashboard.py` remains available for offline/password-only use without requiring a ready saved agent.

The earlier recovery and actual Pi qualification remain dated evidence in [the live report](MANAGER-TERMINAL-LIVE-QUALIFICATION.json). No new Pi connection occurs in this implementation task.

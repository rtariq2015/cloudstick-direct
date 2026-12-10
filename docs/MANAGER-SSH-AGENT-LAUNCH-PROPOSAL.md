# Proposed Manager launch-context correction

**Not implemented. Separate owner approval is required.**

The current resolver deliberately rejects an invalid explicit `SSH_AUTH_SOCK`. A long-running application can retain a dead socket even after the saved user-manager setting has been corrected. This run verified that distinction; it did not identify which process originally wrote the differing saved value.

Proposed scope: add a narrowly scoped Manager launch wrapper or update its existing desktop launch entry. Before spawning a new Manager child, obtain only the already-registered user-manager agent through the existing validated resolver, check readiness in that identical child environment, and supply that verified reference explicitly. Preserve the existing single saved reference, socket ownership/private-parent checks and independently verified key/host trust. No socket discovery, alternate-agent search, new agent, private-key loading, unlock, fallback authentication or automatic SSH connection. Invalid/ambiguous/not-ready registration stops with a clear local message.

This would change the Manager launch path, so the current recovery approval does not implement it. Prepare/review the exact launcher delta before owner approval; test using disposable local sockets and synthetic contexts, including stale inherited versus valid registered context and both invalid cases. Keep the existing runtime resolver's fail-closed behavior unchanged. Desktop launch coverage and future login/reboot behavior would need explicit verification; do not promise permanent persistence from a session-scoped setting.

The present live qualification instead used an explicit owner-approved child context and succeeded. No restart of Orca, desktop agent or service was needed.

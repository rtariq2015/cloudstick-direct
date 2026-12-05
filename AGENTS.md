# CloudStick Direct working rules

Milestone 0 recovers existing source; it does not authorize a rebuild or deployment.
Read HANDOFF.md and docs/BASELINE.md before work. Preserve existing exports privately.
Use synthetic fixtures, isolated local directories and existing tools. Never import
data archives, images, credentials, private endpoints or raw device logs. Do not
install dependencies or change global configuration without approval.

No Pi changes, live tests, service/network/Funnel/auth changes, image replacement,
scanner connection, force push, merge or release are authorized by this baseline.
Independent review precedes publication. The coordinator owns authorization and
the persistent maximum two attempts; workers do not reset counters or nest agents.
Preserve the existing Pullfrog workflow; do not trigger its optional integration.
Keep caches, .trail, graft and private evidence out of commits.

Local tests: docs/TESTING.md. Root-only tests remain skipped; do not use sudo to
make a test pass. A simulated pass never establishes hardware acceptance.

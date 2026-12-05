# Deployment gate and operations

No deployment is authorized by Milestone 0. Preserve the existing working system,
image identity, trusted SSH identity, credentials, saved network profiles and
rollback resources. Independent review and source reconciliation precede any
separately approved rollout. A PR/local test pass is not hardware acceptance.

For an approved operational investigation, start with source hashes and narrowly
scoped service metadata. Stop on permission or identity failures; do not repin keys,
use sudo or restart services to obtain evidence. Never retrieve actual USB files,
images, backups, credentials or raw private logs for routine diagnostics.

Normal user flow is browse/download after the host finishes saving. Use Safe Eject
and approved exclusive acquisition for consistent backup. Refresh availability may
be transient: GET retries for two seconds; bulk export can immediately fail and
must be retried by the user. A successful download does not prove concurrent-write
consistency. Local control is distinct from remotely exposed browsing.

Troubleshoot by layer: USB/readonly-view availability, local listener health,
authentication challenge, Tailscale agent, Funnel configuration, then public probe
freshness. A stale probe from another boot must not be trusted. A 401 is expected
without credentials; it does not verify file access. Timer inactivity between runs
can be normal for oneshot services. Do not treat every inactive service as failure.

Any live service, USB, network, cloud destination, authorization, image, scanner
or deployment change needs its own exact explicit owner approval and recovery plan.

# Verified development readiness

This draft consolidates previously reviewed development-computer configuration and
sanitized project evidence. It changes no application payload, Pi file, service,
Tailscale setting, key, credential or USB storage.

| Area | Verified result | Limits |
| --- | --- | --- |
| ShellCheck0.12.0 / Bats-core1.14.0 | Scoped configuration independently accepted; Bats9, tooling11 and fresh-process evidence retained | Current bindings reuse retained local prefixes; fresh clones need explicit reviewed setup/bindings, no implicit installation |
| Existing five development tools | Preserved accepted versions/guards | Previous scanner findings are not automatically confirmed defects |
| Device baseline | 43hashes:38GitHub matches,5known original/deployed variants;12selected units nonfailed | Dated snapshot;6protected paths,28regular/6directory opaque entries unclassified; not full inventory or hardware acceptance |
| SSH existing-agent recovery | Nine offline tests, fresh worker/minimal process, one passwordless true probe and realOrca-restart local recovery passed | No newpostrestartSSH test or reboot/lockedkeyring/offline guarantee; every operation still needs authorization |
| Trail | Development structural build/freshness/retrieval/consistency passed | No private or deployed-source contents indexed, no paid prose or savings claim |
| Fleet1.5.1 | Existing capabilities assessed | Required restricted standalone Pi integration unsupported; settings unchanged |
| Decision Gate0.1.0 | Exact binding/receipt policy reviewed | Idle-turn click-to-resume E2E did not pass; livewait or one mobilechat approval fallback, no background-wake guarantee |
| Gitleaks | Retained privately but inactive, removed from active roadmap | Unaccepted integration not shipped; no secret-gate/full security-coverage claim |

The selected source files retain hashes from their previously reviewed component
trees. This consolidation adds no new application fixes or tooling investigation.
Reuse compatible successful checks; reporting edits do not justify full-suite reruns.
The private authorization ledger and operation receipts prove owner decisions; they
are not published. Public [device JSON](DEVICE-BASELINE.json), [device summary](PHYSICAL-DEVICE-INTELLIGENCE.md),
[SSH readiness](SSH-READINESS.md), [approval limits](DECISION-GATE.md),
[tools](DEVELOPMENT-TOOLS.md) and [status](PROJECT-STATUS.md) describe the evidence.

No merge, production deployment or release is authorized. The next proposal is the
existing installer for a spare SD card, with owner-supplied credentials/Tailscale
login, actual installer idempotency/failure/rollback tests and independent review.
Historical completed recovery labs remain dated evidence; they are not restarted.

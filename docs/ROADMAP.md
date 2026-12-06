# Focus and roadmap

Current update 2026-12-06T18:36:26.698340Z: both audit source fixes merged in PR #3. Installation is blocked by local launcher cleanup; resolve gate gate_7fa76e73132c before any live execution. The previous draft/acceptance focus below is historical. Future installer direction remains proposed, not approved implementation.

Updated 2026-12-06T18:12:13.246724Z. This is the current priority list; old candidate proposals are not new tasks.

## Completed

Accepted main/source baseline; original 13 Pi-source + 1 installer fixes; partial input/download guards; normalPDF/ZIP checks; historical disposable reconstruction/rollback/systemd/timer/rehearsal and one-time expansion; current135 passed / 1 skipped local refresh and49 payload review.

## Focus now

1. A-02 ZIP partial-header boundary: accepted source in draft PR #3; no merge or Pi installation.
2. A-01 coordinator/provisioner redirects: source correction independently accepted in the same draft PR #3; no merge or Pi installation.
3. Select a capability/qualification gap only for an operation the owner needs. Check version/evidence first; no blanket repeat of historical labs.

## Future installer proposal

The owner wants another compatible Pi to be reproducibly set up without repeating manual work. Reuse and complete the existing fresh installer, guiding application/services, USB gadget/storage, website authentication and the new owner's own Tailscale authorization. Use the website/Control Center as the coherent interface where practical; services may remain separate. First establish a stable version, then separately scope installer completion and testing on a spare Pi, followed by additional features. This records future direction, not execution, hardware, deployment or architecture-change approval. Private credentials/configuration and files must not enter a distributable package.

## Limits and deferred work

Connected/writable USB remains required, with residual consistency risk. Full-request HTTP attempts 2/2 stay exhausted. Historical labs are completed work, not an automatic test queue. New application/Pi/hardware operations require applicable bounded owner scope.

Specific gaps include current Backup V1/reconstruction/activation integration, fresh commissioning, desktop helpers, full failover/captive portal and power-loss behavior. A roadmap grants no Pi change, installation, hardware qualification, release or new engine.

[Current status](PROJECT-STATUS.md), [next-step decision](NEXT-STEPS.md), [findings](KNOWN-ISSUES.md), [completed evidence](TESTING.md). Earlier proposals remain in Git history and dated chronology.

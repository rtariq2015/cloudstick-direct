# Open issues and missing evidence

## Protected-source acquisition decision — 2026-12-06T01:44:45Z

The owner requested the remaining six files. [Exact bounded R1 package summary](PROTECTED-SOURCE-ACQUISITION.md): one administrator read of six fixed source paths,private output,no live changes,no automaticretry;12 local synthetic safety tests pass. No Pi connection or sudo executed. Ordinary collection remains2/2; no reset. The concrete private command/program hashes are ready. **Next: owner approves that specific administrator-read exception**, then continue existing local reconciliation/review/sanitized draftPR2 publication automatically. Known findings,hardware limits and owner merge boundary remain.

## Final advisory comparison — 2026-12-06T01:33:49Z

ChatGPT reviewed three attached screenshots and agreed with the bounded approach. [Supplemental Pullfrog review](https://github.com/rtariq2015/cloudstick-direct/pull/2#pullrequestreview-6207467418) of exact `b1bafa4` found no blocking report issues and one timestamp-label correction, now applied. Pullfrog had no image input; coordinator and ChatGPT supplied visual assessment. Its public-handler paraphrase is qualified against source in the [combined report and proposed plan](EXTERNAL-WEBSITE-REVIEW.md). No app/Pi changes, further review runs, implementation, merge or budget reset. Six source gaps and prior code findings remain; owner reviews the proposed next scope.

## Website observation findings — 2026-12-06

See [W1–W7 and evidence limits](EXTERNAL-WEBSITE-REVIEW.md): clearer remote maintenance restrictions; resource sample timestamps; Storage Manager not-yet-loaded state; complete-suite cost of component checks; browser-specific Read-only wording; component labels versus installed build; remote loopback fallback clarification. These are proposals, not observed corruption or service failures. No fix was executed. One operational suite reported17/17, separate from retained35pass/1skip isolated test results.

Existing integrity/recovery findings and six protected-source gaps remain open. Mobile storage/menu checks passed at390×844; full accessibility, file workflows, error-state and performance qualification remain unverified.

Updated: **2026-12-05T22:54:30Z (UTC)**. Milestone: **0**, provisional baseline;
verified project head at preparation: `e6d37cc61cd3953b0a9a5326ebe24323dde22c22`.
[Draft PR #2](https://github.com/rtariq2015/cloudstick-direct/pull/2) remains open.
The shared [latest status report](PROJECT-STATUS.md#latest-project-update-for-chatgpt)
records tasks, tests, all reviewer results, Pi-change state and approval needs for
this update. [NEXT-STEPS.md](NEXT-STEPS.md) gives the exact next action and owner prompt.
**Current blocker:** six protected source files remain unreadable. No new Pi access,
fixes, privileged export, merge or hardware operation is authorized by this report.
Structured status is [PROJECT-STATUS.json](PROJECT-STATUS.json). Its operational
section is a dated snapshot, not live health. The [integration assessment](STATUS-INTEGRATION.md)
records existing diagnostics' mount dependence, sensitive Wi-Fi/free-form output,
freshness and version limitations. No live integration is implemented or authorized.

1. **Integrity:** host-writable FAT + Pi read-only view has no snapshot guarantee.
   Pi locks cannot serialize host writes. Safe Eject/exclusive acquisition remains
   necessary; uninterrupted acquisition is not qualified.
2. **Provenance:** later read-only recovery confirms 43 selected original source
   hashes against current payload files and recovers five rollback references.
   Six current paths remain inaccessible; full deployed equivalence is unknown.
   See [exact gaps and manifest](DEPLOYED-BASELINE.md). Raw variants remain private.
3. **Hardware:** fresh install, physical 16 GiB backup/restoration, interrupted live
   activation, full desktop transition and captive portal recovery remain pending.
4. **Resources:** single-threaded HTTP, PBKDF2, ZIP staging and diagnostics contend
   on a 512 MiB class device. Historical memory/disk figures are not current budgets.
5. **Coverage:** root-only installer fixture skipped; maintenance socket/polkit,
   authenticated remote UI and complete probe freshness rendering unqualified.
6. **Inventory:** implemented backup catalog is not actual production backup or
   independent verification. Historical production backup count was zero; browser
   display qualification remains pending.
7. **Retry:** GET waits at most two seconds for mount visibility; bulk historically
   has no retry. This behavior is preserved, not represented as a universal fix.
8. **Source completeness:** original handoff/start/import script absent; nested
   historical development archive retained privately and not recursively imported.
   Third-party versions are not locked by first-party checksum manifests.

No automatic fixes of these broader issues are authorized by baseline recovery.

## Confirmed inherited deployment blockers

Paths below are relative to `installer/payload/`. These behaviors are retained;
attempt 2 changes documentation and provenance, not the legacy execution paths.

| Severity | Source evidence | Effect and future disposition |
|---|---|---|
| High: integrity | `usr/local/sbin/cloudstick-direct-refresh:20` mounts the host-writable image; `home/pi/cloudstick-direct-v2/server.py:814` streams a single download without the bulk path's size/change checks | Stale/incomplete data may appear successfully downloaded; neither bulk checks nor Pi locks create a consistent FAT snapshot. Retain Safe Eject/exclusive acquisition and deployment prohibition; future integrity design needs separate scope. |
| Medium: legacy recovery | `opt/cloudstick-storage/CloudStick_Storage_Stage09.py:76` opens both listeners and requires 200 | Protected 8091 correctly returns unauthenticated 401, causing completion verification to fail after restoration; newer `coordinator.py` handles 401. Keep the legacy path unqualified; future scoped status-handling fix needs a focused regression. |
| Medium: catalog verification | `opt/cloudstick-storage/backup_catalog.py:104` compares entire before/after `os.stat_result` values | Hashing can update atime and reject an unchanged archive. Future scoped fix should exclude atime while retaining identity, size, mtime and ctime checks; no real backup was touched to reproduce this. |
| Medium: availability | `home/pi/cloudstick-direct-v2/server.py:24` uses a socket timeout; `server.py:1043` constructs a single-threaded public HTTPServer | No absolute request deadline: slow clients, ZIP work and diagnostics can monopolize service. Record resource limits and qualify separately; no redesign in consolidation. |

Known capability gaps: `opt/cloudstick/desktop_mode.py:146` imports uncaptured
legacy installer helpers, although the startup guard is independent. Browser
repair authorization is deliberately unprovisioned. Default commissioning leaves
Guardian/clock timers off while backup readiness requires them and Tailscale;
`opt/cloudstick-storage/storage_core.py:298` requires rsync. See
[precise prerequisite warnings](INSTALLATION.md) and [review disposition](REVIEW.md).
These are installer/default-source caveats: deployed Guardian/clock timers are
enabled, and deployed maintenance authorization has not been inspected. Package
metadata found no installed `mtools` package; optional command availability and
fresh-device dependency qualification remain separate from source presence.

## Subsequent external review

CodeRabbit and Pullfrog both completed reviews of baseline commit `a4ff665`.
CodeRabbit reported eight Major, 21 Minor and one nitpick; Pullfrog confirmed
many overlaps and reported reproducing 35 passes/one skip. Its run succeeded,
but its separate approval check failed for outstanding feedback. Do not interpret
run success as code approval. Findings include backup transaction ownership and
locking, recovery durability, Guardian rollback budgets, maintenance queue/session
handling, and post-header download errors. They remain unmodified and need a new
bounded fix package with focused regressions. Severity depends on consequences and
reachability; opt-in or rare paths are not automatically low impact. See [reviews](REVIEW.md).

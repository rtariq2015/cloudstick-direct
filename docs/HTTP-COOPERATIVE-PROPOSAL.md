# Cooperative HTTP deadline — one-alternative proposal

Proposal ID: **CD-HTTP-COOPERATIVE-ALTERNATIVE-20261206-R1**.
Prepared: 2026-12-06T19:53:24.855080Z. Status: **independently accepted; published in draft PR #4, not merged or Pi-installed**.

The two earlier full-deadline implementation attempts remain **2/2 exhausted**.
This requests **one separately authorized implementation attempt and one fixed
independent review**, preserving consumed counters. It uses cooperative checks,
not asynchronous signals or cancellation.

## Independent acceptance — 2026-12-06T20:27:26.518655Z

The cooperative HTTP candidate is independently accepted and published in draft PR #4 to main. Source commit b5296601053fa7821b2b6d3b12e80a12e493f4bd has exact reviewed tree 86d2a4977201c8f2d725ac91f0a11d79f84d61f8. Implementation: 87 passed/one root-only skip. Independent review: 46 passed, 41 methods blocked by temporary-directory restrictions (57 environment-error records), one root-only skip; 29 supplemental memory scenarios passed. No blocking findings. CodeRabbit skipped the draft; Pullfrog was not invoked. This candidate is NOT merged or Pi-installed. The 600-second budget is cooperative, with documented overrun exclusions and no hard temporary-output disk quota. Connected/writable USB residual consistency risk remains accepted. Implementation1/1 and review1/1 consumed; prior HTTP2/2 retained. [Draft PR #4](https://github.com/rtariq2015/cloudstick-direct/pull/4).

## Candidate receipt — 2026-12-06T20:10:07Z

Owner-approved CD-HTTP-COOPERATIVE-ALTERNATIVE-20261206-R1 implementation1/1 produced a staged local candidate on `rtariq2015/http-cooperative-deadline`, clean base`562736808516fb6ee52df96af9d6d26372564211`. Worker validation:87 passed/one root-only skip. Fixed independent review0/1 pending; candidate NOT accepted, published or deployed. Old full-HTTP2/2 remains exhausted; no automatic second implementation or review-fix cycle. No Pi access/change, fresh bot review, merge or hardware acceptance.

New public bounds are behavior changes: over-limit listings fail with503, path-component overflow414; no incomplete listing is presented as complete. Credential oversize fails closed. Diagnostic oversize is unavailable; storage oversize returns503. Total expiry closes silently. Temporary command output is time-bounded, not a hard disk quota. [Tests](TESTING.md) record exact methods and exclusions.

## Contract and explicit limits

- One immutable 600-second monotonic application budget starts immediately after
  the public server accepts a connection, before handler setup. Queue time before
  admission is excluded. Progress and request phases never reset it.
- Preserve separate 15-second header/body windows and idle timeout; clip socket
  input/output timeouts and existing ZIP phase limits to total remaining time.
- Check before/after bounded work and during traversal and transfer. After expiry,
  start no further application work or writes; unwind owned resources normally.
- This is an application deadline, **not guaranteed socket closure at precisely
  600 seconds**. An already-running bounded C operation, OS/D-state stall, process
  creation/reaping or scheduling delay may return later. Unbounded Python work
  cannot be hidden under those exclusions.
- One request per public connection; only a new accepted connection gets a fresh
  budget. Existing local Control Center behavior stays unchanged.

## Minimal implementation scope

Two existing source files, focused unittest regressions, required candidate hashes
and manifests, and relevant documentation:

1. Propagate a public-only budget through parsing, authentication, mount retries,
   listing/search, diagnostics, downloads and ZIP construction/validation/transfer.
   Every response path, including parser/auth errors and HEAD/unsupported methods,
   uses output chunks no larger than 64 KiB.
2. Incremental, explicitly owned directory scanning retains existing search limits.
   Proposed new public caps: 128 path components, 2,000 scanned listing entries
   and 8 MiB generated HTML. Over-limit requests fail safely; these limits change
   behavior and must not silently present an incomplete listing as complete.
3. Bound regular-file credential reads to 16 KiB plus one overflow byte and validate
   types/bounded hex fields. Preserve PBKDF2-SHA256 at exactly 600,000 iterations,
   constant-time comparisons, cache invalidation/lifetime and lockout behavior.
   Enforce the existing 2,048-character Authorization limit before hashing/decoding.
   Synthetic installer-format credentials must work; no real credentials are read
   or changed during development.
4. Status/proc reads: 64 KiB; scalar reads: 4 KiB. Do not trust proc-file sizes.
   Process at most 64 KiB diagnostic output or 1 MiB storage JSON. Preserve commands
   and their three-/90-second bounds clipped to remaining time. Use synchronous
   subprocess ownership/timeout cleanup. Temporary output is not a hard disk-byte
   quota; disk-full must fail safely.
5. Ordinary deadline exceptions occur only after ownership is established and
   propagate through broad handlers. Cleanup raises no new deadline exceptions.
   Preserve descriptor-relative/no-follow paths, observed-change checks, ZIP CRC,
   final-chunk withholding, private configuration and A-02 response integrity.
6. Track response start before headers. Total expiry closes silently without a
   second HTTP response/error body. Preserve phase-only errors when total time
   remains. No new server/service/framework/dependency, watchdog, signal/global
   timer or cross-thread cancellation.

Expected source paths:
- installer/payload/home/pi/cloudstick-direct-v2/server.py
- installer/payload/opt/cloudstick-guardian/web_auth.py

Use an isolated Orca topic branch and one draft PR after accepted review.
No automatic merge or Pi deployment is included.

## Acceptance and stop condition

Synthetic clocks/I/O must reproduce original missing cumulative accounting and
cover slow-progress headers/body/output, buffered reads, exact expiry, late auth
and cache publication, fresh next-connection admission, large/hidden-only folders,
new caps, oversized config/status/command output, subprocess timeout cleanup, ZIP
preparation/finalization/CRC, individual/bulk transfer, response-start behavior,
ordinary resource cleanup and unchanged local controls/authentication/security.

Run relevant existing tests and payload/provenance/status checks. One separate
fixed read-only reviewer must accept the exact candidate. Stop if the one
implementation or review fails; no automatic second alternative, counter reset or
live test. Local passes do not establish hardware acceptance.

## USB disposition

The owner's connected-and-writable requirement and accepted residual risk remain.
Installed file-change checks and ZIP validation reduce detectable failures but
cannot guarantee a consistent snapshot during host writes. No small source change
removes that limitation. A guarantee needs enforced exclusive acquisition or an
approved coordinated storage mechanism excluded by current requirements.
No USB rewrite or repeated risk acknowledgement is requested. This is an accepted
operating limitation, not a claimed fix.

## Assessment evidence

Fixed read-only architecture assessment of source 7b3079d: actual gpt-6-astra/high,
exit 0 at 2026-12-06T19:50:26.235396Z. Source inspection only; no new tests, edits,
application execution, Pi/network access or hardware qualification. Previous HTTP
stops, installed safeguards and dated 19:14 verification remain separate evidence.

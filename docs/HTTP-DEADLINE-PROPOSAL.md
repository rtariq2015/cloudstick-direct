# HTTP deadline — bounded scope proposal

Current decision 2026-12-06T20:10:07Z: owner approved the distinct [cooperative alternative](HTTP-COOPERATIVE-PROPOSAL.md); staged local candidate awaiting ONE fixed review. Old asynchronous full-deadline2/2 remains exhausted; no reset, automatic fix cycle or Pi deployment. Owner-approved CD-HTTP-COOPERATIVE-ALTERNATIVE-20261206-R1 implementation1/1 produced a staged local candidate on `rtariq2015/http-cooperative-deadline`, clean base`562736808516fb6ee52df96af9d6d26372564211`. Worker validation:87 passed/one root-only skip. Fixed independent review0/1 pending; candidate NOT accepted, published or deployed. Old full-HTTP2/2 remains exhausted; no automatic second implementation or review-fix cycle. No Pi access/change, fresh bot review, merge or hardware acceptance.

Latest receipt (2026-12-06T14:18:41.002361Z): input-only15s protection is independently accepted and installed; exact source/syntax/service/HEAD401 verified. This does not implement the600s whole-request policy. No live timing or authenticated-download test; worker26pass and independent22pass/4sandbox-errors remain distinct.

Proposal ID: **CD-HTTP-DEADLINE-SCOPE-20261206-R1**. Prepared 2026-12-06T13:22:03.485193Z (UTC). **Owner approved 2026-12-06; final source attempt2/2 stopped without implementation.**

## Owner decision

Approve a cancellation-safe internal refactor of the existing public website request path, with these explicit limits:

- One public request has a **10-minute (600-second) total lifetime** from admission, including parsing, authentication, handler work and transfer. The clock never resets on progress.
- Request-line/headers have a **15-second absolute limit**; a request body has a **15-second absolute read limit**, all within the total cap.
- Existing 15-second idle timeout, ZIP preparation45/stream180 bounds, archive validation and authentication remain. A large or slow individual download exceeding10minutes is aborted cleanly and may need to be retried. No new resume protocol is proposed.
- Local Control Center server behavior and privileged maintenance authorization stay unchanged. No AI integration, new server, background service, dependency or unrelated feature.

## Why this exceeds the earlier small-patch scope

The original code has no cumulative request deadline. An asynchronous exception can interrupt a raw descriptor handoff so both cleanup paths close the same number. Another thread could reuse that number between closes. Virtual-only tests reproduced this; no real descriptor or device was harmed.

Fixed read-only architecture assessment identified additional ownership boundaries inside search traversal, ZIP construction, subprocess startup/cleanup and authentication. Masking around one handoff or shutting down a socket alone does not solve all paths. No minimal alarm patch is recommended.

## Bounded implementation scope

Existing `installer/payload/home/pi/cloudstick-direct-v2/server.py`, focused tests and required candidate manifest/provenance metadata only, plus relevant documentation:

1. Give each file/stream/temporary archive a single idempotent owner; make acquisition, registration, transfer and close safe under pending cancellation.
2. Replace only unsafe traversal/ownership internals where required, preserving search results, path/no-follow protections and existing resource limits. No filesystem/image architecture change.
3. Bound public read-only diagnostic subprocess work to remaining request time with safe child cleanup; retain existing commands and permissions.
4. Reserve and manage the Linux main-thread deadline mechanism without stealing unrelated timers or affecting the existing local-control thread. Deliver pending expiry only at safe ownership boundaries, disarm and settle it before the next request.
5. Abort on expiry without a second HTTP response or appended error bytes; clean owned resources and permit the next request. Preserve original authentication, mount retry, CRC checks and download failure integrity.

The implementation must prove a complete safe path; if the proposed mechanism cannot meet these constraints, stop and report rather than broaden into a replacement server.

## Acceptance

- Original slow-progress reproduction exceeds a total budget; corrected request cannot extend its application-level lifetime by sending intermittent bytes.
- Virtual cancellation at every acquisition/registration/handoff/close boundary produces no double close, leaked owner or close of a reused descriptor.
- Cover expiry in headers/body, search, diagnostics, ZIP construction/validation/headers/streaming and individual downloads; no unvalidated publication or false completion.
- Preserve normal authentication, navigation, downloads and existing regressions; verify local-thread isolation, foreign-timer refusal, deadline cleanup and next-request behavior.
- Relevant local tests, payload/provenance/status checks and a separate fixed independent review must pass. No live USB-content or real-device failure tests.
- Kernel/D-state stalls, non-interruptible C execution, process creation/reaping and scheduling delays remain outside hard-real-time guarantees; document these limits honestly.

## Execution and stop boundaries

This is a proposed expansion of the existing HTTP issue, **not a retry reset**. Source attempt1 safely stopped without edits; only source attempt2 remains. Preserve all previous counters. Maximum2 concurrent project workers, no nested agents, configured model routes only, and separate independent review. No automatic third source attempt.

First perform local implementation, isolated testing and fixed review. Publish accepted sanitized changes to the existing branch/PR under existing publication authority. Any later Pi update retains existing protected-original/private-config preservation, verification/rollback and website-only operational boundaries; this proposal does not authorize profile/network/auth changes, USB/image operations, backup/restoration, hardware qualification, merge or release.

The other open issue—consistent reads while the USB host writes—remains a separate design decision. This proposal does not authorize changing the USB/storage architecture.

## Execution outcome

Owner approved CD-HTTP-DEADLINE-SCOPE-20261206-R1 (600s total, 15s headers/body). Final source attempt2/2 stopped without application edits: a complete cancellation-safe implementation was not established. Virtual injection into local stdlib subprocess pipe acquisition before cleanup registration leaves two synthetic endpoints unowned; authentication also delegates to an unrestricted read_bytes read. Whole-call deferral is not a demonstrated bounded solution. These are unresolved implementation boundaries, not proof that the approved design is impossible. Baseline8/diagnostics3/provenance1 pass; payload verifier passes. No fixed candidate, independent review, bot review, Pi access/change or hardware acceptance. Main16 remains13 installed Pi-source fixes +1 local installer +2 open. No automatic third source attempt.

Coordinator records final HTTP attempt2/2 safety stop and presents unresolved implementation boundaries to owner; no automatic third attempt, publication or website update.


## Separately approved input-only scope — 2026-12-06T14:05:35.640404Z

Owner-approved partial HTTP input mitigation candidate, attempt1/1: public request-line plus headers share one absolute15s window; public bulk body reads have a separate15s window. Raw socket refills use remaining time beneath one owned buffer. Idle15s and existing ZIP45+180 remain; auth, handlers and download lifetime are uncapped. Main findings remain14 fixed/2 open (HTTP overall and writable-FAT consistency). Original focused14:4 failures/10 passes; candidate14 plus baseline8/diagnostics3/provenance1 pass (26). Synthetic local evidence only; no Pi access/change, commit, push or hardware acceptance. Independent candidate review pending; CodeRabbit/Pullfrog prior-SHA results are historical. The earlier full600s policy remains approved but unimplemented; its attempt history is preserved.

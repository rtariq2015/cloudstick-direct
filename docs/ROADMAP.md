# Evidence-driven roadmap

Milestone 0 is a provisional source recovery, not a production release.

- Completed locally: canonical installer layout recovery, Final Update merge,
  endpoint/folder sanitization, first-party manifest/pin verification, isolated
  accessible test groups and baseline documentation.
- Required before publication: independent review 1 completed with changes requested;
  attempt 2 applies provenance and capability-documentation corrections, with
  independent review 2 pending ([record](REVIEW.md)), then coordinator
  controlled sanitized topic push and one draft PR. Owner retains merge authority.
- Required for baseline equivalence: exact approved access to missing source and
  rollback hashes, per-file reconciliation and provenance review. No bypass.
- Future separately approved qualification: fresh hardware provisioning, exclusive
  backup and full 16 GiB reconstruction, independent backup copy, interrupted
  recovery and physical USB validation. Do not combine these with scanner testing.
- Deferred: snapshot/concurrency design, resource hardening, complete captive portal
  and desktop qualification, multi-device features and broader enhancements.

Future scoped work must resolve Stage09's incorrect protected-port 200 expectation
and catalog verification's atime-sensitive comparison with focused regressions.
Full desktop switching needs the missing legacy installer helpers; browser repair
requires separate authorization design. Review rsync and per-component prerequisites
and the backup-readiness gap from default-disabled Guardian/clock timers before
fresh hardware qualification. No capability or permission is enabled by this plan.
See [severity and source evidence](KNOWN-ISSUES.md).

Each future milestone must name scope, components, environment, permissions,
acceptance and stop conditions. Roadmap prose grants no execution authorization.

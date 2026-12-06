# Evidence-driven roadmap

Milestone 0 is a provisional source recovery, not a production release.

- Completed locally: canonical installer layout recovery, Final Update merge,
  endpoint/folder sanitization, first-party manifest/pin verification, isolated
  accessible test groups and baseline documentation.
- Published: independent review 2 accepted the frozen provisional public snapshot;
  draft PR #2 is open. CodeRabbit/Pullfrog reviewed the same baseline; outstanding
  feedback includes a failed Pullfrog approval check. Owner retains merge authority.
- Deployed reconciliation: all49 inventoried original source hashes confirmed across
  two dated collections, plus five rollback references. The [six protected gaps](DEPLOYED-BASELINE.md)
  are closed by an explicitly approved fixed-path read, with no payload change.
  Missing historical material, inherited findings and qualification limits remain;
  no entire-host/atomic snapshot claim, bypass or attempt reset.
- Published evidence update: independently checked deployed-source documentation
  and inventory are in `e6d37cc` on the existing PR. Persistent status reporting is
  part of the normal workflow; [NEXT-STEPS.md](NEXT-STEPS.md) carries current priorities
  and the exact owner prompt. Do not repeat unchanged source audits or old fix cycles.
- Next proposed fix scope: transaction ownership/locking, recovery durability and
  public download error integrity, then Guardian rollback/maintenance coordination.
  Review suggestions require reproduction and explicit bounded authorization.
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

# Baseline handoff

This file was created during Milestone 0 on December 5, 2026. No original
HANDOFF.md, START_ORCA.txt or import_final_update.py was found in bounded laptop
discovery. This is not a reconstruction of their contents.

The implementation recovers the existing Fresh Installer layout with Final Update
website/Guardian corrections. Read-only collection now confirms all49 inventoried
selected original payload hashes across two dated collections, plus five rollback
references. The six protected-source gaps are closed; all six also exactly match
the public candidate. No application replacement was necessary. Overall acceptance
remains provisional because historical material, known defects, installer capability
gaps and physical qualification remain unresolved. See [deployed evidence](docs/DEPLOYED-BASELINE.md).
Do not replace the working installation with this candidate.

Start with [baseline evidence](docs/BASELINE.md), [architecture](docs/ARCHITECTURE.md),
[tests](docs/TESTING.md) and [remaining work](docs/ROADMAP.md). The coordinator retains
private raw inventory and local test transcripts. The coordinator published baseline
commit `a4ff665` in draft PR #2 after final independent review/privacy acceptance
for a provisional public snapshot. No deployment or full acceptance followed.
Future changes need explicit bounded owner scope.

Independent review 1 requested provenance timestamp and capability-warning
corrections; attempt 2 applied them. [Review 2 accepted that exact snapshot](docs/REVIEW.md).
Known gaps include uncaptured desktop installer helpers, deliberately unprovisioned
browser repair authorization, rsync prerequisite and default-disabled Guardian/clock
timers despite backup readiness requirements. Legacy recovery status handling,
catalog atime comparison and concurrent FAT/HTTP availability risks remain unchanged
and documented deployment blockers. Do not infer reviewer acceptance or deployment
approval from completion of these corrections. CodeRabbit/Pullfrog reviews subsequently
reported additional outstanding findings; Pullfrog's approval check failed. The
current evidence-only update preserves payload and installer bytes, distinguishes
deployed enabled timers from installer defaults, and does not implement review fixes.

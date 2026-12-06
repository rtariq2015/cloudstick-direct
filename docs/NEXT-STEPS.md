# Next steps and priorities

Updated 2026-12-06T19:54:42.281818Z. Owner asked to settle USB/HTTP before installer work.

1. Decide [the concrete HTTP cooperative alternative](HTTP-COOPERATIVE-PROPOSAL.md): one local implementation and one fixed independent review; no old-attempt reset.
2. Retain USB connected/writable normal operation, existing guards and previously accepted residual consistency risk. No small patch can supply a consistent snapshot under that requirement; no new acknowledgement is requested.
3. After HTTP disposition, separately scope the existing basic installer, test release and spare-Pi qualification.

The proposed 600-second budget stops new application work/writes after expiry through cooperative checks and bounded operations. It is not exact wall-clock socket closure during OS/C/process stalls. New public caps and failure behavior are listed in the proposal. If the single implementation or review fails, stop; no automatic extra cycle. Publication, if accepted, is a draft PR only; Pi deployment and merge remain separate.

Suggested owner prompt: Approve CD-HTTP-COOPERATIVE-ALTERNATIVE-20261206-R1 for one local implementation and one fixed review, retaining all previous counters.

[Status](PROJECT-STATUS.md), [known issues](KNOWN-ISSUES.md), [installed evidence](DEPLOYED-BASELINE.md).

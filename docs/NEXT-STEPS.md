# Next steps and priorities

Updated 2026-12-06T19:16:00.905458Z. The approved audit-fix merge and Pi installation are complete.

1. Define the bounded completion scope for the existing installer, reusing the stable source and current installation logic.
2. Plan supported Desktop and Headless setup paths: graphical entry for desktop; guided terminal/SSH entry for headless, sharing one installer core. Each owner supplies their own accounts, credentials and Tailscale authorization.
3. Separately authorize a labelled test release and spare-Pi qualification. Keep fresh installation distinct from updates to an existing working device.
4. Add features after reproducible installation is qualified. No new implementation, release or hardware operation is automatic.

Both audit fixes are merged and installed on the working Pi. Separate read-only verification at 2026-12-06T19:14:28.276619Z matched all four installed hashes to the validated success receipt; website/coordinator syntax and both dependency pin mappings passed. Website active/running with expected unauthenticated HEAD 401 and authentication challenge. Private website configuration and restore-pin formatting were preserved by anchored transformations; protected originals were backed up before replacement. Only the website service restarted. No USB/image/mount/network/authentication changes or backup/restoration operation. No new authenticated download, fault injection or full hardware qualification.

Original writable-FAT and whole-request HTTP limitations remain. Keep completed historical tests as evidence; no blanket repeat queue or counter resets.

Suggested owner prompt: Prepare the bounded installer-completion plan and spare-Pi/test-release qualification scope, preserving the working Pi.

[Current status](PROJECT-STATUS.md), [known issues](KNOWN-ISSUES.md), [testing](TESTING.md), [roadmap](ROADMAP.md).

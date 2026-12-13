# Publisher signing approval — CS-PUBLISHER-V1-9534366-R1

**PROPOSAL ONLY. Permanent key creation/configuration is not approved or executed.**
The owner accepted the package at candidate9534366. No rebuild, Pi access or
installation is part of this preparation or the proposed signing approval.

## Exact release binding

| Field | Value |
|---|---|
| Package | `cloudstick-installer_0.6.0~candidate1_all.deb` |
| Version / architecture | `0.6.0~candidate1` / `all` |
| Accepted product commit | `9534366f4299019e1e57f63606915564895579ef` |
| Size | 338534 bytes |
| Package SHA-256 | `25ea818dcc7de4aaa68148690809fcbbdccf9dc7c2044199cc2310c9e3dbf8c1` |
| Canonical unsigned manifest SHA-256 | `02d052e3d5a7ad54e08aeb22371ad9bb07193f20f2bf05e1207da39ff60258f4` |
| SSHSIG namespace / signer principal | `cloudstick-release` / `cloudstick-release` |

[Prepared manifest](releases/candidate-9534366/release.manifest.unsigned.json)
has the existing exact eight-field canonical schema. It is **not authenticated**.
The retained package has155files,47original payload files and unchanged accepted
product code. Its bundled `setup/PROGRESS.md` is the earlier312df799 blob; that
is the sole source-file difference from9534366. The current-checkout verifier
correctly rejects that document difference. The unchanged verifier passes against
the recorded build inputs:9534366 plus that exact historical document. The signed
`source_commit` identifies the accepted product candidate, not a claim that every
bundled historical document equals its final reporting tree. No verifier was relaxed.

## Proposed permanent identity and custody

Approve **one new dedicated Ed25519 publisher key**, independent of every Pi host
key and SSH login key. Use the existing OpenSSH tools; no new dependency, agent
registration, CI secret, global SSH change or automatic signing service.

- Create a new exclusive private directory `~/.local/share/cloudstick-publisher-v1`
  with mode0700. Refuse if it already exists; preserve all existing configuration.
- Private file `release-ed25519`, mode0600, protected by a strong unique passphrase
  you enter twice directly in a local terminal with echo disabled. Never put it in
  chat, command arguments, environment variables or a script.
- Keep the passphrase in your existing password manager or other separate secure
  owner-controlled record. Do not store it next to the key. No new password manager
  is installed or configured by this proposal.
- Before treating the identity as release-ready, make an offline backup of the
  passphrase-encrypted private key and public key on an owner-selected removable
  destination. Prefer an existing encrypted medium; a second offline copy stored
  separately is recommended. A same-disk copy is not disaster recovery. You must
  supply/confirm the destination; no mounting, formatting or media access is implied.
  Compare source/backup encrypted-file hashes locally, preserve restrictive access
  where supported, and record the public fingerprint. Disconnect the backup afterward.
- No private key or passphrase goes into Git, the package, release bundle, Pi,
  screenshots or cloud uploads. Only the publisher **public** key/fingerprint may
  be published. Do not reuse a temporary test signer.

After approval, the local interactive generation command would be:

```sh
umask 077
mkdir -m 700 -- "$HOME/.local/share/cloudstick-publisher-v1"
/usr/bin/ssh-keygen -t ed25519 -a 100 -C cloudstick-direct-publisher-v1 -f "$HOME/.local/share/cloudstick-publisher-v1/release-ed25519"
```

Run these as separately checked steps: if `mkdir` refuses, stop before key generation.
Choose a nonempty passphrase. Confirm encryption without exporting the private key.
No `ssh-add`, empty-passphrase option or SSH agent substitution. On any interruption
or partial output, stop and inspect owned artifacts; do not blindly regenerate.
These OpenSSH generation/signature options follow the
[official ssh-keygen manual](https://man.openbsd.org/ssh-keygen).

## Independent trust and one-release signing

1. On the trusted laptop display, run `ssh-keygen -l -E sha256 -f` on the newly
   created **public** file. You personally record/confirm the full fingerprint on
   paper or a separate trusted device. A repository download alone cannot establish
   this first trust. The fingerprint does not exist yet and must not be invented.
2. Prepare `publisher-ed25519.pub` containing exactly the first two space-separated
   fields of the generated public key, plus newline: `ssh-ed25519 BASE64`.
   The existing verifier rejects comments, extra options and other key types.
   Confirm that both public files have the same independently recorded fingerprint.
3. Only after owner approval, backup and fingerprint confirmation, sign the exact
   prepared manifest once, with the publisher key and existing namespace:

   ```sh
   env -u SSH_AUTH_SOCK -u SSH_AGENT_PID /usr/bin/ssh-keygen -Y sign -f "$HOME/.local/share/cloudstick-publisher-v1/release-ed25519" -n cloudstick-release release.manifest.json
   ```

   Enter the passphrase locally. Work in the prepared release directory; refuse an
   existing signature instead of overwriting it. This creates `release.manifest.json.sig`.
4. Run the existing `installer/setup/unified_install.py verify-release` with the
   exact package, manifest, signature, independently trusted public key, version
   and accepted commit. Then use its existing authenticated staging path. Publish
   only sanitized verification evidence and public artifacts after success.
5. Each verifier/user independently compares the supplied public key fingerprint
   against the owner-confirmed record. Selecting the key beside its signature is
   insufficient. A signature proves approved bytes, not safe execution, hardware
   success or installation permission.

If backup or independent trust cannot be established, leave signing/release readiness
blocked. If the key is lost or suspected compromised, stop new signing and obtain a
separate replacement/trust decision; never silently rotate identity or erase evidence.

## Approval requested

Approve package **CS-PUBLISHER-V1-9534366-R1**: one dedicated passphrase-encrypted
publisher identity at the proposed new laptop location, owner-controlled offline
backup and fingerprint confirmation, then signing/verification/staging of only
the exact package above and sanitized publication. Interactive passphrase entry
and selection of a backup destination still require your participation.

This approval would grant **no Raspberry Pi contact, package installation, root
operation, public service, merge or deployment**. Fresh target identity and physical
qualification require a separate explicit approval afterward.

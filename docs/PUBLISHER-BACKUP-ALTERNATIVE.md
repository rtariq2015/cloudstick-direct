# Simplest off-laptop publisher-key backup

**Recommendation: use the owner's existing personal NAS**, in a private folder over
an already configured authenticated encrypted connection. This replaces the USB
dependency without changing the publisher key, passphrase protection or installer
signature verifier. No new service, client, encryption tool or application code.
The exact NAS folder and existing access method still need owner confirmation.
Nothing has been uploaded and no key has been created.

| Option | Use when | Required protection |
|---|---|---|
| Existing personal NAS — preferred | Existing private folder with working SFTP, encrypted SMB3 or trusted HTTPS | Owner-only access, verified server identity, passphrase-encrypted key file; existing snapshots/versioning if available |
| Existing secure-cloud account — fallback | NAS access would need new setup; existing browser/account works | HTTPS, MFA, private folder/no public sharing, same encrypted key file; existing recovery/versioning if available |

Do not assume an existing NAS is reachable, encrypted or snapshot-protected. The
local mount table had no mounted CIFS/NFS/SSHFS share; that does not prove the NAS
is unavailable through another existing interface. No NAS/server discovery or
connection was attempted. No further USB checks are part of this approach.

## Existing-tools workflow

1. Confirm the exact private NAS folder and existing encrypted access method, or
   the selected existing cloud provider/folder. This single destination confirmation
   binds the revised backup medium/export scope. Existing publisher approval is
   retained; do not restart general approval. No destination is chosen automatically.
2. Generate the dedicated Ed25519 key locally using the already approved OpenSSH
   command and owner-entered strong nonempty passphrase. Verify encryption/KDF and
   file permissions before copying anything. Never send the passphrase in chat,
   argv, environment variables or scripts.
3. Copy only the **passphrase-encrypted private-key file**, public key and small
   recovery record to the selected private folder. Never upload plaintext key
   material or store the passphrase with the backup. No key material goes to GitHub,
   the installer package or the working Pi. An encrypted key backup is still
   sensitive and must not be publicly shared.
4. Retrieve the backup through a fresh download/session into a new protected local
   folder. Compare the encrypted file's SHA-256 with the original; confirm the public
   key fingerprint against the owner's independently recorded original. Checking a
   sync placeholder or the original local file is not remote-backup verification.
5. After successful byte readback and identity checks, use the restored encrypted
   key copy to sign the exact already-prepared release manifest. Enter its passphrase
   locally. The existing installer `verify-release`/authenticated staging must verify
   the actual signature, namespace, original trusted publisher key, expected version,
   commit, package size and hash. This demonstrates that the backup is usable as well
   as byte-identical. Report byte integrity and successful recovery/signing separately
   until both are established. Remove only the owned encrypted temporary copy after use.

OpenSSH supports passphrase-protected key files and SSHSIG signing/verification;
the existing CloudStick implementation already uses those mechanisms.
[OpenSSH manual](https://man.openbsd.org/ssh-keygen).

Keep the passphrase in a separate owner-controlled recovery location. A continuously
reachable NAS/cloud folder is **not an offline or ransomware-proof copy**. Use existing
retained versions/snapshots and restricted backup credentials where available; do not
claim power-loss durability or immutability from a readback test. Backup restoration
and access separation follow [NCSC backup guidance](https://www.ncsc.gov.uk/collection/10-steps/data-security).

Until the owner selects the exact destination, there is no NAS/cloud access or
encrypted/private-key export authority. A new network service, trust bypass or
global configuration change is outside this recommendation. The working CloudStick
Pi remains excluded; fresh-Pi installation remains separately gated.

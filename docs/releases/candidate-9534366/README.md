# Prepared unsigned release binding

`release.manifest.unsigned.json` is the exact canonical input prepared for the
owner-accepted package. It has **no signature or trusted publisher identity yet**.
Do not install a package on its authority. The `.deb` remains retained locally;
it was not rebuilt. No private signing material exists or is included here.

After explicit [publisher approval](../../RELEASE-SIGNING-APPROVAL.md), owner-entered
passphrase, backup and independent fingerprint confirmation, the same manifest bytes
will become `release.manifest.json` in the public release bundle and receive an
SSHSIG signature. Key generation, signing and authenticated verification remain pending.

See [preparation evidence](../../RELEASE-PREPARATION.json) and the
[fresh-Pi walkthrough](../../FRESH-PI-WALKTHROUGH.md). Physical qualification is a
separate future approval, not granted by signing.

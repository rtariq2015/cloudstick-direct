# CloudStick Direct build inventory

**Local test set · 42.16 dev15** — The checksums in [SHA256SUMS](SHA256SUMS) identify the five related build outputs. There is no release signature, bootable card or approved installation here. Use the [setup guide](../docs/START-HERE.md) and [update guide](../docs/UPDATING.md) to distinguish a new device from an upgrade.

## One set of inputs

| Component | Build | Role |
| --- | --- | --- |
| Pi desktop and first setup | dev15, arm64 | Setup, Home, accounts and card workflow |
| Installer helper | dev15, all | Setup, maintenance and service logic |
| Fresh base | candidate3.fresh13, all | Internal input for a new device |
| Pi updater | dev15, arm64 | Signed update checks and recovery |
| CloudStick Link | dev14, all | Linux laptop app with Install on Pi, unchanged and verified by hash |

The two installer files have different jobs. Never install them in filename order. The [pinned historical fixture](../tests/fixtures/cloudstick-installer-candidate3.README.md) supplies the original base payload needed by the fresh builder. It is retained for reproducibility. Never select that fixture for installation.

## Rebuild for verification

Use a regular account in a clean Linux checkout with the existing Debian packaging tools and Python environment. The destination must be new. From the repository root run

```sh
python3 -IB tools/build_candidate.py ../cloudstick-verify
(cd ../cloudstick-verify/packages && sha256sum -c -) < release/SHA256SUMS
```

The [builder](../tools/build_candidate.py) requires matching package identities, first-boot pins, a fixed set of filenames and exact hashes. It collects packages only after all five match. Changing source requires deliberately reviewing and regenerating the affected pins. Never overwrite the expected hashes to hide a mismatch. The old Manager publisher rejects this local product identity.

## Review and test record

Application revision **b006d0684188b2eb6ce8c3b2b98ac1315d814d80**. The December 28, 2026 review covered installation, data handling, the website, remote access and recovery. Screens in the guide use synthetic data. No live customer files, account sign-in, device connection or installation was part of this run.

| Area | Finding and change |
| --- | --- |
| Installation | Reconciled earlier conflicting first-boot and desktop versions. The card and package checks now agree. An interrupted first setup can still require supervised recovery. |
| Backup | Keep damaged, exhausted and retained items visible across later successes. Identify remote name conflicts separately. Reuse the directory inventory during a scan. No hardware speed gain has been measured. |
| Accounts and web | Explain the whole-drive upload scope and unencrypted saved Filen credentials. Avoid claiming that the website verified mount protection. |
| Updates | Check installed file types, links, ownership and permissions as well as content. Preserve holds after uncertain installation. Keep local builds separate from public release publishing. |
| Diagnostics | Retain important setup failures in reported status. A stale or missing reading cannot prove a healthy system. |

### Offline checks

The selected suites ran under an isolated home using Python unittest and a virtual display where needed. The counts below describe test executions. They do not represent every possible combination of hardware and accounts.

| Scope | Passed |
| --- | ---: |
| Backup and file integrity | 112 |
| Updater and recovery | 100 |
| Card and public website setup | 21 |
| Setup, accounts, Guardian and completion | 145 |
| Desktop, pairing, diagnostics and maintenance | 173 |
| USB recovery | 26 |
| Website public checks | 5 |
| Packaged Link with simulated Pi responses | 67 |
| SSH startup preset | 1 |
| **Total** | **650** |

Two clean rebuilds and a rebuild from the Git source snapshot matched the same five hashes. The helper inventory check covered 247 product files. Additional component checks covered paired and native observers. The shell suite passed 23 cases. Selected ShellCheck checks were clean. Offline browser checks passed at laptop and phone widths with no unexpected requests. The website inventory exercise covered 13 checks. The property suite passed 15 cases and 17 subtests, with one native test skipped. Some component checks preceded final warning and build-identity edits.

The full Python scans of installer, device and tools were **not clean**. Ruff reported 863 findings, including 247 import-order notices. Bandit reported 611 low and 73 medium findings, with zero high. These counts include tests and require triage. They are neither an exploit count nor a safety certificate.

Independent source review of earlier working snapshots identified the defects above. An additional review of the final application revision found no blocker to sharing the reviewed source as a draft. It excluded opaque binaries and minified library content, performed no runtime tests and did not approve a release.

### Before a first official release

1. Resolve or document the remaining static findings and verify external component provenance and distribution permissions.
2. Assemble a matching spare-card image, boot it in the virtual Pi and exercise interrupted setup and recovery. Verify on a spare physical card with sample data, including USB eject, upload and download comparison, private access and optional website sign-in.
3. Qualify an upgrade from the actual supported starting state. The [private update allowlist](../device/cloudstick-os/automation/private_bundle.py) describes only the earlier 42.15 helper plus dev4 desktop to dev10 transition. It cannot deliver dev15. Test installation, rollback and power interruption with the matching recovery set before signing.
4. Verify fresh installation and upgrade instructions from the published assets. Publish signed artifacts only after review, hardware acceptance and owner approval. Retain recovery files independently of the public download page.

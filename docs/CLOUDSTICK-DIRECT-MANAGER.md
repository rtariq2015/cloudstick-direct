# CloudStick Direct Manager

## Owner-approved direction

The graphical management application runs on a
separate Linux computer.

Raspberry Pi OS is prepared using Raspberry Pi
Imager with Wi-Fi and SSH configured.

The Raspberry Pi owns installation execution.
The Linux application controls and monitors it.

## Architecture requirements

1. Secure Wi-Fi and SSH connectivity.
2. Automatic discovery with explicit device selection.
3. SSH host identity verification.
4. Read-only remote compatibility assessment.
5. Verified package transfer before installation.
6. Explicit administrator authorization.
7. Independent systemd-managed installation.
8. Durable operation identity and checkpoints.
9. Automatic reconnection after Wi-Fi interruptions.
10. Verified recovery after power loss or reboot.
11. Detailed persistent diagnostic logs.
12. Sanitized diagnostic report export.
13. Maximum two corrective attempts per incident.
14. One active mutating operation per device.
15. Authenticated software release manifests.
16. Component-based software updates.
17. Verified rollback where supported.
18. Read-only health and resource monitoring.
19. Configuration backup and restoration.
20. Multiple-device management.
21. Independent native Filen backup.
22. Optional Tailscale remote website access.
23. No software installation on CT scanners.
24. No AI model required on Raspberry Pi.
25. No changes to the operational Pi during development.

## Safety rules

- Do not disable existing physical-console safeguards
  before a replacement authorization boundary exists.
- Never silently trust an unknown SSH device.
- Never store credentials in diagnostic logs.
- Never automatically format existing USB storage.
- Never delete user files as an automatic repair.
- Never update software while storage is unsafe.
- Require approval for disruptive maintenance.
- Verify an operation before marking it successful.
- Use synthetic, non-patient data during testing.

## Independent review

Pullfrog run: 48221951574
Reviewed commit: 9a4e954
Preserved development checkpoint: 1336408

Reported findings:
Critical: 0
High: 3
Medium: 4
Low: 3

These findings do not establish production readiness.

## Correction tracking

H1: Duplicate installation path.
Candidate correction: shared checkpointed engine.

H2: Stale administrator operations.
Candidate correction: operation list reconciled.
Shared metadata validation remains pending.

H3: Inconsistent USB boot validation.
Candidate correction: shared strict configuration assessment.
Physical USB controller qualification remains pending.

M1: Unbounded Filen restart loop.
Candidate correction: rapid-restart rate limit.
Durable incident retry accounting remains pending.

M2: Incorrect Tailscale login status.
Candidate correction: restricted exit-one handling.

M3: Insufficient integration testing.
Candidate correction: deterministic workspace test.
Actual privileged success paths remain unqualified.

M4: Funnel schema compatibility.
Open: retain fail-closed verification pending review.

L1: Debian 13 compatibility restriction.
Retained as intentional initial supported platform.

L2: Repeated payload checksum verification.
Retained for integrity until proven redundant.

L3: Duplicated metadata validation.
Open: consolidate without weakening protections.

## Development phases

Phase 1: Foundation corrections.
Phase 2: Remote SSH connection and discovery.
Phase 3: Independent installation and recovery.
Phase 4: Persistent logging and diagnostics.
Phase 5: Updates, maintenance and rollback.
Phase 6: Independent and physical qualification.

## Deployment status

Development candidate only.
Remote installer not yet implemented.
No operational device changes authorized.

## Remote connection foundation

Step 107 introduces a read-only OpenSSH transport.

- Existing SSH keys used for authentication.
- Unknown or changed host identities rejected.
- No automatic host-key acceptance.
- No stored SSH passwords.
- No arbitrary remote command interface.
- Fixed read-only hardware identity probe.
- Bounded transient connection retries.
- Permanent authentication and trust errors stop retries.
- No connection to the operational Pi during testing.

Host-key enrollment, network discovery, persistent
device identity, remote authorization, job execution,
and physical connectivity qualification remain pending.

## Local network discovery

Step 108 introduces Avahi/mDNS SSH service discovery.

- Local IPv4 SSH advertisements are enumerated.
- Results remain untrusted until independently verified.
- Duplicate and malformed candidates are rejected.
- Discovery duration and candidate counts are bounded.
- No automatic SSH authentication or installation.
- Manual device entry remains a required fallback.
- Avahi availability is reported explicitly.

Real network discovery, host-key enrollment,
device registration and GUI integration remain pending.

## Persistent device enrollment

Step 109 introduces a private SQLite device registry.

- Persistent device names and connection settings.
- Ed25519 public host keys and SHA-256 fingerprints.
- Independently confirmed fingerprints required.
- Duplicate device identities rejected.
- Dedicated SSH trust file for registered connections.
- No fallback to global host trust for registered devices.
- No stored SSH passwords or private keys.
- Registration alone does not authorize installation.

Host-key acquisition and confirmation UI, endpoint
migration, remote authorization, actual network
qualification, and recovery workflows remain pending.

## Remote compatibility assessment

Step 110 introduces a preliminary read-only remote
hardware and operating system assessment.

- Registered SSH host identity required.
- Raspberry Pi Zero 2 W and ARM64 detection.
- Debian 13-based operating system assessment.
- Available storage and memory reporting.
- Required Pi account and systemd checks.
- Existing installation marker detection.
- Unknown inventory results require review.
- USB controller availability reported separately.
- No installation authorization granted.
- No automatic repair or modification.

Privileged authoritative preflight remains required.
This preliminary inventory cannot prove that a device
has never contained a previous installation.

Physical compatibility qualification remains pending.

## Persistent operation and diagnostic history

Step 111 introduces the independent Pi-side
operation storage module.

Supported operation categories:
- Installation
- Software updates
- Maintenance
- Repair
- Rollback

Design protections:
- Private SQLite database.
- Transactional state and event updates.
- One active operation per device database.
- Persistent operation identity.
- Ordered diagnostic events.
- Explicit verification state before completion.
- Durable retry reservations.
- Maximum two retry reservations per operation.
- No arbitrary diagnostic message storage.
- No credentials accepted in event fields.
- No automatic continuation from uncertain state.

This module records state only. It does not perform
installation, verify real system conditions, execute
repairs, or authorize privileged operations.

The execution coordinator must provide actual
verification before marking operations verified.
Retry reservation is not permission to execute.

Systemd integration, interrupted-worker detection,
stage-specific recovery, log retention, authenticated
remote access and physical qualification remain pending.

## Modular execution coordination

Step 112 introduces an internal execution coordinator.

Each component must provide separate execution and
verification handlers.

Requirements for future production components:

- Install independently where dependencies permit.
- Diagnose without modifying unrelated components.
- Verify actual results.
- Repair only approved known problems.
- Update using authenticated release information.
- Roll back where a verified rollback is supported.
- Report structured diagnostic events.
- Maintain component version and compatibility data.

Coordinator protections:

- Exclusive execution worker lock.
- Duplicate stage rejection.
- Explicit component verification.
- Stop on execution or verification failure.
- Persistent recovery-required state.
- Interrupted-worker detection under lock.
- No blind repetition of interrupted operations.
- No raw exception text stored in event history.

Current handlers are synthetic test fixtures only.

Production authorization, durable execution plans,
stage-specific recovery, component dependencies,
systemd service integration, subprocess supervision,
detailed sanitized diagnostics and actual operation
handlers remain pending.

This module is not a privileged remote API.
No caller-supplied execution plans may be exposed
to remote clients without authorization and validation.

## Structured error diagnostics

Step 113 introduces a separate diagnostic module.

- Controlled diagnostic codes.
- Component-specific failure records.
- Human-readable problem descriptions.
- Suggested corrective actions.
- Recovery candidate classification.
- Unknown failures require manual review.
- No arbitrary exception text stored.
- Atomic failure, diagnosis and recovery state.
- Diagnostic history survives application restart.

A recovery candidate is not authorization to repair.
Production handlers must provide verified failure codes.
Automatic repairs, interrupted-worker diagnostics,
resource measurements, command exit-code collection,
log retention and detailed report export remain pending.

## Controlled component recovery

Step 114 introduces separate recovery handlers.

- Recovery requires a recognized diagnostic reason.
- Only registered eligible repair handlers are used.
- Fresh preflight is required before every attempt.
- Retry reservations persist across restarts.
- Maximum two attempts per operation.
- Failed repairs stop and require fresh review.
- Successful repair must be explicitly verified.
- Verified repairs are not repeated automatically.
- Raw exception text is excluded from records.
- Concurrent execution is blocked.

Repair verification does not establish installation
completion or authorize continuation.

Production repair handlers, durable recovery-attempt
reconciliation after worker interruption, explicit
retry approval, interrupted-stage verification,
and safe continuation remain pending.

## Persistent installation plans

Step 115 introduces validated installation plans
and an internal planned-installation entry point.

- Fixed component ordering.
- Explicit optional Filen and Tailscale selection.
- Validated USB folder and backup destination.
- Installation package checksum recorded.
- Plan bound to a queued core installation.
- Existing plans cannot be overwritten via the API.
- Plan survives application restart.
- Stored plan consistency checked before execution.
- Missing component handlers block execution.
- No credentials stored in installation plans.

The package checksum is an identity reference,
not yet authenticated release verification.

The existing coordinator remains internal and
must not be exposed as a remote privileged API.

Component sequencing is provisional. Tailscale
authentication and Funnel exposure require separate
authorization. Boot changes require a verified
reboot boundary before USB provisioning.

Real production handlers, package transfer,
authenticated authorization, persistent systemd
execution and stage continuation remain pending.

## Installation package integrity

Step 116 introduces streaming package verification.

- Expected package size checked.
- SHA-256 checksum verified.
- Incomplete and corrupted packages rejected.
- Symbolic links and hardlinks rejected.
- Unsafe file permissions rejected.
- File modification during verification detected.
- File replacement during verification detected.
- Bounded 256 KiB streaming read buffer.
- Maximum package size of 512 MiB.
- Structured diagnostic failures.
- No package execution.

Verification requires an independently trusted
expected checksum and size.

Checksum verification alone does not authenticate
a software publisher.

Production package transfer, authenticated release
manifests, protected staging custody, and binding
the verified artifact to actual execution remain
pending.

No operational Raspberry Pi changes.

## Protected installation package staging

Step 117 introduces private package custody.

- Private owner-only staging directory.
- Exclusive staging lock.
- Streaming package copies.
- Size and checksum verification before publication.
- Atomic publication of verified packages.
- Read-only permissions on staged artifacts.
- Existing verified artifacts can be reused.
- Corrupted staged artifacts are not overwritten.
- Incoming file changes cannot alter staged copies.
- Persistent staged-package verification.
- No package execution.

The production staging directory must be root-owned
with trusted parent directories.

Read-only permissions do not prevent modification
by root or the owning administrator.

Abrupt process termination may leave temporary
incoming artifacts requiring controlled cleanup.

Authenticated release manifests, SSH file transfer,
production administrator authorization and binding
staged artifacts to execution remain pending.

No operational Raspberry Pi changes.

## Desktop and headless operating environments

Owner requirement introduced after Step 117.

One unified CloudStick installer shall support:

- Preserve existing environment (default).
- Desktop mode.
- Headless mode.
- Remote SSH management in either environment.
- Independent USB, website, Filen and Tailscale services.
- Detection of installed graphical environments.
- Separate boot-target and runtime-state reporting.
- Resource assessment in both environments.
- Safe mode switching through maintenance management.
- Explicit authorization for environment changes.
- Preservation of files and configuration.
- Verified rollback of supported mode changes.
- No automatic removal of desktop packages.
- No automatic reboot without an approved safe boundary.

Step 118 implements persistent operating-mode
selection and read-only environment policy.

Installation plan schema is now version 2.
Version 1 plans require review instead of silent
migration or execution.

Desktop installation, actual environment detection,
graphical mode switching, runtime verification,
service independence qualification, GUI selection,
resource thresholds and rollback integration remain
pending.

No operating system configuration changes performed.

## Remote Raspberry Pi management

Owner requirement introduced after Step 118.

CloudStick Direct Manager shall support ongoing
management of registered Raspberry Pi devices.

### Read-only management
- CPU, temperature, memory and storage monitoring.
- System uptime and operating environment.
- CloudStick component status.
- Service and installation diagnostics.
- Sanitized diagnostic report export.
- Software version and update availability.

### Authorized management
- Private SSH terminal.
- Protected remote file management.
- Component-specific service controls.
- Desktop and headless mode switching.
- Private remote desktop access where supported.
- CloudStick and operating system updates.
- Controlled reboot and shutdown.
- Configuration and system backup.
- Verified restore and rollback.
- Safe network management.

### Safety requirements
- Private registered-device access.
- No public administrative endpoints.
- No arbitrary privileged command API.
- Explicit authorization for disruptive operations.
- USB safety verification before disruptive actions.
- Network lockout prevention.
- No patient information in diagnostic reports.
- No automatic deletion of USB files.

Step 119 implements the read-only system monitoring
probe and registered SSH integration.

Actual local Linux measurements are tested.
Remote transport tests use synthetic responses.

The default boot target does not prove that a desktop
session is currently running. Service state does not
prove application health. Additional CloudStick
service inventory and Filen-specific verification
remain required.

SSH output limits currently apply after capture.
Production streaming output bounds remain pending.

No privileged operations or operational Pi changes.

## Local and private Tailscale connection routes

Step 120 introduces persistent alternate addresses
for registered devices.

- Local-only connection mode.
- Private Tailscale-only connection mode.
- Automatic local-first connection selection.
- Bounded alternate-route fallback.
- Same pinned SSH identity across routes.
- No fallback after authentication or identity failure.
- Persistent alternate endpoint registration.
- No public Funnel administration endpoints.
- No additional VPN implementation.

Automatic fallback is restricted to read-only probes.
Mutating operations must use operation identities
and reconciliation rather than blind retransmission.

Tailscale IPv4 range and MagicDNS name validation
do not prove actual tailnet membership or routing.

Actual Tailscale peer discovery, route verification,
GUI integration, private network policy verification,
and physical connectivity testing remain pending.

Tailscale must be connected and authorized on both
ends for the intended private management workflow.

No operational Raspberry Pi changes.

## Step 121 independent audit corrections

Pullfrog run: 48228300963
Reviewed commit:
8b8b8beffa295ddc0cdc98048a2b6dc7ebb8ff46

Pullfrog reported:
- No confirmed critical defects.
- No confirmed high-severity defects.
- Three medium findings.
- Five low findings.
- Two major implementation blockers.
- 200 manager and agent tests passed.

Corrections in Step 121:
- M6.1: Reconcile the exact audited provisioner hash.
- Preserve original export provenance.
- M6.2: Lazy graphical imports and explicit
  integration capability reporting.
- M6.3: Portable synthetic stat_result fixtures.
- Add provenance and backup catalog regressions
  to consolidated installer checks.
- Preserve strict full-suite execution option.

Python 3.14 independent requalification remains
required if the development laptop uses an older
Python version.

The headless test path is not physical headless
Raspberry Pi installation qualification.

Production integration, safe recovery continuation,
low-severity findings, authenticated releases,
and physical qualification remain pending.

No production application payloads changed.
No operational Raspberry Pi changes.

## Step 122 audit and recovery safeguards

- L7.1: Normalize package staging lock contention
  using a dedicated STAGING_BUSY diagnostic.
- L7.2: Represent unavailable uptime as null
  rather than an incorrect zero measurement.
- L7.3: Use a public registered-device inspection
  interface across local and alternate routes.
- L7.4: Recheck registry directory and database
  metadata before each SQLite connection.
- Remove the misleading recovery iteration loop.
- Block automatic repair repetition after an
  interrupted reservation or repair execution.
- Nine additional focused regression tests.

Remaining limitations:

Metadata rechecks reduce risk but do not fully
eliminate same-user filesystem TOCTOU races.

Completed failed repair attempts still require
a future production authorization boundary
before another corrective attempt.

Recovery continuation is not yet implemented.

Desktop/headless memory admission thresholds
(L7.5) require actual resource measurements.

Production installation and authenticated release
integration remain pending.

No operational Raspberry Pi changes.

# Experimental manual Filen runtime contract

Current automatic USB backup uses the independent native service described in
[FILEN-AUTOMATIC-BACKUP.md](FILEN-AUTOMATIC-BACKUP.md). This document covers the
separate manual website connector source candidate, which was not deployed as
part of the automatic-service setup. Its disabled/runtime statements apply to
that candidate, not to the owner-enabled native service.

This source contract does not provision a runtime. Default absence disables backup.
The administrator must separately provision the existing fixed binary, native auth
and directories; no browser field admits a provider or qualifies the machine.

`/var/lib/cloudstick-filen/manual-filen.json` remains service-owned0600,
schema1 with exactly enabled(bool), binary_sha256(lowercase SHA256), destination
(relative known preexisting backup root), schema_version(1). Runtime policy is
`manual-filen-runtime.json` in the same private0700 StateDirectory: root-owned0444,
regular single-link file, no symlinks. Its exact fields are schema_version(1),
binary_sha256(the same trusted binary), environment(`local-qualified` or
`target-qualified`), qualification_id(1–80 ASCII letters/digits/underscore/hyphen),
machine_id_sha256(SHA256 of this machine's /etc/machine-id), max_job_bytes(integer
1 through134217728). These are administrator attestations backed by retained exact
environment evidence, never evidence inferred from file presence. A permissive byte
cap is not a RAM qualification. Use a tiny qualified cap for local fixture trials.
A target policy must only be provisioned after separately approved target tests.

The fixed native config `/var/lib/cloudstick-filen/filen/config`, its parent,
StateDirectory, and exclusive cwd/HOME `filen/home` must be service-owned0700.
HOME/config, HOME/cache and HOME/data must also preexist service-owned0700.
Explicit native auth is only config/filen-cli-auth-config.txt, service-owned0600;
only metadata is inspected. No missing HOME fallback or directory creation occurs.
All components are opened without following symlinks. Binary ancestors must be
root-owned and not group/world writable; the fixed binary must be root-owned,
single-link, not group/world writable, hash-matching, at most128MiB. Provisioning,
credential copying and privileged ownership changes are outside this source task.

Children get only HOME and fixed XDG_CONFIG_HOME/CACHE_HOME/DATA_HOME, with empty
credential/DBus environment, exclusive cwd, explicit auth/config paths, no prompts,
updates or log file. Fixed concurrency1 and4MiB native IO budget do not bound RSS.
No host keyring, OAuth/token engine or alternative account lookup is introduced.
Session responses perform no native probe: configured-unchecked is not connected.
last_native_preflight is a process-local timestamp of the last successful bounded
root listing, not current connectivity, transfer success or persistent target proof.
Each durable async job rechecks root before transfer. Failed preflight fails the job.

Only selected-path ancestors inside the configured known root are listed, never
account root/search/recursive inventory. Each successful JSON listing is at most
64KiB/256members/20seconds; at most640 listings/job and600seconds cooperative job
budget. Names/UUID/type/file size and duplicate keys/casefold collisions are guarded.
Absence derives only from successful listing of an existing parent; failures fail
closed. Native upload creates missing branches. Fresh postchecks require exact
folder/member spelling, type and file size after counted hash readback. Other account
writers can race these checks; no atomic account snapshot is claimed. Destination
only files are untouched. No previous version, rollback, skip, sync/delete/share or
restore guarantee. Helper never stages a complete source or ZIP; native internals
and large-file staging remain unqualified.

Before target policy/deployment: approve exact target architecture/binary/auth/HOME
provisioning, qualify the unchanged ProtectHome/ProtectSystem/PrivateTmp/MemoryMax64M
unit with combined service/native resource evidence and generated data, test bounded
list/upload/readback/preflight failures, persistence/unknown-outcome/cancel, and set
max_job_bytes only to demonstrated limits. Laptop628-byte native success and20024KiB
native-only RSS do not establish Pi/ARM,128MiB or64M service acceptance. No Pi install,
service restart, credentials, cloud operation or policy file was authorized here.

## Owner-provided Pi compatibility and installation sequence

Owner terminal output received after the source review reports aarch64,64-bit
user space and Python3.13.5. This matches the retained statically linked AArch64
Filen asset at the architecture level. The client has not yet run on the Pi.
Displayed available RAM191MiB and root free31GiB are point-in-time owner readings;
measurement time was not supplied. They are not current health or combined-service
memory qualification. The service reports MemoryMax67108864, unchanged sandbox
settings and an existing service account. StateDirectory is unset; the reported
0755 StateDirectoryMode is a systemd setting, not an observed directory permission.

The focused installation plan is:

1. Freeze accepted application commit39a960a and the already retained ARM64 client.
   Prepare an owner-run command package in the working SSH terminal; no further
   custom SSH resolver development or metadata inventory. Preserve current source,
   modes, private settings and service configuration with verified restore copies.
   Refuse unexpected files/links or unpreserved dependencies before replacement.
2. Install the two reviewed connector payloads with their required integrity records
   and fixed root-owned native binary. Add only StateDirectory=cloudstick-filen
   and StateDirectoryMode=0700 to the existing unit configuration. Preserve other
   sandbox directives and the64MiB limit; exact file paths and service actions must
   be listed in the separately approved execution package.
3. Provision the private service-owned HOME/config directories and existing account
   authentication through an owner-controlled secret-safe handoff. Never put auth
   contents in chat, logs, source or GitHub. Preserve existing maintenance auth and
   settings; absent/unexpected state is a stop, not permission to overwrite it.
4. Qualify the ARM client and the combined service with generated data and a private
   test destination, including exact checksum readback, memory and failure handling.
   Keep production uploads disabled and do not claim a target-qualified policy until
   the required target evidence exists. No real reports or USB image writes.
5. After successful target qualification, install only the demonstrated bounded
   runtime policy and test the actual button. A failure keeps uploads disabled and
   uses the approved restore procedure. No silent limit increases, repair loops,
   broad cloud operations, scheduling or folder mirroring.

This is the installation sequence, not execution authorization or an executable
deployment package. Exact installation/test/rollback commands require independent
review and separate owner approval. No Pi file or service has changed in this phase.


## Isolated Filen state correction (local candidate)

Owner-approved CD-FILEN-STATE-ISOLATION-20261208-R1 isolates all new Filen/manual preferences, jobs, policy, config and HOME under /var/lib/cloudstick-filen. Existing root-owned maintenance state is outside this installation: no read, migration or permission change. Only the four path constants and StateDirectory name change; schema, ownership checks, sandbox and64MiB limit remain. A new manual package corrects the exact historical maintenance baseline to PR4 and reuses the staged native asset. Independent confirmation is pending; no source/service install, credentials or target qualification occurred. Uploads remain disabled.


## Optional supplied auditor assessment

The supplied auditor was independently statically assessed and left unselected as supplied. Its3fixed anchors,79declared evidence pairs,16code files and3body comparisons match; strict full-folder coverage excludes72generated files/25directories. Git2.43 lacks its required flag, and its historical source contract no longer describes the authorized published checkout. Three whole-document accepted hashes were withheld;57tests remain external reports. No auditor execution or environment/source/package/Pi changes. Existing manual installation acceptance is preserved; this optional assessment does not block those instructions.

Artifact identity: b220b9afaf6365b64766430e8a8858f84c46ab604780f62efb21bff5b542d5bf. This record is a compatibility decision, not a security certification or new installer defect. Do not change the real source index or accepted hashes simply to satisfy its historical snapshot checks.

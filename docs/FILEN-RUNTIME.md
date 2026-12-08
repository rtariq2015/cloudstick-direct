# Experimental manual Filen runtime contract

This source contract does not provision a runtime. Default absence disables backup.
The administrator must separately provision the existing fixed binary, native auth
and directories; no browser field admits a provider or qualifies the machine.

`/var/lib/cloudstick-maintenance/manual-filen.json` remains service-owned0600,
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

The fixed native config `/var/lib/cloudstick-maintenance/filen/config`, its parent,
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

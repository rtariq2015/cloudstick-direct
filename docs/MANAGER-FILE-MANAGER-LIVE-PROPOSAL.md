# Proposed read-only SFTP qualification — Step 148B-2

**Not executed. Separate explicit owner approval is required.** Local synthetic
qualification and independent acceptance must finish before this proposal is used.
This proposal authorizes no connection by itself and no remote mutation.

Use the existing registered device, independently pinned SSH identity, existing
loaded key and explicit private Tailscale route. Launch with the verified-agent
Manager launcher. Do not recover another agent, load keys, change authentication,
fall back to LAN or retry a failed connection.

Before approval, bind one exact owner-confirmed directory containing only existing
synthetic, non-sensitive test files. Bind at most three regular files, each no more
than 1 MiB and at most 2 MiB in total. One file may be empty and another may contain
spaces or Unicode in its name. The owner must confirm these names and provide the
expected SHA256 values through the existing trusted channel. If suitable files do
not already exist, stop: creating or staging them remotely is outside this read-only
proposal. Never choose patient files, private QA reports or credentials.

The corrected Files page requires the explicit **Start folder** before connecting.
Set it to the exact later-approved synthetic directory. The first listing uses
only that captured path; missing/denied folders never fall back to home/root/parent.
No automatic home-directory contents listing approval is needed for this corrected
flow. Existing backend home REALPATH/path-component metadata remains for policy;
that does not enumerate directory contents. Bind the reviewed corrected Manager
commit in the later live approval. The correction grants no connection or creation
authority. See [correction evidence](MANAGER-FILE-MANAGER-INITIAL-DIRECTORY.json).

Use one explicit SFTP connection, at most two minutes from transport start, with no
reconnect or route/authentication fallback. Keep remote access read-only throughout.
After the approved initial listing, navigate to the approved test directory and
refresh once. The client accepts at most 2,048 names per reply and up to 2,050 accumulated
non-dot entries across replies, with bounded protocol packets. Transfer manifests
remain limited to 2,048 entries. SFTP v3 has no requested-entry-count argument. Inspect
type/size/mtime/permissions and select only the approved files. Refuse transfer
confirmation if the plan exceeds the approved three files or byte limits.
Download them into a newly created mode-0700 disposable local laptop directory
under trusted, non-other-writable ancestors outside application/configuration
paths. No existing laptop permissions are changed. Permit no
overwrite of an existing local file. Compare actual lengths and local SHA256 with
the independently supplied expectations. If the source observation changes or the
expected values disagree, stop and retain only a sanitized failure result.

Verify actual queue progress, completion labels, file contents against the synthetic
expectations, normal disconnect and owned-process/helper/trust cleanup. Record only
sanitized counts, timing and outcomes. A local hash and stable remote metadata alone
do not prove a remote snapshot or authoritative server checksum.

Do not authorize a writable workspace or exercise upload, mkdir, rename, delete,
permission changes, remote shell commands, server configuration, file transfer to
the Pi, mounts/remounts, USB backing images, scanner storage, Filen or the website.
No sudo, installation, service restart, network/key/credential change or privileged
read. SFTP/SSH may produce normal server accounting or access-time updates; no
configuration or application-data change is requested.

Stop immediately on identity/authentication/agent failure, unexpected directory or
file content, permission error, timeout, source change, connection interruption or
uncertain cleanup. Do not perform remote repairs or automatically remove a remote
partial file. Partial-download cleanup is local and limited to operation-owned files.

Capture actual Light/Dark Files screenshots only after masking or excluding device
addresses, account names, fingerprints, private paths and unapproved filenames.
Independent review must inspect the sanitized evidence and actual images before
publication. A manager defect must be documented and proposed separately; it grants
no second connection or remote modification.

Exact device/path/file/hash bindings, the explicit initial directory and
the two-minute/one-connection limits must be included in the owner's later
approval. Stop after that qualification; no
subsequent development milestone is included.

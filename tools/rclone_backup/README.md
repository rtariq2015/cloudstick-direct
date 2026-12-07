# Direct ordinary-file backup qualification

Developer-only local fixture proof for CD-DIRECT-RCLONE-LOCAL-20261207-R1.
Run `python3 tools/rclone_backup/qualification.py`; it accepts no source/remote
arguments. Run the existing pytest environment against `tests/test_rclone_backup.py`.
It creates its own temporary source, destination and per-job history, then removes
that fixture. No ZIP, staging/extraction copy, catalogue, database, scheduler,
website endpoint, installer or production adapter is implemented.

Selected semantics: native Rclone `copy`, checksum comparison, one transfer and
one checker, one whole-command pass and one low-level retry. Same-path unchanged
files skip copying; new paths can duplicate identical content. Source deletion
retains destination files. Native `--backup-dir` displaces changed old bytes into
unique job history; unchanged files do not form full snapshots. This is not
global cross-path deduplication. Native local hash checking and separate SHA256
fixture comparisons have distinct evidence; MD5 or size alone is not SHA256 proof.

The observed laptop binary is `/usr/bin/rclone`, v1.60.1-DEV, amd64, existing distro
build. Actual offline help and fixture executions qualify those flags only for
this build/local backend. Neither a production release nor a Pi version is selected.
Google hash availability, fallback, versioning and provider error behavior remain
unqualified; there are no ready-to-run Google commands or credential configuration.

## Required source admission before any future production transfer

An already separately authorized stable read-only source view must cover the
**entire transfer**, with exclusive acquisition and overlap admission established
outside this prototype. The legacy backup executor lines137–220 controls locks,
detach, service masks/recovery and a read-only mount before ZIP creation; Stage04
offline_gate around line545 requires persistent masks, gadget/controller/image
release and no website mount. These source references were supplied in task scope;
neither entrypoint is imported or executed here. They are not direct upload APIs.
Scanner-attached continuous reads, idle/midnight/mtime heuristics and a simultaneous
host-writable filesystem are not qualified stable views. If admission is unavailable,
defer: no ZIP, second full copy, USB-image read or concurrent scanner-read fallback.
No mount, eject, detach, lease or service implementation is included.

Only one qualification process owns each fixture. Admission rejects symbolic and
hard links, special files, overlapping roles and noncanonical traversal before
native invocation; no test reads rejected targets. Bounds: 100 entries, 64KiB total,
eight directory levels, 20 invocations per fixture, 15 seconds per native command.
Native output is small under these fixtures/log settings and checked against32KiB
after capture; this is not a hard streaming-output quota for arbitrary commands.
`subprocess.run` kills and reaps the direct native child on timeout; no child-spawning
hooks are configured. Timeout test is modeled, not provider fault injection. An actual
same-size destination corruption produces a native check error. No automatic retry
wrapper or third attempt is present. Future production retry accounting must retain
attempt/uncertainty records, reconcile uncertain effects before retry and stop at the
authorized limit; this document does not implement that engine.

The minimal child environment allowlists PATH/LANG; config is `/dev/null`, stdin
closed, argv lists and no shell. All native data arguments are absolute owned local
paths. Fixture timing is laptop wall time only, not Zero2W throughput/RAM acceptance.
CloudStick settings/status/source-admission integration remains proposed. The custom
catalogue candidate and its consumed failures remain preserved unused. Current-device
maintenance stays on hold. Independent review and coordinator publication are next;
this proof grants no SSH, Pi, scanner, cloud, merge, deployment or release authority.


## Independent acceptance

Fixed independent review1/2 accepted exact candidate tree9880f40897a8039c36683e8ba903dfff12c37e18. Seventeen independent in-memory checks plus identity/renderer/diff inspection passed; twelve worker pytest cases and three native demo commands are retained separate evidence, not rerun by reviewer. Only bounded local qualification and authorized sanitized draft publication are accepted. Subsequent coordinator edits are factual receipts/status corrections; native harness and tests remain byte-identical. Production safe source, Drive/OAuth, service/timer/website integration and hardware remain unqualified.

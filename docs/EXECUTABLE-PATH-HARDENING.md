# Focused executable-path candidate

## Owner-approved code draft publication

The owner approved one commit, ordinary branch push and a dedicated draftPR based
on the existing readinessPR6branch, keeping this seventeen-path diff focused.
ActualPRnumber/head/checks are recorded in GitHubmetadata after creation; no self-SHA
or PRnumber is invented at report preparation. No merge, base retarget, installation,
Pi access or installer development is included. Earlier approval-pending text below
is retained preparation history; source/tests/pins are unchanged since acceptance.

## Independent source acceptance

Review1/2 accepted exact17path tree a93c987162be42135c8c62aab0becaf9b1cdef62
for requesting separate code-publication approval. Six focused methods passed;
one hostile-PATH fixture was blocked before assertions by the read-only temporary
environment. Worker54distinct passes remain separate retained evidence. All49payload
hashes and requiredpins/originalfield preservation were independently checked.
No blocking scoped finding, no publication/merge/deployment/hardware approval.
Earlier pending-review wording below is preparation history.

CD-EXEC-PATH-HARDENING-20261207-R1 is a local preventive hardening candidate,
based on PR6 commit `b180ee71396d0e8d317c7d0e17466b183fec411e`, on branch
`rtariq2015/executable-path-hardening`. Independent review is pending; code
publication, installation, merge and deployment are not authorized by this work.
The Pi is unchanged. The assessment did not establish ten vulnerabilities or a
deployed exploit. Its original 233 dispositions remain historical evidence.

Only these ten direct process calls change executable selection:

| Assessment IDs | Source under installer/payload/opt | Entry point / original line | Executable |
| --- | --- | --- | --- |
| B022 | cloudstick-guardian/wifi_decision.py | internet_available / 16 | /usr/bin/curl |
| B029 | cloudstick-guardian/wifi_decision.py | main / 97 | /usr/bin/python3 |
| B039, B046, B054 | cloudstick-storage/CloudStick_Storage_Stage04.py | lab_test / 179, stage_test / 347, test04 / 700 | /usr/bin/mountpoint |
| B066 | cloudstick-storage/CloudStick_Storage_Stage07.py | systemd_test / 154 | /usr/bin/systemctl |
| B097 | cloudstick-storage/storage_core.py | lab_test / 388 | /usr/bin/mountpoint |
| B084 | cloudstick-storage/coordinator.py | service_status / 45 | /usr/bin/systemctl |
| B086 | cloudstick-storage/coordinator.py | verify_services_restored / 370 | /usr/bin/findmnt |
| B088 | cloudstick-storage/coordinator.py | verify_services_restored / 388 | /usr/sbin/losetup |

The declared target is Debian13 aarch64, as in INSTALLATION.md and provision.py.
Debian's arm64 Trixie file lists establish the paths for
[curl](https://packages.debian.org/trixie/arm64/curl/filelist),
[Python](https://packages.debian.org/en/trixie/arm64/python3-minimal/filelist),
[mountpoint/findmnt](https://packages.debian.org/trixie/arm64/util-linux/filelist),
[systemctl](https://packages.debian.org/trixie/arm64/systemd/filelist), and
[losetup](https://packages.debian.org/trixie/arm64/mount/filelist).
The [Debian Python policy](https://www.debian.org/doc/packaging-manuals/python-policy/)
also specifies /usr/bin/python3. This validates package layout, not installed Pi
presence, permissions, binary integrity or operational qualification.

There is no inherited-PATH fallback. Arguments, timeouts, exception handling and
return-code decisions are retained, including mountpoint32 and masked-start
nonzero. Missing canonical tools follow the existing unknown/false/error paths;
some entry points propagate exceptions. Absolute paths still rely on trusted
system directories and interpreters. Other dynamic wrappers and env shebangs
remain outside scope: the future installer launch contract must cover them.

Stage04 hashes feed Stage07 and Stage09; core/Stage04/Stage07/Stage09 feed
coordinator. Backup executor pins then feed restoration pins. Only their candidate
hash fields, installer manifest and SOURCE-INVENTORY candidate hashes change.
Original/export/deployed hashes, dated coverage matrices and receipts are retained.
Provisioner bytes and INSTALLER-PROVENANCE remain unchanged. No engine was run to
generate pins; AST literals, JSON and byte hashes suffice.

Validation uses Python3.12.3, pytest9.2.0, Ruff0.17.6, Bandit1.9.4 and Trail0.29.0
from existing installations. Seven focused tests plus47 existing tests passed
(54 distinct tests). The first run had53passes/149subtests; after adding the pin
integrity test, final focused run had7passes/10subtests. No root lab or real
curl/systemctl/findmnt/losetup/mountpoint was executed. Harmless temporary shell
executables demonstrate old basename selection under hostile PATH. AST-isolated
actual call expressions and cleanup/function bodies exercise fixed selection,
nonzero results, timeout/missing errors, no fallback, release guards, masked-start
rejection and restoration mount decisions. Process and HTTP boundaries are mocked;
these are synthetic tests, not hardware acceptance.

The retained environment's Python ran `-B -m pytest -p no:cacheprovider` with
`PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, on
tests/test_executable_paths.py, test_wifi_selection.py, test_wifi_budget.py,
test_stage07_modes.py, test_legacy_operation_lock.py, test_rollback_durability.py,
test_provenance.py, test_installer_stage.py and test_backup_ownership.py.
Final focused rerun selected only test_executable_paths.py.

Read-only Ruff/Bandit selected only the six affected Python payload files
(the five call-site files plus Stage09 pin changes). Ruff40: C40813, I0019,
PLW1510nine, EXE001four, S102three, F401one, BLE001one. Bandit51: B101twenty-one,
B603fourteen, B108seven, B404six, B102three; no B607 or scan errors. These expected
remaining style/import/subprocess/assert/temp/exec diagnostics do not establish
bugs; no unrelated cleanup or suppression was applied. Scanner exit1 records
findings, not a clean pass. This is not a new full233finding audit.

The explicit private development Trail cache indexes this worktree's public
installer/tests/tools only. Structural freshness and coordinator retrieval pass;
optional prose is missing. Consistency check reports no applicable learning
findings; no notes, paid/deep/LSP work, installs or hooks were added. This graph is
separate from the dated partial device reconstruction and cannot prove the
entire Pi indexed. Independent fixed review of the staged candidate is next.

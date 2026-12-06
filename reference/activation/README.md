# CloudStick activation review candidate

This is a source-review package, not a production installer. Do not execute the live orchestration functions or expose them through a web route. The only CLI in activation_review.py refuses execution. Existing backup and restore releases remain unchanged.

- activation_layout.py rehearses atomic switching and journal recovery solely in private disposable /var/tmp/cloudstick-switch-lab-* directories.
- activation_review.py contains a draft local-only activation orchestration using the existing backup executor, maintenance locks, service snapshots, offline gate and storage-core exchange. Its functions require a future reviewed caller enforcing physical console authorization, the persistent operation lock, pinned dependencies and a successful qualified backup/candidate. It has no such caller yet.
- test_activation.py exercises actual renameat2 exchange on temporary files, including interruption before and after exchange, idempotent recovery, unknown layout and rollback collision refusal. It also tests the review candidate's layout finalization decision. It does NOT test production service orchestration, FAT32 reconstruction, abrupt power loss or actual hardware.

Test command (from this directory):
```
(umask 077; python3 -B test_activation.py /opt/cloudstick-storage/storage_core.py)
```
The storage core used for development has SHA-256 d5a44381ed4398aee77e54bbda711653425b19b194148ecbc5c3440ef60963da.

Remaining activation work: independent review and simulated service-transition coverage; qualify actual local backup and 16 GiB reconstruction; implement pinned local CLI and transaction dispatch for both backup and restore kinds (including the existing backup executor's handling of completed restore journals); qualify service recovery and interrupted operation on hardware. No remote privilege expansion. Do not replace the live USB before these gates.

The original image is retained after a successful exchange. Recovery never initiates a switch if the exchange has not occurred. No backups are deleted.

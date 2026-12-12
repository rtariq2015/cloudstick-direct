# Step 123 - Application reconciliation

Baseline commit: 7b7f423

## Scope

Offline source audit only. No live Pi access.
This report does not establish complete deployed
application equivalence or installation readiness.

## Inventory results

- Original selected source entries: 49
- Installer payload entries: 47
- Verified payload checksums: 47
- Python payload modules: 25
- Systemd services, timers and sockets: 12
- Intentionally retired entries: 2

## Component evidence

| Component | Source evidence |
|---|---|
| Website payload | Present |
| USB gadget service | Present |
| USB refresh service | Present |
| USB refresh timer | Present |
| Guardian service | Present |
| Maintenance service | Present |
| Desktop controller | Present |
| Wi-Fi controller | Present |
| Storage manager | Present |
| Clock recovery | Present |
| Native Filen source | Present |
| Native Filen backup mode | Present |
| Filen debounce configuration | Present |
| Filen periodic scan configuration | Present |
| Filen deployment reference | Present |

Presence does not establish runtime health.
Filen string checks are preliminary evidence only.

## Retired source entries

- `opt/cloudstick-storage/backup_manager.py`
- `opt/cloudstick-storage/compressed_recovery.py`

## Payload service inventory

- `etc/systemd/system/cloudstick-backup-status.service`
- `etc/systemd/system/cloudstick-backup-status.timer`
- `etc/systemd/system/cloudstick-clock.service`
- `etc/systemd/system/cloudstick-clock.timer`
- `etc/systemd/system/cloudstick-direct-refresh.service`
- `etc/systemd/system/cloudstick-direct-refresh.timer`
- `etc/systemd/system/cloudstick-direct-ui.service`
- `etc/systemd/system/cloudstick-gadget.service`
- `etc/systemd/system/cloudstick-guardian.service`
- `etc/systemd/system/cloudstick-guardian.timer`
- `etc/systemd/system/cloudstick-maintenance.service`
- `etc/systemd/system/cloudstick-maintenance.socket`

## Declared installer package dependencies

- `ca-certificates`
- `curl`
- `dosfstools`
- `gpg`
- `kmod`
- `mount`
- `mtools`
- `network-manager`
- `passwd`
- `procps`
- `python3`
- `python3-requests`
- `python3-tk`
- `rsync`
- `systemd`
- `tailscale`
- `util-linux`
- `zstd`

These are source-declared dependencies,
not an inventory of the running Pi.

## Static Python imports

- `argparse`: 8 import references
- `base64`: 1 import references
- `candidate_core`: 1 import references
- `contextlib`: 9 import references
- `ctypes`: 1 import references
- `datetime`: 5 import references
- `email`: 1 import references
- `fcntl`: 5 import references
- `hashlib`: 15 import references
- `hmac`: 2 import references
- `html`: 1 import references
- `http`: 1 import references
- `importlib`: 1 import references
- `io`: 1 import references
- `json`: 30 import references
- `os`: 20 import references
- `pathlib`: 23 import references
- `re`: 9 import references
- `restore_candidate`: 1 import references
- `runpy`: 8 import references
- `secrets`: 1 import references
- `select`: 1 import references
- `shutil`: 11 import references
- `socket`: 3 import references
- `stat`: 11 import references
- `struct`: 2 import references
- `subprocess`: 17 import references
- `sys`: 10 import references
- `tempfile`: 13 import references
- `threading`: 2 import references
- `time`: 14 import references
- `traceback`: 2 import references
- `types`: 4 import references
- `unittest`: 6 import references
- `urllib`: 10 import references
- `uuid`: 6 import references
- `zipfile`: 5 import references

Static imports include standard-library,
local and third-party modules. They do not
establish complete runtime dependencies.

## Remaining reconciliation requirements

- Compare actual installed package versions.
- Compare deployed scripts and configurations.
- Inventory previously unreadable protected files.
- Classify previously unidentified entries.
- Compare enabled services and timers.
- Verify native Filen service configuration.
- Preserve Filen authentication and native state.
- Resolve desktop/headless package requirements.
- Verify the installer package includes the new
  manager and agent modules.
- Establish actual component execution interfaces.

No credentials, patient files or live device
information were collected by this audit.

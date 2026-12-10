# Qt graphical file manager — Step 148B-2

Files adds local/remote browsing and controlled SFTP transfers to the existing Qt
Manager. Qualification uses disposable local servers and synthetic files. No
working Raspberry Pi is contacted during development. Final results and review
state are in [the structured report](MANAGER-FILE-MANAGER.json).

## Connecting and browsing

Open **Files**, select a registered device, an explicit **local** or **tailscale**
route, and **SSH key** or **Password**. Enter the full remote **Start folder**
path, then choose **Connect**. Blank, relative or non-normalized paths are refused
before any connection. The folder is not saved to preferences or the registry. Existing OpenSSH
verifies the independently registered host identity; unknown or changed identities
are refused. There is no automatic route fallback or reconnect. Password entry
uses the separate masked helper; passwords are not saved.

The left pane shows laptop files; the right shows the selected device. Remote
access starts read-only and initially lists only the explicitly chosen folder.
A missing or denied folder gives an empty pane and safe error; no automatic home,
parent, root or route fallback occurs. Changing devices clears the editable path.
Use the address bar, Back, Forward, Parent or Refresh. Choose a sort column,
reverse its order, filter names and use checkboxes for multiple selection.
Rows show actual type, byte size, modification time and permissions. Symlinks,
special files and protected content cannot be transferred.

Use **Disconnect** explicitly. Changing a selector does not redirect an existing
session: the bound device/route remains visible. A new connection clears old
pane/queue context. Other Manager pages retain their existing functionality.

## Transfers and writable workspace

Select remote files/folders and choose **Download selected**. Choose a local
destination outside application/configuration paths, owned by the current user,
with trusted ancestors and no group/other write permissions. A root-owned sticky
ancestor is allowed only through an owned private child. The Manager refuses
unsafe destinations; it does not change their permissions.

For uploads or remote mutations, choose **Authorize private workspace** and approve
the exact server-home `CloudStick-Transfers` directory. This session grant is
separate from connecting. Only that private workspace is writable. Use **Open
workspace**, select local files/folders and choose **Upload selected**. Each
transfer or mutation has a separate confirmation.

The queue reports actual aggregate and entry outcomes, acknowledged bytes, progress,
speed and verification. Recursive transfers preserve empty folders. New files use
0600 and directories 0700; original modes and timestamps are not preserved.
Completed entries remain completed if a later entry fails.

Conflicts require **Keep Both**, **Skip**, or confirmed replacement. Existing
targets remain intact until staged verification succeeds. Remote replacement
requires the OpenSSH atomic-rename extension; otherwise use Keep Both or Skip.
Directories are not merged or overwritten. Rename/delete affects one selected
remote entry per confirmation. Delete supports files and empty directories only.
There is no recursive deletion, permission editor, sudo or privilege elevation.

## Integrity, interruption and limits

Uploads read back and SHA-256-check the staged remote copy before commit.
Downloads SHA-256-check a reread of the local staged file and recheck source
metadata. Local commit revalidates trusted parent authority and the owned PART
file's nofollow identity against its open descriptor. Foreign substituted files
are preserved and never reported as verified completion.

These checks do not provide an authoritative server checksum, remote snapshot,
crash durability or atomic compare-and-swap. Remote path checks assume cooperative
use of the same account; they are not a server sandbox against malicious concurrent
changes by that account.

**Cancel** stops the selected queued or active batch. Protocol interruption closes
the owned connection. Identifiable owned partials are removed where safe; a lost
remote commit acknowledgement is **unknown**. A remote partial can remain after a
poisoned connection. There is no automatic resume, retry or reconnect. Review the
outcome before a fresh explicit action.

Limits: transfer manifests contain at most 2,048 entries, depth 16 and 64 GiB
per plan. Remote directory listings can accumulate up to 2,050 non-dot entries
across replies, with at most 2,048 names per reply. Bounded packets/queues and
32 KiB chunks are used. The policy ceiling is not a tested performance guarantee. Password
sessions are conservatively serialized with monitoring and Terminal; the helper
requires authenticated X11/Xwayland.

USB backing images, scanner storage, application/configuration and system paths
remain unwritable. `/mnt/cloudstick_ro` is a remote download source only, without
mount changes or snapshot guarantees. Filen, website, USB architecture and global
laptop configuration are unchanged.

## Runtime and launch

Paramiko's structured SFTP client runs over the existing strict OpenSSH subsystem
stream. Product code does not use Paramiko SSHClient/Transport for authentication.
No separate service, public endpoint or container is installed. Seven owner-approved
pinned binary wheels were installed in the backed-up isolated Manager runtime.
See [dependency provenance](MANAGER-FILE-MANAGER-DEPENDENCIES.json) and
[hash-pinned requirements](../installer/manager/requirements-sftp.txt).

```sh
cd ~/orca/workspaces/cloudstick-direct/unified-installer
/home/home/orca/projects/cloudstick-direct-coordination/qt-ui-comparison-20261210/runtime/bin/python -B tools/launch_manager.py
```

The launcher checks the registered agent; it does not load keys or repair
authentication. Screenshots show actual synthetic local Qt/SFTP sessions.
Physical Android interaction and actual Pi SFTP remain unqualified. The
[separate read-only live proposal](MANAGER-FILE-MANAGER-LIVE-PROPOSAL.md)
requires later explicit owner approval. Stop after Step 148B-2 publication.

Initial-folder correction evidence: [qualification report](MANAGER-FILE-MANAGER-INITIAL-DIRECTORY.json). Backend home REALPATH metadata for policy remains unchanged; it does not enumerate home contents.

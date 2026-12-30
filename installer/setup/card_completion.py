"""Read-only completion checks shared by the installed helper and fixed Manager probe."""
import json
import os
import re
import stat
from pathlib import Path


FRESH_RUNTIME = '0.7.1~rc42.16~dev19'
DEV18_RUNTIME = '0.7.1~rc42.16~dev18'
PREVIOUS_RUNTIME = '0.7.1~rc42.16~dev16'
LEGACY_RUNTIME = '0.7.1~rc42.16~dev15'
FRESH_CORE = 'd6c16eac26374634383ca6062f2b10dc8a3dcd7cdfd86015810a10646f94be17'
PREVIOUS_CORE = '4dd7743292eb4494a697db2b6753a67d853eb08d4c45f25050b7d683c79ba4f8'
BRIDGE_RUNTIME = '0.7.1~rc42.16~dev10'
BRIDGE_CORE = 'f6382817cedb2b3e1276a1b8d4290acab739aec800f91d2a2f9bc28edff3d5ca'


def matching_card(version, core):
    """An older updater may have replaced just the two packages."""
    if version not in (BRIDGE_RUNTIME, LEGACY_RUNTIME, PREVIOUS_RUNTIME, DEV18_RUNTIME, FRESH_RUNTIME):
        return core not in (PREVIOUS_CORE, FRESH_CORE)
    # Upgrading the apps keeps the identity of the original commissioned core.
    if core != BRIDGE_CORE and not (
        (version in (DEV18_RUNTIME, FRESH_RUNTIME) and core == FRESH_CORE)
        or (version in (LEGACY_RUNTIME, PREVIOUS_RUNTIME) and core == PREVIOUS_CORE)
    ):
        return False
    path = Path('/usr/share/cloudstick-card/manager.manifest.json')
    for parent in path.parents:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid or info.st_mode & 0o022:
            return False
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid or info.st_nlink != 1
                or info.st_mode & 0o022 or info.st_size > 2048):
            return False
        card = json.load(stream)
    return (isinstance(card, dict) and card.get('version') == version
            and card.get('product') == 'cloudstick-installer'
            and card.get('filename') == f'cloudstick-installer_{version}_all.deb')


def installation_receipt(version):
    path = Path('/var/lib/cloudstick-public-status/installation.json')
    try:
        for parent in reversed(path.parents):
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                return 'unavailable'
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1
                    or info.st_mode & 0o022 or info.st_size > 2048):
                return 'unavailable'
            value = json.load(stream)
        if (type(value) is not dict or set(value) != {'schema','state','core_sha256','account_runtime_version','functional_tests'}
                or type(value['schema']) is not int or value['schema'] != 1 or value['state'] != 'LOCAL_COMMISSIONED'
                or value['core_sha256'] not in (
                    FRESH_CORE, PREVIOUS_CORE,
                    'f6382817cedb2b3e1276a1b8d4290acab739aec800f91d2a2f9bc28edff3d5ca',
                    '1ff71dcd55396be43ec48f9fb9173f938b484a13903649878ea7dddcd9d0d511',
                    '3b2f703c798b8e4f3dd25728b0f14f75a6b462e21e3505040fa3ac93f7af5f06',
                    'a64519d28a8a72d75e3a3d64af32bf655c7435271c1faede9277b062df6ad357',
                    'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575',
                    'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303',
                    'cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791',
                    '9f3750f76ca40b69ffe83ca35d963eda1246f34da7c9ac063d1ee29df7c3d86b')
                or not matching_card(version, value['core_sha256'])
                or (version not in ('0.7.1~rc42.15', BRIDGE_RUNTIME, LEGACY_RUNTIME, PREVIOUS_RUNTIME, DEV18_RUNTIME, FRESH_RUNTIME) and value['core_sha256'] == BRIDGE_CORE)
                or (version not in ('0.7.1~rc42.14', '0.7.1~rc42.15') and value['core_sha256'] == '1ff71dcd55396be43ec48f9fb9173f938b484a13903649878ea7dddcd9d0d511')
                or (version in ('0.7.1~rc42.14', '0.7.1~rc42.15') and value['core_sha256'] not in (
                    'f6382817cedb2b3e1276a1b8d4290acab739aec800f91d2a2f9bc28edff3d5ca',
                    '1ff71dcd55396be43ec48f9fb9173f938b484a13903649878ea7dddcd9d0d511',
                    '3b2f703c798b8e4f3dd25728b0f14f75a6b462e21e3505040fa3ac93f7af5f06',
                    'a64519d28a8a72d75e3a3d64af32bf655c7435271c1faede9277b062df6ad357',
                    'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575',
                    'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303'))
                or (version in ('0.7.1~rc42.12', '0.7.1~rc42.13') and value['core_sha256'] not in (
                    '3b2f703c798b8e4f3dd25728b0f14f75a6b462e21e3505040fa3ac93f7af5f06',
                    'a64519d28a8a72d75e3a3d64af32bf655c7435271c1faede9277b062df6ad357',
                    'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575',
                    'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303'))
                or (version not in ('0.7.1~rc42.12', '0.7.1~rc42.13', '0.7.1~rc42.14', '0.7.1~rc42.15') and value['core_sha256'] == '3b2f703c798b8e4f3dd25728b0f14f75a6b462e21e3505040fa3ac93f7af5f06')
                or (version == '0.7.1~rc42.11' and value['core_sha256'] not in (
                    'a64519d28a8a72d75e3a3d64af32bf655c7435271c1faede9277b062df6ad357',
                    'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575',
                    'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303'))
                or (version not in ('0.7.1~rc42.11', '0.7.1~rc42.12', '0.7.1~rc42.13', '0.7.1~rc42.14', '0.7.1~rc42.15') and value['core_sha256'] == 'a64519d28a8a72d75e3a3d64af32bf655c7435271c1faede9277b062df6ad357')
                or (version == '0.7.1~rc42' and value['core_sha256'] != 'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575')
                or (version in ('0.7.1~rc42.1', '0.7.1~rc42.2', '0.7.1~rc42.3', '0.7.1~rc42.4', '0.7.1~rc42.5', '0.7.1~rc42.5.1', '0.7.1~rc42.5.2', '0.7.1~rc42.6', '0.7.1~rc42.7', '0.7.1~rc42.8', '0.7.1~rc42.9', '0.7.1~rc42.10') and value['core_sha256'] not in (
                    'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303',
                    'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575'))
                or (version not in ('0.7.1~rc42', '0.7.1~rc42.1', '0.7.1~rc42.2', '0.7.1~rc42.3', '0.7.1~rc42.4', '0.7.1~rc42.5', '0.7.1~rc42.5.1', '0.7.1~rc42.5.2', '0.7.1~rc42.6', '0.7.1~rc42.7', '0.7.1~rc42.8', '0.7.1~rc42.9', '0.7.1~rc42.10', '0.7.1~rc42.11', '0.7.1~rc42.12', '0.7.1~rc42.13', '0.7.1~rc42.14', '0.7.1~rc42.15') and value['core_sha256'] == 'c939bf243b01c720435b8ac56ec0ca599206fec45aad555aee880dc3b3d42575')
                or (version.startswith('0.7.1~rc41.') and
                    value['core_sha256'] != 'b7eed55464a505b1ca70d34a133d16c5efe55554c113a69371aa6f7af5f1d303')
                or value['functional_tests'] != 'pending'):
            return 'unavailable'
        return 'recorded' if value['account_runtime_version'] == version and version else 'version-mismatch'
    except (OSError, ValueError, TypeError, RecursionError):
        return 'unavailable'

def first_boot_status(receipt, command):
    unit = command(['/usr/bin/systemctl', 'show', '--no-pager',
                    '--property=LoadState,ActiveState,Result', 'cloudstick-sd-finalize.service'])
    fields = dict(line.split('=', 1) for line in unit.splitlines() if '=' in line)
    loaded = fields.get('LoadState') == 'loaded'
    active = loaded and fields.get('ActiveState') in ('activating', 'active')
    failed = loaded and (fields.get('ActiveState') == 'failed'
                         or fields.get('Result') not in (None, 'success'))
    fallback = 'recovery-required' if failed else 'unavailable'
    path = Path('/var/lib/cs-direct-firstboot-status/status.json')
    # This record precedes SSH changes and survives failed status publication.
    # An unconfirmed rollback takes precedence over other errors.
    try:
        path.with_name('ssh-pending').lstat()
    except FileNotFoundError:
        pending = False
    except OSError:
        return 'ssh-unconfirmed'
    else:
        pending = True
        # A receipt is written before the final marker and SSH cleanup.
        # Only a healthy, still running setup may present this as progress.
        fallback = 'ssh-unconfirmed'
        if not active or fields.get('Result') != 'success' or receipt == 'version-mismatch':
            return fallback
    if receipt == 'version-mismatch':
        return 'recovery-required'
    try:
        for parent in reversed(path.parents):
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                return fallback
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_gid != 0
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o644 or info.st_size > 512):
                return fallback
            value = json.loads(stream.read(513))
    except FileNotFoundError:
        if pending:
            return fallback
        if failed or receipt == 'recorded':
            return 'recovery-required'
        return 'waiting' if active else 'unavailable'
    except (OSError, ValueError, RecursionError):
        return fallback
    required = {'schema', 'phase', 'boot'}
    phases = ('packages', 'commissioning', 'account-runtime', 'completed', 'recovery-required')
    if (type(value) is not dict or not required.issubset(value)
            or type(value['schema']) is not int or value['schema'] != 1
            or value['phase'] not in phases or not isinstance(value['boot'], str)
            or not re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value['boot'])):
        return fallback
    phase = value['phase']
    extra = set(value) - required
    if pending:
        if extra or phase not in ('account-runtime', 'completed'):
            return fallback
        try:
            if Path('/proc/sys/kernel/random/boot_id').read_text().strip() != value['boot']:
                return fallback
        except OSError:
            return fallback
        return 'account-runtime'
    if extra == {'reason'} and phase == 'recovery-required':
        reason = value['reason']
        if reason in ('package-busy', 'package-error', 'ssh-error', 'ssh-unconfirmed'):
            return reason
        return fallback
    waiting = (extra == {'waiting_packages'} and phase in ('packages', 'account-runtime')
               and value['waiting_packages'] is True)
    if extra and not waiting:
        return fallback
    if failed:
        return 'recovery-required'
    if phase == 'completed':
        if (receipt != 'recorded' or not loaded or fields.get('Result') != 'success'
                or fields.get('ActiveState') not in ('active', 'inactive')):
            return 'recovery-required'
        try:
            marker = path.with_name('setup-complete').lstat()
        except OSError:
            return 'recovery-required'
        if not stat.S_ISDIR(marker.st_mode) or marker.st_uid != 0 or marker.st_mode & 0o022:
            return 'recovery-required'
        try:
            path.with_name('guardian-pending').lstat()
        except FileNotFoundError:
            pass
        except OSError:
            return 'recovery-required'
        else:
            return 'account-runtime' if active else 'recovery-required'
        return 'locally-installed'
    if receipt == 'recorded':
        return 'recovery-required'
    if phase == 'recovery-required':
        return phase
    try:
        current_boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        return 'unavailable'
    if current_boot != value['boot']:
        return 'recovery-required'
    if not loaded:
        return 'unavailable'
    if not active:
        return 'recovery-required'
    return 'waiting-packages' if waiting else phase

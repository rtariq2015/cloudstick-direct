"""Assemble/verify inert candidate files; never install or activate a package."""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = json.loads((ROOT / 'installer/product.json').read_text())['debian_version']
APP = Path('usr/lib/cloudstick-installer')
SD_ADMISSION = APP / 'setup/sd-admission.json'
SD_BOOTSTRAP_ADMISSION = APP / 'setup/sd-bootstrap-admission.json'
SD_BOOTSTRAP_FILES = ('sd_firstboot.py', 'sd_install.py', 'sd_target.py', 'sd_provision.py', 'sd_network.py')
SD_CAPTURE = Path('installer/manager/capture_qt_sd_installation.py')
COMPONENTS = ('setup', 'manager', 'agent')
EXECUTABLE_FILES = frozenset({
    APP / 'manager/ssh_askpass.py',
    APP / 'setup/account_askpass.py',
    Path('usr/bin/cloudstick-setup'),
    Path('usr/bin/cloudstick-manager'),
})


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def command(*arguments):
    return subprocess.run(arguments, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, timeout=120, check=True).stdout.strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def original_templates():
    """Manager upgrades must carry the unchanged candidate3 inert payload.

    The development sources diverge from the admitted core.
    Read only the original public templates and manifest from the pinned
    archive. Never install it, extract paths or run any archive member.
    """
    package = ROOT / 'tests/fixtures/cloudstick-installer_0.6.0+candidate3_all.deb'
    require(package.is_file() and not package.is_symlink() and package.stat().st_size == 348340,
            'Original public package required')
    raw = package.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == 'cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791',
            'Original package checksum mismatch')
    data = subprocess.run(['/usr/bin/dpkg-deb', '--fsys-tarfile', '-'], input=raw,
                          stdout=subprocess.PIPE, check=True, timeout=30).stdout
    paths = ['manifest.json'] + ['payload/opt/cloudstick-guardian/' + name
                                for name in ('guardian.py', 'wifi_controller.py', 'wifi_selection.py')]
    paths.extend(['payload/opt/cloudstick-storage/restore-release-v1/restore_candidate.py', 'payload/home/pi/cloudstick-direct-v2/server.py', 'payload/etc/systemd/system/cloudstick-direct-ui.service'])
    # Only the fresh core installs the persistent website recovery service.
    paths.extend(['payload/etc/systemd/system/cloudstick-maintenance.service',
                  'payload/opt/cloudstick-maintenance/server.py'])
    # The new inventory publisher is delivered only by the fresh core.
    # Keep Manager upgrades byte-identical to the approved inert templates.
    paths.extend(['payload/etc/systemd/system/cloudstick-backup-status.service',
                  'payload/opt/cloudstick-storage/publish_backup_status.py',
                  'payload/opt/cloudstick-guardian/storage_manager.py'])
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as archive:
        return {APP / path: archive.extractfile('./' + str(APP / path)).read() for path in paths}


def package_manifest():
    return json.loads(original_templates()[APP / 'manifest.json'])


def source_inventory(root=ROOT):
    """Collect current product sources/resources, never arbitrary component state.

    New Python modules and QML/terminal assets are included dynamically. Symlinks
    are rejected; private/unknown files outside these classes stay excluded.
    """
    paths = {Path('installer') / name for name in ('install.py', 'provision.py', 'manifest.json', 'product.json')}
    manifest = json.loads((root / 'installer/manifest.json').read_text())
    paths.update(Path('installer/payload') / name for name in manifest)
    paths.update(Path('tools') / name for name in ('ssh_context.py', 'launch_manager.py'))
    for component in COMPONENTS:
        base = root / 'installer' / component
        for source in base.rglob('*'):
            relative = source.relative_to(base)
            if source.relative_to(root) == SD_CAPTURE:
                # Synthetic UI capture depends on deliberately excluded test modules.
                continue
            if any(part.startswith(('.', 'test_')) or part == '__pycache__' or part in
                   {'tests', 'fixtures', 'build', 'dist', 'node_modules', 'history',
                    'private', 'state', 'cache', 'keys', 'credentials',
                    'Lite', 'BackupHub', 'obsolete'} for part in relative.parts):
                continue
            if source.is_dir():
                continue
            name = source.name
            if ('fixture' in name.lower() or name.lower() in
                    {'credentials.py', 'private_state.py', 'history.py', 'lite.py', 'backuphub.py'}):
                continue
            python = source.suffix == '.py'
            requirements = (len(relative.parts) == 1 and name.startswith('requirements')
                            and source.suffix in {'.txt', '.lock'})
            resource = (component == 'manager' and (
                (relative.parts[0] == 'qml' and (source.suffix in {'.qml', '.js', '.svg', '.png'} or relative.as_posix() == 'qml/ui/icons/LICENSE-MIT'))
                or (relative.parts[0] == 'terminal_assets' and
                    (source.suffix in {'.html', '.css', '.js'} or
                     name in {'LICENSE', 'ASSET-MANIFEST.json'}))))
            if python or requirements or resource or (component == 'setup' and name == 'PROGRESS.md'):
                paths.add(source.relative_to(root))
    for path in paths:
        require(not path.is_absolute() and '..' not in path.parts, 'Unsafe source name')
        require(all(not parent.is_symlink() for parent in (root / path, *(root / path).parents)),
                'Symlink in selected source')
        require((root / path).is_file(), 'Missing selected source: ' + str(path))
    return sorted(paths)


def installed_path(relative):
    return APP / (relative.relative_to('installer')
                  if relative.is_relative_to('installer') else relative)


DESKTOP_DEPS = ('python3 (>= 3.12), python3 (<< 3.13), python3-tk, openssh-client, ca-certificates, '
                'libgl1, libegl1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, '
                'libxcb-shape0, libxcb-xinerama0, libxcb-render-util0, libxcb-randr0, libxcb-sync1, '
                'libxcb-xfixes0, libfontconfig1, libdbus-1-3, libx11-xcb1, udisks2')


def generated_files(version, desktop=False):
    return {
        Path('DEBIAN/control'): f'''Package: cloudstick-installer
Version: {version}
Section: utils
Priority: optional
Architecture: {'amd64' if desktop else 'all'}
Depends: {DESKTOP_DEPS if desktop else 'python3, openssh-client'}
Maintainer: CloudStick Direct Project
Description: CloudStick Direct unified installer candidate
 Inert original payload, setup and Manager sources. The Linux desktop
 edition offers graphical setup of verified components on first launch.
 No automatic activation. Production use and hardware remain unqualified.
''',
        Path('usr/bin/cloudstick-setup'): '''#!/bin/sh
exec /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/setup_entry.py "$@"
''',
        Path('usr/bin/cloudstick-manager'): '''#!/bin/sh
exec /usr/bin/python3 -I -B /usr/lib/cloudstick-installer/manager_launcher.py "$@"
''',
        **{Path(f'usr/share/applications/cloudstick-{name}.desktop'): f'''[Desktop Entry]
Name=CloudStick Direct {title}
Comment=CloudStick Direct candidate
Exec=/usr/bin/cloudstick-{'manager --installation' if name == 'setup' else 'manager'}
Icon=drive-removable-media
Terminal=false
Type=Application
Categories=System;Settings;
StartupNotify=true
''' for name, title in (('setup', 'Setup'), ('manager', 'Manager'))},
    }


def extra_sources():
    recovery = ROOT / 'device/usb-recovery'
    monitor = {}
    for name in ('usb_watch.py', 'cloudstick-usb-watch.service'):
        source = recovery / name
        require(source.is_file() and source.resolve() == source, 'Unsafe USB monitor source')
        monitor[APP / 'usb-recovery' / name] = source
    backup = ROOT / 'device/cloudstick-os/backup'
    for name in ('protection.py', 'filen_transport.py', 'worker.py', 'source.py'):
        source = backup / name
        require(source.is_file() and source.resolve() == source, 'Unsafe backup source')
        monitor[APP / 'setup/protected' / name] = source
    return {
        **monitor,
        APP / 'setup_entry.py': ROOT / 'installer/packaging/setup_entry.py',
        APP / 'manager_launcher.py': ROOT / 'installer/packaging/manager_launcher.py',
        APP / 'systemd-reference/cloudstick-preflight@.service':
            ROOT / 'installer/packaging/systemd/cloudstick-preflight@.service',
    }


def validate_version(version):
    require(re.fullmatch(r'[0-9][0-9A-Za-z.+~:-]{0,79}', version), 'Invalid bounded version')
    command('dpkg', '--validate-version', version)


def packaged_template(installed, version):
    """Keep receipt validation tied to the selected fresh card kit."""
    if version == '0.7.1~rc42.16~dev21' and installed == APP / 'setup/card_completion.py':
        source = (ROOT / 'installer/setup/card_completion.py').read_bytes()
        pin = b"FRESH_RUNTIME = '0.7.1~rc42.16~dev19'"
        require(source.count(pin) == 1, 'Check the card receipt version before building')
        return source.replace(pin, f"FRESH_RUNTIME = '{version}'".encode('ascii'))
    return original_templates().get(installed)


def sd_bootstrap_admission():
    """Admit only the fixed native startup runtime, independently of the Pi deb."""
    files = {}
    for name in SD_BOOTSTRAP_FILES:
        source = ROOT / 'installer/setup' / name
        require(source.is_file() and not source.is_symlink(), 'Unsafe bootstrap source')
        files[name] = {'sha256': digest(source), 'mode': 0o644}
    return json.dumps({'schema': 1, 'files': files}, sort_keys=True,
                      separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def sd_admission(version, source_commit=None):
    """Nonrecursive installed-file identity; archive SHA belongs in its manifest.

    The admission is itself an archive member, so it cannot contain the SHA of
    that same archive. The laptop helper and native startup runtime have their own
    installed-file admission; the accepted Pi package has a separate pinned digest.
    """
    # Card scripts pin the resulting archive. Later documentation or recipe
    # commits must not silently change its bytes. The recipe verifies the
    # complete package digest before it can enter a card kit.
    if not source_commit and version == '0.7.1~rc42.16~dev18':
        source_commit = '0640ed9a89de12c94a5d125dcabdee1961b044f8'
    if not source_commit and version == '0.7.1~rc42.16~dev19':
        source_commit = 'c9a51cffd60985041ace9c859f2bbefc3cac440f'
    source_commit = source_commit or command('git', '-C', str(ROOT), 'rev-parse', 'HEAD')
    require(re.fullmatch(r'[a-f0-9]{40}', source_commit), 'Invalid source identity')
    manifest = package_manifest()

    def record(source, installed):
        mode = 0o755 if installed in EXECUTABLE_FILES else 0o644
        if installed.is_relative_to(APP / 'payload'):
            mode = manifest[installed.relative_to(APP / 'payload').as_posix()]['mode']
        original = packaged_template(installed, version)
        checksum = digest(source) if original is None else hashlib.sha256(original).hexdigest()
        return {'sha256': checksum, 'mode': mode}

    files = {}
    for source in source_inventory():
        installed = installed_path(source)
        files[installed.relative_to(APP).as_posix()] = record(ROOT / source, installed)
    for installed, source in extra_sources().items():
        files[installed.relative_to(APP).as_posix()] = record(source, installed)
    files[SD_BOOTSTRAP_ADMISSION.relative_to(APP).as_posix()] = {
        'sha256': hashlib.sha256(sd_bootstrap_admission().encode('ascii')).hexdigest(),
        'mode': 0o644,
    }
    external = {}
    for installed, content in generated_files(version).items():
        if installed == Path('DEBIAN/control'):
            continue
        require(not installed.is_relative_to(APP), 'Unexpected generated product member')
        external[installed.as_posix()] = {
            'sha256': hashlib.sha256(content.encode('utf-8')).hexdigest(),
            'mode': 0o755 if installed in EXECUTABLE_FILES else 0o644,
        }
    value = {'schema': 2,
             'identity': {'schema': 1, 'product': 'cloudstick-installer',
                          'version': version, 'architecture': 'all',
                          'source_commit': source_commit},
             'files': files, 'external_files': external}
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False)


def stage(destination, version=VERSION, *, desktop=False):
    validate_version(version)
    destination = Path(destination)
    require(not destination.exists(), 'Stage must be a new directory')
    destination.mkdir(parents=True)
    for relative in source_inventory():
        target = destination / installed_path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        original = packaged_template(installed_path(relative), version)
        if original is None:
            shutil.copyfile(ROOT / relative, target)
        else:
            target.write_bytes(original)
    for relative, source in extra_sources().items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for relative, content in generated_files(version, desktop).items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        require(not target.exists(), 'Generated file collides with source: ' + str(relative))
        target.write_text(content)
    (destination / SD_BOOTSTRAP_ADMISSION).write_text(sd_bootstrap_admission(), encoding='ascii')
    (destination / SD_ADMISSION).write_text(sd_admission(version), encoding='ascii')
    manifest = package_manifest()
    for path in destination.rglob('*'):
        path.chmod(0o755 if path.is_dir() else 0o644)
    destination.chmod(0o755)
    for name, record in manifest.items():
        (destination / APP / 'payload' / name).chmod(record['mode'])
    for relative in EXECUTABLE_FILES:
        (destination / relative).chmod(0o755)


def verify_modes(extracted, manifest):
    """Require exact installed modes, with only explicit executable exceptions."""
    for path in extracted.rglob('*'):
        mode = stat.S_IMODE(path.stat().st_mode)
        relative = path.relative_to(extracted)
        wanted = 0o755 if path.is_dir() or relative in EXECUTABLE_FILES else 0o644
        payload = APP / 'payload'
        if path.is_file() and relative.is_relative_to(payload):
            record = manifest[relative.relative_to(payload).as_posix()]
            wanted = record['mode']
            require(digest(path) == record['sha256'], 'Payload manifest checksum mismatch')
        require(mode == wanted, 'Unexpected mode: ' + str(relative))


def verify(package, version=VERSION, qt_python=None, *, desktop=False):
    validate_version(version)
    package = Path(package).resolve()
    require(package.is_file(), 'Package unavailable')
    for field, expected in {'Package': 'cloudstick-installer', 'Version': version,
                            'Architecture': 'amd64' if desktop else 'all', 'Depends': DESKTOP_DEPS if desktop else 'python3, openssh-client'}.items():
        require(command('dpkg-deb', '-f', str(package), field) == expected,
                'Unexpected package metadata: ' + field)
    # Inspect archive ownership before extraction (extraction uses the caller UID).
    archive = subprocess.run(['/usr/bin/dpkg-deb', '--fsys-tarfile', str(package)],
                             capture_output=True, timeout=120, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as stream:
        for member in stream:
            require(member.uid == member.gid == 0, 'Non-root archive ownership')
            require(member.isfile() or member.isdir(), 'Unsafe archive type')
            require(not member.mode & 0o7022, 'Unsafe archive mode')
            require(not Path(member.name).is_absolute() and '..' not in Path(member.name).parts,
                    'Unsafe archive path')
    with tempfile.TemporaryDirectory(prefix='cloudstick-package-check-') as directory:
        extracted = Path(directory) / 'extracted'
        control = Path(directory) / 'control'
        command('dpkg-deb', '-x', str(package), str(extracted))
        command('dpkg-deb', '-e', str(package), str(control))
        require({path.name for path in control.iterdir()} == {'control'},
                'Unexpected control hook or metadata')
        for active in ('etc/systemd/system', 'lib/systemd/system', 'usr/lib/systemd/system'):
            require(not (extracted / active).exists(), 'Unexpected active systemd path')
        inventory = source_inventory()
        expected = {installed_path(relative): ROOT / relative for relative in inventory}
        expected.update(extra_sources())
        generated = generated_files(version, desktop)
        expected_paths = set(expected) | (set(generated) - {Path('DEBIAN/control')}) | {
            SD_ADMISSION, SD_BOOTSTRAP_ADMISSION}
        actual = {path.relative_to(extracted) for path in extracted.rglob('*') if path.is_file()}
        require(actual == expected_paths, 'Exact package inventory mismatch')
        manifest = package_manifest()
        for relative, source in expected.items():
            target = extracted / relative
            original = packaged_template(relative, version)
            expected_hash = digest(source) if original is None else hashlib.sha256(original).hexdigest()
            require(digest(target) == expected_hash, 'Source checksum mismatch: ' + str(relative))
            if target.suffix == '.py':
                compile(target.read_bytes(), str(target), 'exec')
        for relative, content in generated.items():
            target = control / 'control' if relative == Path('DEBIAN/control') else extracted / relative
            require(target.read_text() == content, 'Generated entry mismatch: ' + str(relative))
        require((extracted / SD_ADMISSION).read_text() == sd_admission(version),
                'Nonrecursive SD admission mismatch')
        require((extracted / SD_BOOTSTRAP_ADMISSION).read_text() == sd_bootstrap_admission(),
                'Native bootstrap admission mismatch')
        verify_modes(extracted, manifest)
        app = extracted / APP
        require(command('/usr/bin/python3', '-I', '-B', str(app / 'install.py'),
                        'verify').startswith('PASS:'), 'Packaged payload verification failed')
        for subcommand in (None, 'plan', 'verify-release', 'stage-release', 'status',
                           'sd-discover', 'sd-inspect', 'sd-plan', 'sd-apply'):
            arguments = [] if subcommand is None else [subcommand]
            help_text = command('/usr/bin/python3', '-I', '-B',
                                str(app / 'setup_entry.py'), *arguments, '--help')
            require('usage:' in help_text, 'Packaged setup CLI help unavailable')
        # Headless source imports, no Qt, GUI construction, registry or network operations.
        code = ("import sys; from pathlib import Path; p=Path(sys.argv[1]);"
                "sys.path[:0]=[str(p/'setup'),str(p/'agent'),str(p/'tools')];"
                "import wizard,unified_install,release_auth,ssh_context,launch_manager;"
                "assert launch_manager.READINESS.is_file()")
        command('/usr/bin/python3', '-I', '-B', '-c', code, str(app))
        if qt_python:
            require('PASS:' in command(qt_python, '-I', '-B', str(app / 'manager_launcher.py'),
                                       '--check-runtime'), 'Installed Manager import failed')
    print(f'PASS: Exact inventory ({len(expected_paths)} files), root ownership, safe modes, inert controls')
    print(f'PASS: {len(manifest)} original payload files and headless installed imports')
    print('Package SHA256:', digest(package))
    print('SUCCESS: Candidate verified; no package installed or connection made')


def build_desktop(output, version=VERSION):
    """Build the desktop variant only. Pi admission stays architecture-independent."""
    output = Path(output).absolute()
    require(not os.path.lexists(output), 'Existing package output')
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staging, deb = Path(tmp) / 'stage', Path(tmp) / 'desktop.deb'
        stage(staging, version, desktop=True)
        command('/usr/bin/dpkg-deb', '--root-owner-group', '-Zxz', '--build', str(staging), str(deb))
        verify(deb, version, desktop=True)
        os.link(deb, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('package', nargs='?')
    parser.add_argument('--version', default=VERSION)
    parser.add_argument('--print-version', action='store_true')
    parser.add_argument('--build-desktop', metavar='OUTPUT')
    parser.add_argument('--desktop', action='store_true')
    parser.add_argument('--stage')
    parser.add_argument('--qt-python', help='Existing Qt Python for import-only verification')
    args = parser.parse_args()
    if args.print_version:
        print(VERSION)
    elif args.build_desktop:
        build_desktop(args.build_desktop, args.version)
    elif args.stage:
        stage(args.stage, args.version, desktop=args.desktop)
    elif args.package:
        verify(args.package, args.version, args.qt_python, desktop=args.desktop)
    else:
        parser.error('package or --stage required')


if __name__ == '__main__':
    main()

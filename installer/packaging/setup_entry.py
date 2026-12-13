"""Installed headless setup entry for guided CloudStick installation preparation.

Plans and release checks grant no installation authority. Installation requires
separate approval and the existing physical-console flow; no automatic root run.
"""
import argparse
import runpy
import sys
from pathlib import Path

COMMANDS = (
    'plan', 'status', 'verify-release', 'stage-release',
    'list-github-releases', 'resolve-github-release', 'fetch-stage-github-release',
    'verify-checksum-release', 'stage-checksum-release',
    'sd-discover', 'sd-inspect', 'sd-plan', 'sd-apply',
)


def help_parser():
    parser = argparse.ArgumentParser(prog='cloudstick-setup', description=__doc__,
                                     allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    for name, detail in (
            ('sd-discover', 'List removable-card metadata; no installation.'),
            ('sd-inspect', 'Administrator check of one selected card; no preparation.'),
            ('sd-plan', 'Administrator review of one bound staging plan; no preparation.'),
            ('sd-apply', 'Administrator preparation of an approved card; native Pi setup remains pending.')):
        commands.add_parser(name, help=detail, description=detail + ' Read bounded JSON from stdin.')
    commands.add_parser('plan', help='Read a bounded InstallationPlan JSON from stdin; plan only.',
                        description='Read JSON from stdin: release_sha256, shared_folder, '
                        'enable_filen, enable_tailscale, filen_destination, operating_mode; '
                        'optional device_label and capacity_gib (16 only). No execution.')
    status = commands.add_parser('status', help='Read an explicit local checkpoint; no live probes.')
    status.add_argument('--checkpoint-dir', required=True)
    commands.add_parser('list-github-releases',
                        help='List published CloudStick GitHub releases; no installation.')
    resolve = commands.add_parser('resolve-github-release',
                                  help='Resolve a selected CloudStick release and checksum manifest.')
    resolve.add_argument('--release-id', required=True, type=int)
    fetch = commands.add_parser('fetch-stage-github-release',
                                help='Read a frozen release descriptor from JSON stdin; download, '
                                'check SHA-256 and stage without executing the package.')
    fetch.add_argument('--staging-dir', required=True)
    for name in ('verify-checksum-release', 'stage-checksum-release'):
        checksum = commands.add_parser(name,
                                       help='Verify local qualification package/manifest integrity '
                                       'without a publisher key; no installation.')
        checksum.add_argument('--package', required=True)
        checksum.add_argument('--manifest', required=True)
        if name == 'stage-checksum-release':
            checksum.add_argument('--staging-dir', required=True)
    for name in ('verify-release', 'stage-release'):
        release = commands.add_parser(name, help='Authenticate a release' +
                                      (' and stage it without execution.' if name == 'stage-release'
                                       else ' without installation.'))
        for flag in ('package', 'manifest', 'signature', 'trusted-public-key',
                     'expected-version', 'expected-commit'):
            release.add_argument('--' + flag, required=True)
        if name == 'stage-release':
            release.add_argument('--staging-dir', required=True)
    return parser


def main():
    # Help alone is supplied here because the frozen JSON transport rejects it.
    # All operational argv/stdin/stdout/exit semantics remain backend-owned.
    args = sys.argv[1:]
    if args in (['--help'], ['-h']) or (len(args) == 2 and
            args[0] in COMMANDS and
            args[1] in ('--help', '-h')):
        help_parser().parse_args(args)
    runpy.run_path(str(Path(__file__).resolve().parent / 'setup/unified_install.py'),
                   run_name='__main__')


if __name__ == '__main__':
    main()

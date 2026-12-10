"""Installed headless setup entry for the frozen stdlib CLI.

Plans and release checks grant no installation authority. Installation requires
separate approval and the existing physical-console flow; no automatic root run.
"""
import argparse
import runpy
import sys
from pathlib import Path


def help_parser():
    parser = argparse.ArgumentParser(prog='cloudstick-setup', description=__doc__,
                                     allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('plan', help='Read a bounded InstallationPlan JSON from stdin; plan only.',
                        description='Read JSON from stdin: release_sha256, shared_folder, '
                        'enable_filen, enable_tailscale, filen_destination, operating_mode; '
                        'optional device_label and capacity_gib (16 only). No execution.')
    status = commands.add_parser('status', help='Read an explicit local checkpoint; no live probes.')
    status.add_argument('--checkpoint-dir', required=True)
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
            args[0] in ('plan', 'verify-release', 'stage-release', 'status') and
            args[1] in ('--help', '-h')):
        help_parser().parse_args(args)
    runpy.run_path(str(Path(__file__).resolve().parent / 'setup/unified_install.py'),
                   run_name='__main__')


if __name__ == '__main__':
    main()

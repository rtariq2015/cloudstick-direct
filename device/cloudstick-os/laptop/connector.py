#!/usr/bin/python3 -ISB
"""Local MCP entry point for Orca. Use the laptop's private Link profile."""
import os
import sys
from pathlib import Path


def main():
    if os.geteuid() == 0 or not sys.flags.isolated or sys.argv[1:]:
        return 2
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'share/cloudstick-link'))
    import cloudstick_link as link
    import remote

    target = link.CLIENT / 'profile.json'
    try:
        remote.profile(target)
        link.forward(target, sys.stdin.buffer, sys.stdout)
    except (*link.FAILURES, AttributeError):
        print('Open CloudStick Link and check the paired Pi.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

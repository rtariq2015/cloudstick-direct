#!/usr/bin/python3 -ISB
"""Local MCP entry point for Orca. Use the laptop's private Link profile."""
import os
import sys
from pathlib import Path


def main():
    if os.geteuid() == 0 or not sys.flags.isolated or sys.argv[1:]:
        return 2
    os.umask(0o077)
    folder = Path(__file__).resolve().parents[1] / 'share/cloudstick-link'
    marker = folder / 'link-version'
    version = marker.read_bytes()
    sys.path.insert(0, str(folder))
    import cloudstick_link as link
    import remote

    class CurrentSession:
        def readline(self, limit):
            message = sys.stdin.buffer.readline(limit)
            if message and marker.read_bytes() != version:
                print('Link was updated. Restart this connector in Orca.', file=sys.stderr)
                return b''
            return message

    target = link.CLIENT / 'profile.json'
    try:
        remote.profile(target)
        link.forward(target, CurrentSession(), sys.stdout)
    except (*link.FAILURES, AttributeError):
        print('Open CloudStick Link and check the paired Pi.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

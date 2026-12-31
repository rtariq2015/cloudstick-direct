#!/usr/bin/python3 -ISB
"""Private, single-prompt OpenSSH callback. No direct access to the keyring."""
import os
import socket
import sys

if __name__ == '__main__':
    try:
        if (os.getuid() == 0 or len(sys.argv) != 2 or os.environ.get('SSH_ASKPASS_PROMPT')
                or not sys.flags.isolated):
            raise ValueError
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as channel:
            channel.connect(os.environ['CLOUDSTICK_PROMPT'])
            channel.sendall(sys.argv[1].encode('ascii'))
            reply = channel.recv(256)
            if not reply:
                raise ValueError
            sys.stdout.buffer.write(reply + b'\n')
    except (KeyError, ValueError, OSError):
        raise SystemExit(1) from None

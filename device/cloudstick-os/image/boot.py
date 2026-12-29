"""Repack the native pix splash, preserving early firmware and cpio metadata."""
import subprocess
import sys
from pathlib import Path

THEME = b'usr/share/plymouth/themes/pix/splash.png'
ZSTD = bytes.fromhex('28b52ffd')


def align(n):
    return (n + 3) & ~3


def replace(cpio, original, logo):
    off = 0
    result = bytearray()
    found = False
    while True:
        header = cpio[off:off + 110]
        if len(header) != 110 or header[:6] != b'070701':
            raise ValueError('Unexpected cpio layout')
        size = int(header[54:62], 16)
        namesize = int(header[94:102], 16)
        name = cpio[off+110:off+109+namesize]
        data = align(off + 110 + namesize)
        end = align(data + size)
        if end > len(cpio) or not namesize:
            raise ValueError('Truncated record')
        if name == THEME:
            if found or cpio[data:data+size] != original or not logo.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValueError('Unexpected theme data')
            found = True
            result += header[:54] + f'{len(logo):08X}'.encode() + cpio[off+62:data]
            result += logo + bytes(align(len(logo)) - len(logo))
        else:
            result += cpio[off:end]
        off = end
        if name == b'TRAILER!!!':
            break
    if not found or any(cpio[off:]):
        raise ValueError('Unknown archive tail or missing logo')
    return bytes(result) + bytes(-len(result) % 512)


def repack(path, original, logo):
    raw = path.read_bytes()
    idx = raw.index(ZSTD)
    if not raw.startswith(b'070701') or idx % 512 or b'TRAILER!!!' not in raw[:idx]:
        raise ValueError('Unknown early initramfs')
    main = subprocess.check_output(['zstd', '-dc'], input=raw[idx:])
    revised = replace(main, original, logo)
    packed = subprocess.check_output(['zstd', '-q', '-4', '-c'], input=revised)
    check = subprocess.check_output(['zstd', '-dc'], input=packed)
    if replace(check, logo, original) != main:
        raise ValueError('Archive round trip failed')
    path.with_suffix('.new').write_bytes(raw[:idx] + packed)


if __name__ == '__main__':
    for filename in sys.argv[1:]:
        repack(Path(filename), Path('original.png').read_bytes(), Path('splash.png').read_bytes())

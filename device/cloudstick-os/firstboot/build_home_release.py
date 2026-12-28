"""Prepare an unsigned Home release or combine it with an offline signature."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from home_updates import HERE, LIMIT, canonical, payload


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('revision', type=int)
    parser.add_argument('output', type=Path)
    parser.add_argument('--signature', type=Path)
    args = parser.parse_args()
    if not 0 < args.revision < 2**31:
        parser.error('Expected a positive revision below 2^31')
    body = payload(HERE, args.revision)
    for source in json.loads(body)['files'].values():
        compile(source, '<Home>', 'exec')
    if args.signature:
        body = canonical({'body': body, 'signature': args.signature.read_text(encoding='ascii')})
    if len(body) > LIMIT:
        parser.error('Home release exceeds the size limit')
    with args.output.open('xb') as out:
        out.write(body.encode('ascii'))


if __name__ == '__main__':
    main()

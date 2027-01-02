"""Bounded messages for the Link Updates window. No paths, URLs or free text."""
import re
from dataclasses import dataclass

ACTIVE = frozenset(('queued', 'checking', 'waiting', 'downloading', 'verifying', 'installing', 'testing'))
FINISHED = frozenset(('confirmed', 'recovered', 'partial', 'changed', 'blocked', 'offline', 'rejected',
                      'interrupted', 'space', 'busy', 'unsafe', 'recovery', 'unavailable'))
CHECK = frozenset(('available', 'current', 'missing', 'unsupported', 'offline', 'rejected', 'busy', 'blocked', 'recovery'))
SCRIPT = '/usr/lib/cloudstick-updater/hub_update.py'


def identifier(text, count=32):
    if not isinstance(text, str) or not re.fullmatch(rf'[0-9a-f]{{{count}}}', text):
        raise ValueError
    return text


def version(value):
    if not re.fullmatch(r'[0-9][0-9A-Za-z.+~]{0,47}', value):
        raise ValueError
    return value


@dataclass(frozen=True)
class Reply:
    state: str
    desktop: str = '-'
    helper: str = '-'
    target: str = '-'
    key: str = '-'

    def wire(self):
        if self.desktop != '-':
            version(self.desktop)
            version(self.helper)
        elif self.helper != '-':
            raise ValueError
        if self.target != '-':
            version(self.target)
        if self.state == 'available':
            identifier(self.key, 64)
            if '-' in (self.target, self.desktop) or self.target == self.desktop:
                raise ValueError
        elif self.key != '-':
            identifier(self.key)
            if self.state not in ACTIVE | FINISHED:
                raise ValueError
            if self.state == 'confirmed' and self.desktop == '-':
                raise ValueError
        elif self.state not in CHECK or self.target != '-':
            raise ValueError
        return f'CLOUDSTICK HUB1 {self.state} {self.desktop} {self.helper} {self.target} {self.key}'.encode('ascii')

    @classmethod
    def parse(cls, raw, *, job=None):
        if not isinstance(raw, bytes) or len(raw) > 250:
            raise ValueError
        parts = raw.decode('ascii').split()
        if len(parts) != 7:
            raise ValueError
        item = cls(*parts[2:])
        if item.wire() != raw:
            raise ValueError
        if job is not None:
            if item.key != identifier(job):
                raise ValueError
        elif item.state not in CHECK or (item.key != '-' and item.state != 'available'):
            raise ValueError
        return item

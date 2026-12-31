"""Opt-in Secret Service storage for one verified Link pairing. No file fallback."""
import hashlib
import os
import re
from pathlib import Path

import cloudstick_link as link

NOTICE = 'Open Pi login to check the saved password or forget it. No automatic retry.'


class Unavailable(ValueError):
    pass


def enabled(target):
    return isinstance(target, Path) and os.path.lexists(target.with_name('remember.json'))


def ready(target):
    try:
        if enabled(target):
            item = link.read(target.with_name('remember.json'))
            return (isinstance(item, dict) and set(item) == {'binding'}
                    and bool(re.fullmatch('[a-f0-9]{64}', item['binding'])))
    except link.FAILURES:
        pass
    return False


def identity(profile, pin):
    alias, line = pin
    if (alias != 'cloudstick-' + link.fingerprint(profile['cert']).replace(' ', '').lower()
            or not re.fullmatch(re.escape(alias) + r' ssh-ed25519 [a-zA-Z0-9+/]{68}', line)
            or not re.fullmatch('[0-9a-f]{64}', profile['token'])):
        raise Unavailable
    return hashlib.sha256(('pi\n' + line + '\n' + profile['token']).encode('ascii')).hexdigest()


def store(action, key, value=None):
    if not isinstance(key, str) or not re.fullmatch('[0-9a-f]{64}', key):
        raise Unavailable
    try:
        import gi
        gi.require_version('Secret', '1')
        from gi.repository import GLib, Secret
    except (ImportError, ValueError, RuntimeError):
        raise Unavailable from None
    try:
        schema = Secret.Schema.new('org.cloudstick.Link.PiLogin', Secret.SchemaFlags.NONE,
                                   {'binding': Secret.SchemaAttributeType.STRING})
        attrs = {'binding': key}
        if action == 'save':
            if not Secret.password_store_sync(schema, attrs, Secret.COLLECTION_DEFAULT,
                                              'CloudStick Link – Pi login', value, None):
                raise Unavailable
        elif action == 'forget':
            Secret.password_clear_sync(schema, attrs, None)
            if Secret.password_search_sync(schema, attrs, Secret.SearchFlags.ALL, None):
                raise Unavailable
        elif action == 'load':
            return Secret.password_lookup_sync(schema, attrs, None)
        else:
            raise Unavailable
    except (GLib.Error, AttributeError, TypeError, UnicodeError, RuntimeError):
        raise Unavailable from None


def valid(value):
    return isinstance(value, str) and 0 < len(value.encode('utf8')) <= 255 and value.isprintable()


def remember(target, profile, pin, value):
    if not valid(value):
        raise Unavailable
    with link.profile_lock(target):
        if link.read(target) != profile:
            raise Unavailable
        key = identity(profile, pin)
        marker = target.with_name('remember.json')
        if enabled(target) and link.read(marker) not in ({'binding': key}, {'binding': key, 'pending': True}):
            raise Unavailable
        # Reserve our handle before storing. An interrupted write leaves a
        # removable handle, never an undiscoverable credential or a plaintext copy.
        link.save(marker, {'binding': key, 'pending': True})
        store('save', key, value)
        link.save(marker, {'binding': key})


def forget(target, revision, *, remove_profile=False):
    with link.profile_lock(target):
        if revision is None or link.revision(target) != revision:
            raise link.ProfileChanged
        if enabled(target):
            marker = target.with_name('remember.json')
            try:
                store('forget', link.read(marker)['binding'])
            except link.FAILURES:
                raise Unavailable from None
            marker.unlink()
            link.sync_directory(target.parent)
        if remove_profile:
            target.unlink()
            link.sync_directory(target.parent)


def password(target, profile, pin):
    # Caller holds profile_lock. A new pairing or SSH identity needs new consent.
    try:
        key = identity(profile, pin)
        if link.read(target) != profile or link.read(target.with_name('remember.json')) != {'binding': key}:
            raise Unavailable
        value = store('load', key)
        if not valid(value):
            raise Unavailable
        return value.encode('utf8')
    except link.FAILURES:
        raise Unavailable from None

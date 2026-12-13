"""Remember a successfully running Qt interpreter for ordinary desktop launches.

User-owned preference only; never consulted by an elevated process. No runtime
download, dependency installation, search of personal folders or startup hooks.
"""
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def saved_runtime(directory):
    if os.geteuid() == 0:
        return None
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        return None
    path = directory / 'qt-runtime.json'
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > 4096):
            return None
        value = json.load(stream)
    if (type(value) is not dict or set(value) != {'schema', 'python'} or type(value['schema']) is not int
            or value['schema'] != 1 or type(value['python']) is not str):
        return None
    runtime = Path(value['python'])
    if not runtime.is_absolute() or not runtime.is_file() or not os.access(runtime, os.X_OK):
        return None
    return str(runtime)


def remember_runtime(directory):
    if os.geteuid() == 0:
        return
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Private runtime preference directory unavailable')
    runtime = Path(sys.executable).absolute()
    fd, temporary = tempfile.mkstemp(prefix='.qt-runtime-', dir=directory)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump({'schema':1, 'python':str(runtime)}, stream)
            stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, directory / 'qt-runtime.json')
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

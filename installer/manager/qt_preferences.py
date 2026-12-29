"""Private user preferences, compatible with Manager's recovery checks."""
import os
import stat

from PySide6.QtCore import QSettings


class PrivateSettings(QSettings):
    def __init__(self, filename):
        super().__init__(str(filename), QSettings.IniFormat)
        self.failed = False

    def writable_file(self):
        # Pre-create exclusively in the private registry. Let Qt retain this mode.
        try:
            fd = os.open(self.fileName(), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            info = os.lstat(self.fileName())
            return (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                    and info.st_nlink == 1 and not info.st_mode & 0o077)
        else:
            os.close(fd)
            return True

    def setValue(self, key, value):
        try:
            if self.writable_file():
                if value is None:
                    super().remove(key)
                else:
                    super().setValue(key, value)
                self.sync()
                if self.status() == QSettings.NoError:
                    return True
        except OSError:
            pass
        self.failed = True
        return False

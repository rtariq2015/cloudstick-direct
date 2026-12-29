"""Optional Linux laptop sender. Copy under an ignored name, then publish once."""
import contextlib
import ctypes
import hashlib
import os
import secrets
import stat
from pathlib import Path

from protection import fingerprint, safe_name


class PublishedUnconfirmed(OSError):
    """The final name exists but its durability could not be confirmed."""


def copy_ready(source, directory):
    published = False
    try:
        with contextlib.ExitStack() as cleanup:
            _copy(source, directory, cleanup)
            published = True
    except OSError as error:
        if published:
            raise PublishedUnconfirmed("File published, sync unconfirmed") from error
        raise


def _copy(source, directory, cleanup):
    source = Path(source)
    directory = Path(directory)
    if not safe_name(source.name) or any(not safe_name(p) for p in directory.parts[1:]):
        raise ValueError("Choose a final filename and folder eligible for backup.")
    parent = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    temp = ".cloudstick-" + secrets.token_hex(12) + ".part"
    cleanup.callback(os.close, parent)
    src = cleanup.enter_context(os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"))
    before = os.fstat(src.fileno())
    if not stat.S_ISREG(before.st_mode) or before.st_size >= 2**32:
        raise ValueError("Select a regular file smaller than 4 GiB for FAT32.")
    if os.path.lexists(directory / source.name):
        raise FileExistsError("Choose another name. The destination already exists.")
    fd = os.open(temp, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent)
    dest = cleanup.enter_context(os.fdopen(fd, "w+b"))

    @cleanup.callback
    def remove_partial():
        with contextlib.suppress(FileNotFoundError):
            if os.path.samestat(os.fstat(fd), os.stat(temp, dir_fd=parent, follow_symlinks=False)):
                os.unlink(temp, dir_fd=parent)

    digest = hashlib.sha256()
    remaining = before.st_size
    while remaining:
        data = src.read(min(remaining, 256 * 1024))
        if not data:
            raise OSError("Source shortened during copy.")
        digest.update(data)
        dest.write(data)
        remaining -= len(data)
    if src.read(1):
        raise OSError("Source supplied extra bytes. Copy stopped.")
    dest.flush()
    os.fsync(fd)
    dest.seek(0)
    if (hashlib.file_digest(dest, "sha256").digest() != digest.digest()
            or fingerprint(os.fstat(src.fileno())) != fingerprint(before)
            or fingerprint(source.lstat()) != fingerprint(before)
            or not os.path.samestat(os.fstat(fd), os.stat(temp, dir_fd=parent, follow_symlinks=False))):
        raise OSError("The source or destination changed. Copy stopped.")
    # Linux RENAME_NOREPLACE also works on filesystems without hard links.
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    if rename(parent, os.fsencode(temp), parent, os.fsencode(source.name), 1):
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))
    cleanup.callback(os.fsync, parent)


def main():
    from tkinter import Tk, filedialog, messagebox
    root = Tk()
    root.withdraw()
    sources = filedialog.askopenfilenames(title="Choose finished files to copy")
    if not sources:
        return
    folder = filedialog.askdirectory(title="Choose a folder on the CloudStick USB drive", mustexist=True)
    if not folder:
        return
    for index, path in enumerate(sources):
        try:
            copy_ready(path, folder)
        except PublishedUnconfirmed:
            messagebox.showwarning(
                "CloudStick",
                f"Files copied: {index + 1}. {Path(path).name} is on the drive, but saving it permanently "
                "could not be confirmed. Keep the original and check the drive before retrying. "
                "Any remaining files were skipped.",
            )
            return
        except (OSError, ValueError, AttributeError) as error:
            messagebox.showerror("CloudStick", f"Stopped at {Path(path).name}. {index} files completed.\n{error}")
            return
    messagebox.showinfo("CloudStick", "Copied to USB. Cloud backup still needs to run and verify.")


if __name__ == "__main__":
    main()

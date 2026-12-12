"""Mounted SD target admission. No mounting, probing contents, or device writes.

Metadata acquisition is separate from pure topology validation so tests never
enumerate the developer's disks. An opaque id binds observations, not authority.
"""
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path


class SDRejected(RuntimeError):
    pass


def require(ok, message="SD target requires review"):
    if not ok:
        raise SDRejected(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unescape(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), value)


def mountinfo_rows(raw):
    rows = []
    for line in raw.splitlines():
        before, after = line.split(" - ", 1)
        a, b = before.split(), after.split()
        require(len(a) >= 6 and len(b) >= 3, "Unknown mount mapping")
        rows.append(dict(id=int(a[0]), parent=int(a[1]), dev=a[2],
                         fsroot=unescape(a[3]), target=unescape(a[4]),
                         options=a[5].split(","), fstype=b[0],
                         source=unescape(b[1])))
    return rows


def collect_metadata():
    """Only fixed read-only metadata commands; never called by synthetic tests."""
    env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C", "HOME": "/"}

    def read(argv):
        result = subprocess.run(argv, check=True, capture_output=True, timeout=15,
                                stdin=subprocess.DEVNULL, env=env)
        require(len(result.stdout) <= 4 * 1024 * 1024, "Oversized mount metadata")
        return json.loads(result.stdout)

    disks = read(["/usr/bin/lsblk", "--json", "--bytes", "--paths", "--output",
                  "NAME,TYPE,PKNAME,MAJ:MIN,RM,RO,TRAN,SERIAL,WWN,SIZE,START,LOG-SEC,FSTYPE,UUID,PARTUUID,PARTN,MOUNTPOINTS"])
    mounts = read(["/usr/bin/findmnt", "--json", "--list", "--output",
                   "TARGET,SOURCE,FSTYPE,OPTIONS,MAJ:MIN,FSROOT,ID,PARENT"])
    with open("/proc/self/mountinfo", encoding="utf-8") as stream:
        raw = stream.read(4 * 1024 * 1024 + 1)
    require(len(raw) <= 4 * 1024 * 1024, "Oversized mount metadata")
    return {"blockdevices": disks["blockdevices"],
            "filesystems": mounts["filesystems"], "mountinfo": mountinfo_rows(raw)}


def targets(metadata):
    """Resolve all backing ancestors; reject ambiguous/stacked candidate disks."""
    nodes, parents = {}, {}

    def walk(items, parent=None):
        for item in items:
            name = item["name"]
            record = {k: v for k, v in item.items() if k != "children"}
            require(name not in nodes or nodes[name] == record, "Ambiguous disk metadata")
            nodes[name] = record
            parents.setdefault(name, set())
            if parent:
                parents[name].add(parent)
            if item.get("pkname"):
                parents[name].add(item["pkname"])
            walk(item.get("children", []), name)
    walk(metadata["blockdevices"])
    bydev = {}
    for name, node in nodes.items():
        require(node["maj:min"] not in bydev, "Ambiguous device mapping")
        bydev[node["maj:min"]] = name
    roots = [m for m in metadata["mountinfo"] if m["target"] == "/"]
    require(len(roots) == 1 and roots[0]["dev"] in bydev, "Unknown laptop root backing disk")
    excluded = set()

    def ancestors(name, active):
        require(name in nodes and name not in active, "Unknown disk ancestry")
        excluded.add(name)
        for parent in parents[name]:
            ancestors(parent, active | {name})
    ancestors(bydev[roots[0]["dev"]], set())
    result = []
    for name, disk in nodes.items():
        if (disk["type"] != "disk" or name in excluded or parents[name]
                or disk.get("ro") not in (False, 0)
                or not (disk.get("rm") in (True, 1) and disk.get("tran") in ("usb", "mmc"))
                or type(disk.get("size")) is not int or disk["size"] <= 0
                or disk.get("log-sec") != 512
                or not (disk.get("serial") or disk.get("wwn"))):
            continue
        children = [n for n in nodes if name in parents[n]]
        if len(children) != 2 or any(parents[n] != {name} for n in children):
            continue
        pair = sorted((nodes[n] for n in children), key=lambda n: str(n.get("partn")))
        if ([str(n.get("partn")) for n in pair] != ["1", "2"]
                or [n.get("fstype") for n in pair] != ["vfat", "ext4"]
                or any(n["type"] != "part" or n.get("ro") not in (0, False)
                       or not n.get("uuid") or not n.get("partuuid") for n in pair)):
            continue
        if (any(type(n.get("start")) is not int or n["start"] <= 0
                or type(n.get("size")) is not int or n["size"] <= 0 or n["size"] % 512 for n in pair)
                or pair[0]["start"] * 512 + pair[0]["size"] > pair[1]["start"] * 512
                or pair[1]["start"] * 512 + pair[1]["size"] > disk["size"]
                or pair[0]["uuid"] == pair[1]["uuid"] or pair[0]["partuuid"] == pair[1]["partuuid"]):
            continue
        bindings = []
        for part in pair:
            mounts = [m for m in metadata["mountinfo"] if m["dev"] == part["maj:min"]]
            found = [m for m in metadata["filesystems"] if m.get("maj:min") == part["maj:min"]]
            if len(mounts) != 1 or len(found) != 1:
                break
            m, f = mounts[0], found[0]
            if (m["source"] != part["name"] or m["fstype"] != part["fstype"]
                    or m["fsroot"] != "/" or "rw" not in m["options"]
                    or m["target"] == "/" or f.get("source") != m["source"]
                    or f.get("target") != m["target"] or f.get("fsroot") != "/"
                    or f.get("fstype") != m["fstype"] or int(f.get("id", -1)) != m["id"]
                    or "rw" not in f.get("options", "").split(",")
                    or set(part.get("mountpoints") or []) != {m["target"]}
                    or any(x["target"].startswith(m["target"].rstrip("/") + "/")
                           for x in metadata["mountinfo"])):
                break
            bindings.append({"partition": part, "mount": m})
        if len(bindings) == 2:
            binding = {"disk": disk, "boot": bindings[0], "root": bindings[1]}
            result.append({"id": digest(binding), "root_mount": bindings[1]["mount"]["target"],
                           "boot_mount": bindings[0]["mount"]["target"], "binding": binding})
    return result


def validate_target(target, metadata):
    require(type(target) is dict and set(target) == {"id", "root_mount", "boot_mount", "binding"})
    require(any(target == candidate for candidate in targets(metadata)), "Selected card identity changed")
    return target


class Tree:
    """Held nofollow directory capabilities; no path-based privileged writes.

    Effect methods invoke the supplied identity recheck before *each* mutation.
    Production creates these only after isolated/root/trusted-source admission.
    FAT mount uid/modes are deliberately not treated as POSIX ownership proof.
    """
    def __init__(self, path, recheck, *, fat=False, device=None, owner=None):
        self.path, self.recheck, self.fat = str(path), recheck, fat
        self.owner = os.geteuid() if owner is None else owner
        parts = Path(path).parts
        require(Path(path).is_absolute() and ".." not in parts and str(Path(path)) == str(path))
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            for part in parts[1:]:
                new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                os.close(fd)
                fd = new
            self.identity = (os.fstat(fd).st_dev, os.fstat(fd).st_ino)
            require(device is None or os.fstat(fd).st_dev == device, "Mount/device mismatch")
            self._directory(os.fstat(fd), "")
            self.fd = fd
        except BaseException:
            os.close(fd)
            raise

    def close(self):
        os.close(self.fd)

    def _directory(self, info, relative):
        require(stat.S_ISDIR(info.st_mode), "Unsafe target directory")
        if not self.fat:
            owner = 1000 if relative == "home/pi" else self.owner
            require(info.st_uid == owner and not info.st_mode & 0o022, "Unsafe target ownership")
        require(info.st_dev == self.identity[0], "Nested target mount")

    def check(self):
        self.recheck()
        require((os.fstat(self.fd).st_dev, os.fstat(self.fd).st_ino) == self.identity)

    def parent(self, name, create=False):
        require(type(name) is str and name and not name.startswith("/"))
        parts = name.split("/")
        require(all(p not in ("", ".", "..") for p in parts), "Unsafe relative destination")
        fd = os.dup(self.fd)
        try:
            for i, part in enumerate(parts[:-1]):
                try:
                    new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                except FileNotFoundError:
                    require(create, "Required parent absent")
                    self.check()
                    os.mkdir(part, 0o755, dir_fd=fd)
                    os.fsync(fd)
                    new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                    if not self.fat:
                        self.check()
                        os.fchmod(new, 0o755)
                        os.fsync(new)
                self._directory(os.fstat(new), "/".join(parts[:i+1]))
                os.close(fd)
                fd = new
            return fd, parts[-1]
        except BaseException:
            os.close(fd)
            raise

    def read(self, name, limit=1048576):
        parent, leaf = self.parent(name)
        try:
            fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
        finally:
            os.close(parent)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and info.st_dev == self.identity[0] and info.st_size <= limit, "Unsafe metadata file")
            if not self.fat:
                require(info.st_uid == self.owner and not info.st_mode & 0o022, "Unsafe metadata owner")
            raw = stream.read(limit + 1)
            require(len(raw) <= limit)
            return raw, info

    def os_release(self):
        # The sole supported OS metadata symlink: PiOS/Debian's standard link.
        parent, leaf = self.parent("etc/os-release")
        try:
            info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                require(os.readlink(leaf, dir_fd=parent) in
                        ("../usr/lib/os-release", "/usr/lib/os-release"), "Unconfined OS metadata link")
                return self.read("usr/lib/os-release")[0]
        finally:
            os.close(parent)
        return self.read("etc/os-release")[0]

    def absent(self, name):
        try:
            parent, leaf = self.parent(name)
        except FileNotFoundError:
            return
        except SDRejected:
            # Missing ancestors can be checked without following any links.
            fd = os.dup(self.fd)
            try:
                for i, part in enumerate(name.split("/")):
                    try:
                        info = os.stat(part, dir_fd=fd, follow_symlinks=False)
                    except FileNotFoundError:
                        return
                    require(stat.S_ISDIR(info.st_mode), "Existing installation or unsafe ancestry")
                    new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    self._directory(os.fstat(new), "/".join(name.split("/")[:i+1]))
                    os.close(fd)
                    fd = new
                raise SDRejected("Existing installation protected")
            finally:
                os.close(fd)
        else:
            try:
                try:
                    os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                except FileNotFoundError:
                    return
                raise SDRejected("Existing installation protected")
            finally:
                os.close(parent)

    def new(self, name, data, mode=0o600, gid=None):
        parent, leaf = self.parent(name, create=True)
        try:
            self.check()
            fd = os.open(leaf, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                         mode, dir_fd=parent)
            with os.fdopen(fd, "wb") as stream:
                if not self.fat:
                    os.fchmod(stream.fileno(), mode)
                    if gid is not None:
                        os.fchown(stream.fileno(), -1, gid)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.fsync(parent)
        finally:
            os.close(parent)
        require(self.read(name, max(1048576, len(data)))[0] == data, "Write readback mismatch")

    def mkdir(self, name, mode=0o755, uid=None, gid=None):
        parent, leaf = self.parent(name, create=True)
        try:
            self.check()
            os.mkdir(leaf, mode, dir_fd=parent)
            fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                if not self.fat:
                    os.fchmod(fd, mode)
                    if uid is not None or gid is not None:
                        os.fchown(fd, -1 if uid is None else uid, -1 if gid is None else gid)
                os.fsync(fd)
            finally:
                os.close(fd)
            os.fsync(parent)
        finally:
            os.close(parent)

    def replace_backed(self, name, data, expected, backup):
        original, info = self.read(name)
        require(hashlib.sha256(original).hexdigest() == expected, "Configuration changed")
        self.new(backup, original, stat.S_IMODE(info.st_mode), info.st_gid)
        temporary = name + ".cloudstick-new"
        self.new(temporary, data, stat.S_IMODE(info.st_mode), info.st_gid)
        parent, leaf = self.parent(name)
        try:
            current, now = self.read(name)
            require(current == original and (now.st_dev, now.st_ino) == (info.st_dev, info.st_ino))
            self.check()
            os.replace(leaf + ".cloudstick-new", leaf, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
        finally:
            os.close(parent)
        require(self.read(name)[0] == data, "Configuration readback mismatch")


def open_target(target, provider=collect_metadata):
    def recheck():
        validate_target(target, provider())
    recheck()
    trees = []
    try:
        for key in ("root", "boot"):
            dev = target["binding"][key]["partition"]["maj:min"]
            major, minor = map(int, dev.split(":"))
            trees.append(Tree(target[key + "_mount"], recheck, fat=(key == "boot"),
                              device=os.makedev(major, minor), owner=0))
        return tuple(trees)
    except BaseException:
        for tree in trees:
            tree.close()
        raise

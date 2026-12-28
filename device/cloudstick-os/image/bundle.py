"""Build the local staging tree from the verified kit. Never execute its payload."""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
FILES = {
    "cloudstick-installer_0.6.0+candidate3.fresh13_all.deb": "4dd7743292eb4494a697db2b6753a67d853eb08d4c45f25050b7d683c79ba4f8",
    "cloudstick-installer_0.7.1~rc42.16~dev15_all.deb": "75d176a9cf821353f69f77b681e492ceccc910e69a67bc0c1022e1659ecc0da7"
}


# The unconfigured image has both units disabled. First-boot preset-all
# must preserve that state and any explicit choice made by the owner.
# Only setup may opt a fresh, disabled stock service into remote login.
SSH_POLICY = b"ignore ssh.service\nignore ssh.socket\n"


def build():
    tree = Path("cloudstick-card")
    tree.mkdir()
    for name, expected in FILES.items():
        src = Path("assets", name)
        if hashlib.sha256(src.read_bytes()).hexdigest() != expected:
            raise ValueError("Wrong release file")
        shutil.copyfile(src, tree / name)
        if "~rc42.16~dev15_" in name:
            subprocess.run(["/usr/bin/dpkg-deb", "-x", src, "inventory"], check=True)
            shutil.move("inventory/usr/lib/cloudstick-installer", tree / "product")
            identity = json.loads((tree / "product/setup/sd-admission.json").read_bytes())["identity"]
            identity.update(filename=name, size=src.stat().st_size, sha256=expected)
            (tree / "manager.manifest.json").write_text(json.dumps(identity, sort_keys=True, separators=(",", ":")) + "\n")
    for name in ("panel.py", "stage.py", "connect.py", "accounts.py"):
        shutil.copyfile(SOURCE / "card" / name, tree / name)
    for path in [tree, *sorted(tree.rglob("*"))]:
        if path.is_symlink() or not re.fullmatch(r"[a-zA-Z0-9_@./+~-]+", str(path)):
            raise ValueError("Unexpected bundle path")
        target = "/usr/share/" + str(path)
        if path.is_dir():
            print(f"mkdir {target}")
            mode = "040755"
        elif path.is_file():
            print(f"write {path} {target}")
            mode = "0100755" if path.stat().st_mode & 0o111 or path in (
                tree / "stage.py", tree / "connect.py") else "0100644"
        else:
            raise ValueError("Unexpected bundle member")
        print(f"set_inode_field {target} mode {mode}")

    policy = Path("00-cloudstick-ssh.preset")
    with policy.open("xb") as stream:
        stream.write(SSH_POLICY)
    target = "/usr/lib/systemd/system-preset/" + policy.name
    print(f"write {policy} {target}")
    print(f"set_inode_field {target} mode 0100644")


if __name__ == "__main__":
    build()

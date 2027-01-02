"""Build the local staging tree from the verified kit. Never execute its payload."""
import hashlib
import json
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
# Load the trusted source module only. Its main entry point stays inactive.
STAGE = runpy.run_path(str(SOURCE / "card/stage.py"))
FILES = {
    "cloudstick-installer_0.6.0+candidate3.fresh14_all.deb": "d6c16eac26374634383ca6062f2b10dc8a3dcd7cdfd86015810a10646f94be17",
    STAGE["HELPER_FILE"]: STAGE["HELPER_SHA256"],
}


# The unconfigured image has both units disabled. First-boot preset-all
# must preserve that state and any explicit choice made by the owner.
# Only setup may opt a fresh, disabled stock service into remote login.
SSH_POLICY = b"ignore ssh.service\nignore ssh.socket\n"


# An explicitly selected test kit. The shipped dev19 pins stay unchanged.
RECOVERY_HELPER = 'cloudstick-installer_0.7.1~rc42.16~dev21_all.deb'
RECOVERY_SHA = '473936475a8e827114cf35dea5679d9ff78c3dc42eb90dab19605cc5c201852a'


def build(*, recovery=False):
    tree = Path("cloudstick-card")
    tree.mkdir()
    files = FILES.copy()
    helper = STAGE["HELPER_FILE"]
    if recovery:
        del files[helper]
        helper = RECOVERY_HELPER
        files[helper] = RECOVERY_SHA
    for name, expected in files.items():
        src = Path("assets", name)
        if hashlib.sha256(src.read_bytes()).hexdigest() != expected:
            raise ValueError("Wrong release file")
        shutil.copyfile(src, tree / name)
        if name == helper:
            subprocess.run(["/usr/bin/dpkg-deb", "-x", src, "inventory"], check=True)
            shutil.move("inventory/usr/lib/cloudstick-installer", tree / "product")
            identity = json.loads((tree / "product/setup/sd-admission.json").read_bytes())["identity"]
            identity.update(filename=name, size=src.stat().st_size, sha256=expected)
            if not recovery and not STAGE["matches_helper"](identity):
                raise ValueError("Setup rejects the helper manifest")
            (tree / "manager.manifest.json").write_text(json.dumps(identity, sort_keys=True, separators=(",", ":")) + "\n")
    for name in ("panel.py", "stage.py", "connect.py", "accounts.py"):
        shutil.copyfile(SOURCE / "card" / name, tree / name)
    if recovery:
        stage = tree / "stage.py"
        source = stage.read_text()
        for key, value in (("HELPER_FILE", helper), ("HELPER_SHA256", RECOVERY_SHA)):
            old = f'{key} = "{STAGE[key]}"'
            if source.count(old) != 1:
                raise ValueError("Unexpected stage layout")
            source = source.replace(old, f'{key} = "{value}"')
        stage.write_text(source)
        if identity.get("filename") != helper or identity.get("sha256") != RECOVERY_SHA:
            raise ValueError("Unexpected recovery kit identity")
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
    if sys.argv[1:] not in ([], ["--recovery"]):
        raise SystemExit("Use bundle.py [--recovery]")
    build(recovery=bool(sys.argv[1:]))

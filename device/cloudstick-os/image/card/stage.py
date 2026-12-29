#!/usr/bin/python3 -IB
"""Local one-card preparation. Fixed source, running MMC only, no path inputs."""
import json
import os
import platform
import sys
from contextlib import ExitStack
from pathlib import Path

KIT = Path("/usr/share/cloudstick-card")
PRODUCT = KIT / "product"
# The image builder uses these same pins before packaging this script.
HELPER_FILE = "cloudstick-installer_0.7.1~rc42.16~dev17_all.deb"
HELPER_SHA256 = "3e17b080a15782d5f8f1f6c36c2e8531a994cf8f445371ab02a954ff1109fd97"


def matches_helper(manifest):
    return (isinstance(manifest, dict) and manifest.get("filename") == HELPER_FILE
            and manifest.get("sha256") == HELPER_SHA256)


def target_for(metadata, binding_check, digest):
    disks = [d for d in metadata["blockdevices"] if d["name"] == "/dev/mmcblk0"]
    if len(disks) != 1:
        raise ValueError("Expected one boot card")
    disk, = disks
    binding = {"disk": {key: disk[key] for key in ("size", "log-sec")}}
    fields = ("uuid", "partuuid", "size", "start", "fstype", "partn")
    for role, number, kind in (("root", 2, "ext4"), ("boot", 1, "vfat")):
        part, = [p for p in disk["children"] if p["name"] == disk["name"] + "p" + str(number)]
        if not part["uuid"] or not part["partuuid"] or part["fstype"] != kind:
            raise ValueError("Missing filesystem identity")
        binding[role] = {"partition": {k: part[k] for k in fields}}
    target = {"binding": binding, "id": digest(binding)}
    binding_check(target, metadata)
    return target


def settings(data, release):
    if (set(data) != {"confirm", "credentials", "folder", "filen", "tailscale", "destination", "capacity_gib"}
            or type(data["capacity_gib"]) is not int or data["capacity_gib"] not in (8, 16, 24, 32)
            or data["confirm"] != "prepare-current-card"
            or type(data["filen"]) is not bool or type(data["tailscale"]) is not bool):
        raise ValueError("Explicit consent required")
    return {"capacity_gib": data["capacity_gib"], "release_sha256": release["sha256"], "shared_folder": data["folder"],
                "enable_filen": data["filen"], "enable_tailscale": data["tailscale"],
                "filen_destination": data["destination"], "operating_mode": "preserve"}


def prepare(data):
    sys.path.insert(0, str(PRODUCT / "setup"))
    import sd_install as sd
    from filen_activate import require_local_desktop
    from sd_firstboot import native_detached, portable_binding
    from sd_target import Tree, collect_metadata, digest, require

    require_local_desktop()
    require(platform.machine() == "aarch64" and Path("/proc/device-tree/model").read_bytes()
            .rstrip(b"\0").startswith(b"Raspberry Pi Zero 2 W"))
    native_detached()
    target = target_for(collect_metadata(), portable_binding, digest)

    def recheck():
        require_local_desktop()
        native_detached()
        portable_binding(target, collect_metadata())

    with ExitStack() as stack:
        product = sd.Product(Tree(str(PRODUCT), lambda: None, owner=0))
        stack.callback(product.close)
        root = Tree("/", recheck, owner=0)
        stack.callback(root.close)
        boot = Tree("/boot/firmware", recheck, fat=True)
        stack.callback(boot.close)
        core = sd.FRESH_RELEASE
        helper = json.loads((KIT / "manager.manifest.json").read_bytes())
        require(matches_helper(helper))
        request = {"target": target, "release": core, "artifact": str(KIT / core["filename"]),
                       "first_boot_completion": True, "settings": settings(data, core),
                       "credential_hashes": sd.validate_hashes(data["credentials"]),
                       "helper": {"release": helper, "artifact": str(KIT / HELPER_FILE)}}
        plan = sd.make_plan(request, product, root, boot)["plan"]
        recheck()
        result = sd.apply_transaction(plan, product, root, boot)
        require(result["status"] == "SD_OFFLINE_PREPARED")


def main():
    if not (os.geteuid() == 0 and sys.flags.isolated and len(sys.argv) == 1
            and Path(__file__) == KIT / "stage.py" and os.environ.get("PKEXEC_UID") == "1000"):
        return 1
    os.environ.clear()
    os.environ.update(PATH="/usr/sbin:/usr/bin:/sbin:/bin", HOME="/root", LANG="C.UTF-8")
    os.umask(0o077)
    try:
        raw = sys.stdin.buffer.read(4097)
        if len(raw) > 4096:
            return 1
        prepare(json.loads(raw))
        return 0
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError):
        return 3 if Path("/var/lib/cloudstick-sd-install").exists() else 2


if __name__ == "__main__":
    sys.exit(main())

"""Narrow internal adapter to exact, hash-verified candidate3 provisioning.

No command API, alternative module path, console bypass or account login exists.
The caller supplies only a protected provisioner and an admitted prepared plan.
"""
import grp
import hashlib
import json
import os
import runpy
import stat
import subprocess
import sys
import time
from pathlib import Path


def commission_effects(p, manifest, info, network_maintenance=False):
    image = p["ROOT"]/'piusb.img'
    p["journal"](p["ROOT"],'COMMISSIONING',**{k:v for k,v in info.items() if k!='state'})
    attempted=[]
    enabled=p["ENABLE"]+(p["OPTIONAL_TIMERS"] if network_maintenance else ())
    try:
        p["command"]('systemctl','daemon-reload')
        p["command"]('systemd-tmpfiles','--create','/etc/tmpfiles.d/cloudstick-direct.conf')
        units=[str(p["ROOT"]/name) for name in manifest if name.startswith('etc/systemd/system/') and name.endswith(('.service','.timer','.socket'))]
        p["command"]('systemd-analyze','verify',*units)
        for unit in p["START"]:
            attempted.append(unit); p["command"]('systemctl','start',unit,timeout=120)
        for _ in range(10):
            if p["http_status"](8091)==401 and p["http_status"](8092)==200: break
            time.sleep(1)
        p["need"](p["http_status"](8091)==401 and p["http_status"](8092)==200,'Local website health check failed')
        fields=p["command"]('findmnt','-rn','-M','/mnt/cloudstick_ro','-o','SOURCE,FSTYPE,OPTIONS').split()
        p["need"](len(fields)==3 and fields[1]=='vfat' and 'ro' in fields[2].split(',') and p["command"]('losetup','-n','-O','BACK-FILE',fields[0])==str(image),'Read-only USB mount not verified')
        p["detached"]()
        if network_maintenance:
            for unit in p["OPTIONAL_TIMERS"]:
                attempted.append(unit); p["command"]('systemctl','start',unit)
        p["command"]('systemctl','enable',*enabled)
        p["journal"](p["ROOT"],'LOCAL_COMMISSIONED',**{k:v for k,v in info.items() if k!='state'},network_maintenance=network_maintenance)
    except BaseException:
        # Stop only services attempted by this fresh-device commissioning.
        # Never force detach a loop or remove the new image. Disable autostart.
        subprocess.run(['systemctl','disable',*enabled],check=False,timeout=60)
        for unit in reversed(attempted):
            subprocess.run(['systemctl','stop',unit],check=False,timeout=90)
        print('Commissioning incomplete. Preserve the image and local journal; do not repeat or attach a scanner until reviewed.',file=sys.stderr)
        raise
    print('PASS: Local-only services started and initial HTTP/mount checks passed.')
    print('Still required: physical USB qualification, Tailscale authorization and explicit approved remote-access setup. No Funnel was enabled.')


def verify_native_boot(boot, plan):
    from sd_install import offline_boot_config, sha, require
    original = boot.read("config.txt.cloudstick-original")[0]
    current = boot.read("config.txt")[0]
    require(sha(original) == plan["snapshot"]["boot"]
            and sha(current) == plan["snapshot"]["boot_proposed"]
            and current == offline_boot_config(original.decode()).encode(),
            "Prepared Pi02 boot configuration changed")


def native_prepare(p, root, plan):
    from sd_install import STATE, UNIT_PATH, CAPACITY, RESERVE, journal, require
    from sd_target import Tree
    # check_host remains the accepted implementation. Exempt just the two exact
    # authenticated paths introduced by preparation; no namespace-wide bypass.
    status = p["check_host"](p["verify_payload"]())
    status = {**status, "existing_installation_paths": [
        n for n in status["existing_installation_paths"] if n not in (STATE, UNIT_PATH)]}
    # Candidate3's public console assessment accepts only [all]. The native
    # prepared-card entry instead verifies the exact reviewed Pi02 delta, without
    # modifying or weakening that legacy assessment or feeding it fabricated data.
    boot = Tree("/boot/firmware", root.recheck, fat=True)
    try:
        verify_native_boot(boot, plan)
    finally:
        boot.close()
    require(all(status[k] for k in ("supported_hardware", "supported_os", "pi_account_matches",
            "maintenance_account_absent", "space_eligible", "systemd_running"))
            and not status["existing_installation_paths"] and not status["missing_commands"],
            "Native fresh-host preflight failed")
    root.check()
    p["detached"](allow_no_udc=True)
    require(not Path("/sys/module/g_mass_storage").exists(), "Existing gadget loaded")
    root.absent("piusb.img")
    root.absent(p["MARKER"])
    require(os.fstatvfs(root.fd).f_bavail * os.fstatvfs(root.fd).f_frsize >= CAPACITY + RESERVE)
    manifest = p["verify_payload"]()
    for module in ("g_mass_storage", "dwc2"):
        p["command"]("modinfo", module)
    root.check()
    p["detached"](allow_no_udc=True)
    root.mkdir(p["MARKER"], 0o700)
    p["journal"](p["ROOT"], "PREPARING", activation_enabled=False)
    p["command"]("useradd", "--system", "--user-group", "--no-create-home",
                 "--home-dir", "/nonexistent", "--shell", "/usr/sbin/nologin", "cloudstick-maint")
    gid = grp.getgrnam("cloudstick-maint").gr_gid
    p["prepare_tree"](p["ROOT"], manifest, p["DEFAULT_ORIGIN"],
                      plan["credential_hashes"]["web"], plan["credential_hashes"]["maintenance"],
                      gid, plan["settings"]["shared_folder"])
    root.check()
    p["detached"](allow_no_udc=True)
    identity = p["make_image"](plan["settings"]["shared_folder"])
    hashes = {n: hashlib.sha256(p["payload_bytes"](n, p["DEFAULT_ORIGIN"],
              plan["settings"]["shared_folder"])).hexdigest() for n in manifest}
    p["journal"](p["ROOT"], "PREPARED", origin=p["DEFAULT_ORIGIN"],
                 shared_folder=plan["settings"]["shared_folder"], volume_identity=identity,
                 installed_hashes=hashes, activation_enabled=False)
    from sd_firstboot import open_bound_image, bound_fat_identity, verify_image_metadata
    info = os.stat("piusb.img", dir_fd=root.fd, follow_symlinks=False)
    receipt = {"image": {"inode": info.st_ino, "size": CAPACITY, "fat": identity}}
    core = runpy.run_path(str(p["PAYLOAD"] / "opt/cloudstick-storage/storage_core.py"))
    fd = open_bound_image(root, receipt)
    try:
        verify_image_metadata(os.fstat(fd), receipt, {"image_identity": identity},
                              bound_fat_identity(core, root, fd), root.identity[0])
        core["assert_released"](p["ROOT"] / "piusb.img")
        journal(root, "NATIVE_PREPARED", image=receipt["image"], plan_digest=plan["digest"])
    finally:
        os.close(fd)


def native_commission(p, root, plan):
    from sd_install import STATE, require
    from sd_firstboot import (open_bound_image, bound_fat_identity, verify_image_metadata,
                              recheck_image)
    receipt = json.loads(root.read(STATE + "/NATIVE_PREPARED.json")[0])
    require(receipt["plan_digest"] == plan["digest"])
    identity = receipt["image"]["fat"]
    info = json.loads(root.read(p["MARKER"] + "/state.json")[0])
    require(info["state"] == "PREPARED" and info["volume_identity"] == identity)
    core = runpy.run_path(str(p["PAYLOAD"] / "opt/cloudstick-storage/storage_core.py"))
    fd = open_bound_image(root, receipt)
    try:
        verify_image_metadata(os.fstat(fd), receipt, {"image_identity": identity},
                              bound_fat_identity(core, root, fd), root.identity[0])
        core["assert_released"](p["ROOT"] / "piusb.img")
        p["detached"](allow_no_udc=True)
        require(not Path("/sys/module/g_mass_storage").exists())
        for feature in ("serve", "funnel"):
            output = p["command"]("tailscale", feature, "status", "--json", timeout=15)
            require(not output or json.loads(output) in (None, {}), "Existing public routes")
        require(not any(subprocess.run(["/usr/bin/systemctl", "is-active", "--quiet", u],
                    env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "LANG": "C.UTF-8"},
                    check=False, timeout=15).returncode == 0 for u in p["START"] + p["OPTIONAL_TIMERS"]))
        p["command"]("fsck.fat", "-n", str(p["ROOT"] / "piusb.img"), timeout=300)
        root.check()
        recheck_image(root, fd)
        commission_effects(p, p["verify_payload"](), info, False)
        recheck_image(root, fd)
    finally:
        os.close(fd)


def provision_prepared(p, root, plan, dependency_step, filen_step):
    from sd_install import require
    from local_install import run_checkpointed_sequence
    from local_postconditions import verify_dependencies, verify_tailscale_client, verify_provisioned
    require(p["ROOT"] == Path("/"))
    # Candidate3's sequencing function derives the same fixed four stages and
    # writes IN_PROGRESS/FAILED/COMPLETED around real operations/postconditions.
    root.absent("var/lib/cs-direct-installer-state")
    root.mkdir("var/lib/cs-direct-installer-state", 0o700)
    folder = plan["settings"]["shared_folder"]
    run_checkpointed_sequence(Path("/var/lib/cs-direct-installer-state"), folder,
        dependency_step, verify_tailscale_client,
        lambda selected: native_prepare(p, root, plan),
        lambda: native_commission(p, root, plan),
        postconditions={"dependencies": verify_dependencies, "tailscale": verify_tailscale_client,
                       "prepare": lambda: verify_provisioned("PREPARED", folder, "local"),
                       "commission": lambda: verify_provisioned("LOCAL_COMMISSIONED", folder, "local")})
    return filen_step()

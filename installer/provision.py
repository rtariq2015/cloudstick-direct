#!/usr/bin/env python3
"""Fresh Pi Zero 2 W provisioning candidate. Never upgrades a deployed device.

plan is read-only; prepare creates a new offline installation only; commission
is a separate local-console action. No Funnel, Wi-Fi credentials, remote repair
privileges or live restoration activation are enabled by this installer.
"""
import argparse
import getpass
import grp
import hashlib
import json
import os
import pwd
import re
import runpy
import secrets
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
import fcntl

BASE = Path(__file__).resolve().parent
PAYLOAD = BASE / 'payload'
GIB = 1024**3
CAPACITY = 16 * GIB
RESERVE = 10 * GIB + 256 * 1024**2
MARKER = 'var/lib/cloudstick-provision'
ORIGIN_PLACEHOLDER = 'https://cloudstick.invalid'
DEFAULT_ORIGIN = 'https://cloudstick.invalid'
LEGACY_MASK = 'etc/systemd/system/cloudstick.service'
ROOT = Path('/')
TOOLS = ('python3','mkfs.fat','fsck.fat','mmd','mdir','modinfo','modprobe',
         'mount','umount','losetup','findmnt','flock','systemctl','systemd-tmpfiles',
         'systemd-analyze','nmcli','curl','tailscale','zstd','useradd','ps')
START = ('cloudstick-gadget.service','cloudstick-direct-refresh.service',
         'cloudstick-direct-ui.service','cloudstick-maintenance.socket',
         'cloudstick-direct-refresh.timer','cloudstick-backup-status.service',
         'cloudstick-backup-status.timer')
OPTIONAL_TIMERS = ('cloudstick-guardian.timer','cloudstick-clock.timer')
ENABLE = ('cloudstick-gadget.service','cloudstick-direct-ui.service',
          'cloudstick-maintenance.socket','cloudstick-direct-refresh.timer',
          'cloudstick-backup-status.timer')
NEW_DIRS = {
 'opt/cloudstick':0o755, 'opt/cloudstick-guardian':0o755,
 'opt/cloudstick-storage':0o755, 'opt/cloudstick-maintenance':0o755,
 'usr/local/lib/cloudstick':0o755, 'home/pi/cloudstick-direct-v2':0o755,
 'etc/cloudstick-auth':0o750,
 'var/cloudstick':0o755, 'var/lib/cloudstick-storage':0o700,
 'var/lib/cloudstick-storage/operations':0o700,
 'var/backups/cloudstick':0o700, 'var/backups/cloudstick/verified-backups':0o700,
 'var/lib/cloudstick-desktop':0o700, 'var/lib/cloudstick-maintenance':0o700,
 'var/lib/cloudstick-guardian':0o755, 'var/lib/cloudstick-public-status':0o755,
 'mnt/cloudstick_ro':0o755,
 'var/lib/cloudstick-public-probe':0o700,
}
NEW_FILES = ('piusb.img', 'etc/cloudstick-auth/credentials.json',
             'opt/cloudstick-maintenance/auth.json',
             'opt/cloudstick-storage/backup_registry.json',
             'var/cloudstick/software-install.lock', LEGACY_MASK)

def need(ok, msg):
    if not ok: raise RuntimeError(msg)

def command(*args, timeout=120):
    return subprocess.run(args, check=True, text=True, capture_output=True,
                          timeout=timeout).stdout.strip()

def exists(p):
    return os.path.lexists(p)

def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def origin_value(value):
    # Optional future endpoint name is just a configuration string; never
    # registers a DNS name or enables a tunnel. Reject code/URL injection.
    if value == DEFAULT_ORIGIN: return value
    need(re.fullmatch(r'https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ts\.net', value),
         'Use an exact HTTPS Tailscale DNS name, or the default .invalid name')
    return value

def shared_folder_value(value):
    need(
        isinstance(value, str)
        and re.fullmatch(r'[A-Za-z0-9_-]{1,64}', value),
        'Invalid shared folder name'
    )
    reserved = {
        'CON', 'PRN', 'AUX', 'NUL',
        *(f'COM{i}' for i in range(1, 10)),
        *(f'LPT{i}' for i in range(1, 10)),
    }
    need(value.upper() not in reserved,
         'Reserved FAT folder name')
    return value


def payload_bytes(name, origin, shared_folder='qualification'):
    shared_folder = shared_folder_value(shared_folder)
    data=(PAYLOAD/name).read_bytes()

    if name == 'etc/systemd/system/cloudstick-direct-ui.service':
        old = b'CLOUDSTICK_SHARED_FOLDER=qualification'
        need(data.count(old) == 1,
             'Unexpected shared folder template')
        data = data.replace(
            old,
            b'CLOUDSTICK_SHARED_FOLDER='
            + shared_folder.encode('ascii'),
            1
        )
    if name in ('home/pi/cloudstick-direct-v2/server.py','opt/cloudstick-guardian/guardian.py'):
        data=data.replace(ORIGIN_PLACEHOLDER.encode(),origin.encode())
        compile(data,name,'exec')
    return data

def verify_payload():
    # Reuse the existing verified baseline's inventory and engine-pin checks.
    return runpy.run_path(str(BASE/'install.py'))['verify']()

def collisions(root, manifest):
    paths=set(NEW_DIRS)|set(NEW_FILES)|set(manifest)|{MARKER}
    for parent in ('etc/systemd/system','usr/lib/systemd/system','lib/systemd/system'):
        p=root/parent
        if p.is_dir():
            for item in p.glob('cloudstick*'):
                paths.add(item.relative_to(root).as_posix())
    # No wildcard removal: any former installation is a stop condition.
    for parent in ('opt','var/lib','var/backups','etc'):
        p=root/parent
        if p.is_dir():
            for item in p.glob('cloudstick*'):
                paths.add(item.relative_to(root).as_posix())
    return sorted(name for name in paths if exists(root/name))

def credentials(username, password, maintenance_password):
    need(re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',username), 'Invalid website username')
    need(12<=len(password)<=256 and 12<=len(maintenance_password)<=256,
         'Passwords must be 12–256 characters')
    need(password!=maintenance_password,'Use distinct passwords')
    salt1=secrets.token_bytes(32); salt2=secrets.token_bytes(32)
    return ({'username':username,'salt':salt1.hex(),'iterations':600000,
             'password_hash':hashlib.pbkdf2_hmac('sha256',password.encode(),salt1,600000).hex()},
            {'salt':salt2.hex(),'hash':hashlib.pbkdf2_hmac('sha256',maintenance_password.encode(),salt2,250000).hex()})

def encode_json(data):
    return (json.dumps(data,indent=2,sort_keys=True)+'\n').encode()

def safe_parent(root, p):
    # Reject symlinked or unexpected writable ancestors. The only exception
    # is /home/pi, whose unprivileged website runs as pi, never as root.
    for parent in reversed(p.parents):
        if parent==root or not parent.is_relative_to(root): continue
        s=parent.lstat()
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode),
             'Unsafe parent: '+str(parent))
        if parent==root/'home/pi':
            need(s.st_uid==1000 and not s.st_mode&0o022,'Unsafe pi home')
        else:
            need(s.st_uid==os.geteuid() and not s.st_mode&0o022,
                 'Unprotected parent: '+str(parent))

def mkdir(root, name, mode):
    p=root/name
    if exists(p):
        safe_parent(root,p)
        s=p.lstat(); need(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and not s.st_mode&0o022,'Unsafe existing directory: '+str(p))
        return
    if not p.parent.exists(): mkdir(root,p.parent.relative_to(root).as_posix(),0o755)
    safe_parent(root,p)
    p.mkdir(mode=mode)
    os.chmod(p,mode)
    syncdir(p.parent)

def write_new(root,name,data,mode,gid=None):
    p=root/name
    if not p.parent.exists(): mkdir(root,p.parent.relative_to(root).as_posix(),0o755)
    safe_parent(root,p)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'wb') as f:
        if gid is not None: os.fchown(f.fileno(),-1,gid)
        os.fchmod(f.fileno(),mode)
        f.write(data); f.flush(); os.fsync(f.fileno())
    syncdir(p.parent)

def journal(root,state,**data):
    p=root/MARKER
    name=p/('state-'+secrets.token_hex(8)+'.tmp')
    with name.open('xb') as f:
        f.write(encode_json(dict(state=state,**data)))
        f.flush(); os.fsync(f.fileno())
    os.replace(name,p/'state.json'); syncdir(p)

def read_os():
    try:
        return dict(line.split('=',1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    except OSError: return {}

def boot_status():
    p = Path('/boot/firmware/config.txt')

    try:
        original = p.read_text()
    except (OSError, UnicodeError):
        return {
            'readable': False,
            'dwc2_lines': [],
        }

    # Load the same conservative boot assessment
    # used by the integrated installer.
    setup = str(BASE / 'setup')
    sys.path.insert(0, setup)

    try:
        assess = runpy.run_path(
            str(BASE / 'setup/boot_readiness.py')
        )['assess_boot_configuration']

        result = assess(original, True)
    finally:
        sys.path.remove(setup)

    lines = [
        x.strip()
        for x in original.splitlines()
        if re.match(
            r'^\s*dtoverlay\s*=\s*dwc2(?:,|\s*$)',
            x,
        )
    ]

    return {
        'readable': True,
        'dwc2_lines': lines if result['ready'] else [],
        'configuration_state': result['state'],
    }


def check_host(manifest):
    try: model=Path('/proc/device-tree/model').read_bytes().rstrip(b'\0').decode()
    except OSError: model='unavailable'
    osinfo=read_os()
    try:
        pi=pwd.getpwnam('pi'); account=pi.pw_uid==1000 and pi.pw_gid==1000 and pi.pw_dir=='/home/pi' and grp.getgrgid(1000).gr_name=='pi'
    except KeyError: account=False
    try: pwd.getpwnam('cloudstick-maint'); maint_absent=False
    except KeyError: maint_absent=True
    try: grp.getgrnam('cloudstick-maint'); maint_absent=False
    except KeyError: pass
    return {'hardware':model,'supported_hardware':model.startswith('Raspberry Pi Zero 2 W'),
            'supported_os':osinfo.get('VERSION_ID','').strip('"')=='13' and os.uname().machine=='aarch64',
            'pi_account_matches':account,'maintenance_account_absent':maint_absent,
            'existing_installation_paths':collisions(ROOT,manifest),
            'missing_commands':[x for x in TOOLS if not shutil.which(x)],
            'available_bytes':shutil.disk_usage('/').free,'required_bytes':CAPACITY+RESERVE,
            'space_eligible':shutil.disk_usage('/').free>=CAPACITY+RESERVE,
            'boot':boot_status(),'systemd_running':Path('/run/systemd/system').is_dir()}

def ready_for_prepare(status):
    return (status['supported_hardware'] and status['supported_os'] and status['pi_account_matches']
            and status['maintenance_account_absent'] and not status['existing_installation_paths']
            and not status['missing_commands'] and status['space_eligible'] and status['systemd_running']
            and status['boot']['readable'] and bool(status['boot']['dwc2_lines']))

def physical_console():
    # Reuse existing local-console authorization, without changing its policy.
    runpy.run_path(str(PAYLOAD/'opt/cloudstick-storage/CloudStick_Storage_Stage09.py'))['physical_console']()

def detached(allow_no_udc=False):
    controllers=list(Path('/sys/class/udc').glob('*/state'))
    need((controllers or allow_no_udc) and all(p.read_text().strip()=='not attached' for p in controllers),'USB controller not confirmed detached')
    for f in Path('/sys/kernel/config/usb_gadget').glob('*/UDC'):
        need(not f.read_text().strip(),'Another gadget is bound')

def prepare_tree(root,manifest,origin,web,maint,maint_gid,shared_folder='qualification'):
    # Called after the real fresh-device gate and a durable PREPARING record.
    for name,mode in NEW_DIRS.items(): mkdir(root,name,mode)
    probe=root/"var/lib/cloudstick-public-probe"
    os.chown(probe,1000,1000); os.chmod(probe,0o700)
    authdir=root/'etc/cloudstick-auth'; os.chown(authdir,-1,1000); os.chmod(authdir,0o750)
    for name,rec in manifest.items():
        write_new(root,name,payload_bytes(name,origin,shared_folder),rec['mode'])
    write_new(root,'etc/cloudstick-auth/credentials.json',encode_json(web),0o640,1000)
    write_new(root,'opt/cloudstick-maintenance/auth.json',encode_json(maint),0o640,maint_gid)
    write_new(root,'opt/cloudstick-storage/backup_registry.json',b'{}\n',0o600)
    write_new(root,'var/cloudstick/software-install.lock',b'',0o600)
    p=root/LEGACY_MASK; safe_parent(root,p); p.symlink_to('/dev/null'); syncdir(p.parent)

def make_image(shared_folder='qualification'):
    shared_folder = shared_folder_value(shared_folder)
    core=runpy.run_path(str(PAYLOAD/'opt/cloudstick-storage/storage_core.py'))
    work=ROOT/MARKER
    partial=work/'new-usb.partial.img'
    need(shutil.disk_usage('/').free>=CAPACITY+RESERVE,'Insufficient image space')
    need(work.stat().st_dev==ROOT.stat().st_dev,'Image must be on the root filesystem')
    ident={'label':'CLOUDSTICK','serial':secrets.token_hex(4).upper(),'sector_bytes':512,'sectors_per_cluster':8}
    print('Creating a new 16 GiB FAT32 image; no existing image will be overwritten.',flush=True)
    core['format_matching'](partial,CAPACITY,ident)
    # mtools writes to the detached regular image, no loop mount needed.
    command('mmd','-i',str(partial),'::'+shared_folder)
    command('mdir','-i',str(partial),'::'+shared_folder)
    command('fsck.fat','-n',str(partial),timeout=300)
    core['flush_image'](partial)
    need(core['fat_identity'](partial)==ident,'FAT identity mismatch')
    need(shutil.disk_usage('/').free>=RESERVE,'Protected storage reserve violated')
    # Link is atomic and refuses a preexisting live filename; only a new image
    # is ever published. No existing USB image is renamed or replaced.
    os.link(partial,ROOT/'piusb.img',follow_symlinks=False)
    syncdir(ROOT); partial.unlink(); syncdir(work)
    return ident

def prompt_password(label):
    a=getpass.getpass(label+': '); b=getpass.getpass('Confirm '+label+': ')
    need(a==b,'Passwords did not match'); return a

def prepare(manifest,origin,shared_folder='qualification'):
    shared_folder = shared_folder_value(shared_folder)
    need(os.geteuid()==0,'Root required for fresh provisioning')
    status=check_host(manifest)
    need(ready_for_prepare(status),'Fresh-device preflight failed; use plan to see blockers. Never run prepare on the working Pi.')
    physical_console(); detached(allow_no_udc=True)
    need(input('Type PREPARE-NEW-CLOUDSTICK to create a NEW blank 16 GiB USB: ').strip()=='PREPARE-NEW-CLOUDSTICK','Not authorized')
    user=input('New website username [cloudstick]: ').strip() or 'cloudstick'
    web,maint=credentials(user,prompt_password('New website password'),prompt_password('New maintenance password'))
    command('modinfo','g_mass_storage'); command('modinfo','dwc2')
    need(not Path('/sys/module/g_mass_storage').exists(),'Existing mass-storage gadget is loaded')
    # Check again immediately before persistent changes; a second attempt
    # refuses the exclusive marker directory even if the first is interrupted.
    need(ready_for_prepare(check_host(manifest)),'Fresh-device state changed')
    detached(allow_no_udc=True)
    need(not Path('/sys/module/g_mass_storage').exists(),'Mass-storage gadget became active')
    (ROOT/MARKER).mkdir(mode=0o700); syncdir((ROOT/MARKER).parent)
    journal(ROOT,'PREPARING',activation_enabled=False)
    try:
        command('useradd','--system','--user-group','--no-create-home','--home-dir','/nonexistent','--shell','/usr/sbin/nologin','cloudstick-maint')
        gid=grp.getgrnam('cloudstick-maint').gr_gid
        prepare_tree(ROOT,manifest,origin,web,maint,gid,shared_folder)
        identity=make_image(shared_folder)
        hashes={name:hashlib.sha256(payload_bytes(name,origin,shared_folder)).hexdigest() for name in manifest}
        journal(ROOT,'PREPARED',origin=origin,shared_folder=shared_folder,volume_identity=identity,installed_hashes=hashes,activation_enabled=False)
    except BaseException:
        print('Preparation incomplete; no services were started. Preserve the fresh-device marker for local review; do not rerun blindly.',file=sys.stderr)
        raise
    print('PASS: Fresh device prepared; no USB or CloudStick services were started or enabled.')
    print('No Tailscale login, Funnel, privileged web repairs, or desktop switching enabled. See ../docs/INSTALLATION.md for local commissioning.')

def http_status(port):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open('http://127.0.0.1:'+str(port)+'/',timeout=5) as r: return r.status
    except urllib.error.HTTPError as e:
        with e:
            return e.code
    except OSError: return 0

def commission(manifest,network_maintenance=False):
    need(os.geteuid()==0,'Root required')
    need(Path('/proc/device-tree/model').read_bytes().rstrip(b'\0').decode().startswith('Raspberry Pi Zero 2 W'),'Unsupported hardware')
    physical_console(); detached(allow_no_udc=True)
    marker=ROOT/MARKER; ms=marker.lstat()
    need(marker.resolve()==marker and stat.S_ISDIR(ms.st_mode) and ms.st_uid==0 and stat.S_IMODE(ms.st_mode)==0o700,'Unsafe fresh-device marker')
    p=marker/'state.json'; s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid==0 and not s.st_mode&0o077,'Unsafe preparation state')
    info=json.loads(p.read_text()); need(info['state']=='PREPARED','No uncommissioned fresh installation; no changes made')
    need(info['installed_hashes'].keys()==manifest.keys(),'Installation inventory mismatch')
    for name,sha in info['installed_hashes'].items():
        f=ROOT/name; need(f.resolve()==f and f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==sha,'Installed source differs: '+name)
    image=ROOT/'piusb.img'; st=image.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1 and st.st_size==CAPACITY and not st.st_mode&0o077,'Unexpected USB image')
    core=runpy.run_path(str(PAYLOAD/'opt/cloudstick-storage/storage_core.py'))
    core['assert_released'](image)
    need(core['fat_identity'](image)==info['volume_identity'],'Unexpected FAT identity')
    need(not Path('/sys/module/g_mass_storage').exists(),'Gadget is already loaded')
    # Refuse pre-existing Tailscale Serve/Funnel routes. Do not change them.
    for feature in ('serve','funnel'):
        existing=command('tailscale',feature,'status','--json',timeout=15)
        need(not existing or json.loads(existing) in (None,{}),'Existing Tailscale routes; local commissioning requires review')
    command('fsck.fat','-n',str(image),timeout=300)
    need(not any(subprocess.run(['systemctl','is-active','--quiet',u]).returncode==0 for u in START+OPTIONAL_TIMERS),'A CloudStick service is already running')
    need(input('Type COMMISSION-LOCAL-CLOUDSTICK to start LOCAL services (scanner disconnected): ').strip()=='COMMISSION-LOCAL-CLOUDSTICK','Not authorized')
    if network_maintenance:
        need(input('Type ENABLE-CLOCK-AND-WIFI to opt into clock recovery and saved Wi-Fi failover: ').strip()=='ENABLE-CLOCK-AND-WIFI','Not authorized')
    journal(ROOT,'COMMISSIONING',**{k:v for k,v in info.items() if k!='state'})
    attempted=[]
    enabled=ENABLE+(OPTIONAL_TIMERS if network_maintenance else ())
    try:
        command('systemctl','daemon-reload')
        command('systemd-tmpfiles','--create','/etc/tmpfiles.d/cloudstick-direct.conf')
        units=[str(ROOT/name) for name in manifest if name.startswith('etc/systemd/system/') and name.endswith(('.service','.timer','.socket'))]
        command('systemd-analyze','verify',*units)
        for unit in START:
            attempted.append(unit); command('systemctl','start',unit,timeout=120)
        for _ in range(10):
            if http_status(8091)==401 and http_status(8092)==200: break
            time.sleep(1)
        need(http_status(8091)==401 and http_status(8092)==200,'Local website health check failed')
        fields=command('findmnt','-rn','-M','/mnt/cloudstick_ro','-o','SOURCE,FSTYPE,OPTIONS').split()
        need(len(fields)==3 and fields[1]=='vfat' and 'ro' in fields[2].split(',') and command('losetup','-n','-O','BACK-FILE',fields[0])==str(image),'Read-only USB mount not verified')
        detached()
        if network_maintenance:
            for unit in OPTIONAL_TIMERS:
                attempted.append(unit); command('systemctl','start',unit)
        command('systemctl','enable',*enabled)
        journal(ROOT,'LOCAL_COMMISSIONED',**{k:v for k,v in info.items() if k!='state'},network_maintenance=network_maintenance)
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

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['plan','prepare','commission'])
    parser.add_argument('--origin',default=DEFAULT_ORIGIN)
    parser.add_argument('--shared-folder',default=None,
                        help='USB and website shared folder for fresh preparation')
    parser.add_argument('--network-maintenance',action='store_true')
    a=parser.parse_args()
    if a.action == 'commission' and a.shared_folder is not None:
        parser.error('Shared folder cannot change during commissioning')
    shared_folder = shared_folder_value(
        a.shared_folder if a.shared_folder is not None
        else 'qualification'
    )
    origin=origin_value(a.origin)
    manifest=verify_payload()
    if a.action=='plan':
        status=check_host(manifest); status['fresh_prepare_eligible']=bool(ready_for_prepare(status)); status['installer_enables_public_exposure']=False
        status['planned_shared_folder']=shared_folder
        print(json.dumps(status,indent=2)); print('Read-only plan; no files or services changed.'); return
    if a.action=='prepare': prepare(manifest,origin,shared_folder)
    else: commission(manifest,a.network_maintenance)

if __name__=='__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as e:
        print('STOP:',e,file=sys.stderr); sys.exit(1)

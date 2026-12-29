#!/usr/bin/env python3
"""CloudStick Storage Manager V0.4. Offline image preparation and disposable tests.
No live-image writes, service changes, installation, or activation code.
Production preparation requires persistent maintenance masks and physical disconnection.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import uuid
import time
from contextlib import contextmanager

GIB = 1024**3
MIB = 1024**2
RESERVE = 10 * GIB
LIVE = Path('/piusb.img')
PAUSE = Path('/var/lib/cloudstick-desktop/paused')
LOCKS = (Path('/run/cloudstick-backup.lock'), Path('/var/cloudstick/software-install.lock'))
SERVICES = ('cloudstick-gadget.service', 'cloudstick-direct-refresh.timer',
            'cloudstick-direct-refresh.service', 'cloudstick.service',
            'cloudstick-lite-backup.timer', 'cloudstick-lite-export.timer',
            'cloudstick-lite-backup.service', 'cloudstick-lite-export.service',
            'cloudstick-guardian.timer', 'cloudstick-guardian.service',
            'cloudstick-maintenance.socket', 'cloudstick-maintenance.service')


def run(*args, timeout=120):
    return subprocess.run(args, check=True, text=True, capture_output=True,
                          timeout=timeout).stdout.strip()


def capacities(current, available):
    return [{'gib': n, 'remaining_bytes': available-n*GIB,
             'eligible_by_space_only': n*GIB > current and available-n*GIB >= RESERVE}
            for n in (8, 16, 24, 32)]


def audit():
    """No locking, mounting, hashing of live contents, or modifications."""
    s = LIVE.lstat()
    if not stat.S_ISREG(s.st_mode):
        raise RuntimeError('Backing image is not a regular file; audit refused.')
    disk = shutil.disk_usage(LIVE.parent)
    services = {}
    for unit in SERVICES:
        try:
            services[unit] = run('systemctl','show','--property=ActiveState','--value',unit, timeout=10)
        except (OSError, subprocess.SubprocessError):
            services[unit] = 'unknown'
    controllers = {}
    for path in Path('/sys/class/udc').glob('*/state'):
        try:
            controllers[path.parent.name] = path.read_text().strip()
        except OSError:
            controllers[path.parent.name] = 'unknown'
    locks = {}
    for path in LOCKS:
        try:
            info = path.lstat()
            locks[str(path)] = {'regular': stat.S_ISREG(info.st_mode), 'inode': info.st_ino, 'uid': info.st_uid}
        except OSError:
            locks[str(path)] = None
    return {'version':'storage-stage-0.3', 'mode':'READ_ONLY_AUDIT',
            'image_bytes':s.st_size, 'image_allocated_bytes':s.st_blocks*512,
            'disk_available_bytes':disk.free, 'reserve_bytes':RESERVE,
            'capacity_options':capacities(s.st_size, disk.free),
            'desktop_pause_marker_exists':PAUSE.exists(), 'locks':locks,
            'usb_controller_states':controllers, 'service_states':services,
            'tools':{x:bool(shutil.which(x)) for x in ('mkfs.fat','fsck.fat','rsync','mount','umount','mountpoint','losetup','blkid','findmnt')},
            'activation_allowed':False,
            'note':'Capacity is a space estimate only. USB state is not physical disconnection proof. No live changes supported.'}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        while True:
            chunk=f.read(256*1024)
            if not chunk: break
            h.update(chunk)
    return h.hexdigest()


def inventory(root):
    """Test fixture file/directory inventory, no symlinks or special entries."""
    result = {}
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            p = Path(base)/name
            s = p.lstat()
            rel = p.relative_to(root).as_posix()
            if stat.S_ISDIR(s.st_mode):
                result[rel] = ('directory',)
            elif stat.S_ISREG(s.st_mode):
                result[rel] = ('file',s.st_size,digest(p),int(s.st_mtime))
            else:
                raise RuntimeError('Unexpected non-regular entry in fixture')
    return result


def verify(left, right):
    if left.keys() != right.keys():
        raise RuntimeError('Directory or file inventory mismatch')
    for key, entry in left.items():
        other=right[key]
        if entry[0] != other[0] or entry[:3] != other[:3]:
            raise RuntimeError('Content or type mismatch')
        if entry[0]=='file' and abs(entry[3]-other[3])>2:
            raise RuntimeError('File modification time mismatch')


def populate(root):
    (root/'QA'/'Monthly').mkdir(parents=True)
    (root/'Empty folder').mkdir()
    (root/'QA'/'Daily test.pdf').write_bytes(b'%PDF synthetic fixture only\n'*300)
    (root/'QA'/'Monthly'/'report.txt').write_text('Synthetic monthly test\n')
    (root/'QA'/'zero.bin').touch()
    (root/'QA'/'Unicode caf\u00e9.txt').write_text('Synthetic Unicode filename')
    (root/'QA'/'Hidden test.txt').write_text('Synthetic file, not actual QA data')
    for p in root.rglob('*'):
        if p.is_file(): os.utime(p,(1700000000,1700000000))


def allocate(path, size):
    with path.open('xb') as f:
        os.posix_fallocate(f.fileno(),0,size)
        os.fsync(f.fileno())
    run('mkfs.fat','-F','32','-n','CSLAB',str(path))


@contextmanager
def mounted(image, target, read_only):
    # These paths are generated internally inside a private disposable directory.
    options='loop,nosuid,nodev,noexec,noatime,utf8=1,'+('ro' if read_only else 'rw')
    run('mount','-t','vfat','-o',options,str(image),str(target))
    try:
        yield target
    finally:
        run('umount',str(target))  # Never force/lazy unmount.


def lab_test():
    if os.geteuid()!=0:
        raise RuntimeError('Lab requires local root privileges for disposable loop mounts')
    for tool in ('mkfs.fat','fsck.fat','rsync','mount','umount','mountpoint','losetup','blkid','findmnt'):
        if not shutil.which(tool): raise RuntimeError('Missing lab tool: '+tool)
    base=Path('/var/tmp')
    if shutil.disk_usage(base).free < RESERVE+384*MIB:
        raise RuntimeError('Insufficient free space for lab and reserve')
    work=Path(tempfile.mkdtemp(prefix='cloudstick-storage-lab-',dir=base))
    # Retain the workspace on any failure: no recursive deletion of potentially mounted data.
    print('Disposable lab directory:', work, flush=True)
    src,dst=work/'source.img',work/'expanded.img'
    a,b=work/'source-mount',work/'target-mount'
    a.mkdir(); b.mkdir()
    allocate(src,128*MIB)
    allocate(dst,256*MIB)
    with mounted(src,a,False): populate(a)
    run('fsck.fat','-n',str(src))
    before=digest(src)
    with mounted(src,a,True), mounted(dst,b,False):
        expected=inventory(a)
        run('rsync','-rt','--modify-window=2','--',str(a)+'/',str(b)+'/')
        verify(expected,inventory(b))
    run('fsck.fat','-n',str(dst))
    with mounted(dst,b,True):
        verify(expected,inventory(b))
        actual_capacity=os.statvfs(b).f_blocks*os.statvfs(b).f_frsize
    if actual_capacity <= 240*MIB or digest(src)!=before:
        raise RuntimeError('Capacity or source preservation verification failed')
    for target in (a,b):
        # rmdir also refuses a still-mounted mount point; do not use rmtree here.
        check=subprocess.run(['/usr/bin/mountpoint','-q',str(target)],capture_output=True)
        if check.returncode!=32: raise RuntimeError('Cannot confirm lab mount is released')
        target.rmdir()
    for img in (src,dst):
        if run('losetup','-j',str(img)): raise RuntimeError('Lab loop still attached')
    src.unlink(); dst.unlink(); work.rmdir()
    print(json.dumps({'result':'LAB_PASS','source_mib':128,'target_mib':256,
                      'files_verified':sum(v[0]=='file' for v in expected.values()),
                      'directories_verified':sum(v[0]=='directory' for v in expected.values()),
                      'source_image_sha256_unchanged':True,'fat_checks_passed':True,
                      'new_filesystem_capacity_bytes':actual_capacity,
                      'live_image_modified':False,'services_modified':False},indent=2))


def self_test():
    assert [x['gib'] for x in capacities(4*GIB,41*GIB) if x['eligible_by_space_only']]==[8,16,24]
    assert not any(x['eligible_by_space_only'] for x in capacities(32*GIB,100*GIB))
    assert capacities(4*GIB,18*GIB)[0]['eligible_by_space_only']
    assert not capacities(4*GIB,18*GIB-1)[0]['eligible_by_space_only']
    with tempfile.TemporaryDirectory(prefix='cs-storage-selftest-') as d:
        a,b=Path(d)/'a',Path(d)/'b'; a.mkdir(); populate(a)
        shutil.copytree(a,b,copy_function=shutil.copy2)
        expected=inventory(a)
        verify(expected,inventory(b))
        p=b/'QA'/'Monthly'/'report.txt'; p.write_bytes(b'x'*p.stat().st_size)
        try: verify(expected,inventory(b))
        except RuntimeError: pass
        else: raise AssertionError('Corruption not detected')
        shutil.copy2(a/'QA'/'Monthly'/'report.txt',p)
        (b/'Empty folder').rmdir()
        try: verify(expected,inventory(b))
        except RuntimeError: pass
        else: raise AssertionError('Missing directory not detected')
        (b/'Empty folder').mkdir(); (b/'extra').touch()
        try: verify(expected,inventory(b))
        except RuntimeError: pass
        else: raise AssertionError('Unexpected file not detected')
        (b/'extra').unlink(); p.unlink(); p.symlink_to(a/'QA'/'Monthly'/'report.txt')
        try: inventory(b)
        except RuntimeError: pass
        else: raise AssertionError('Symlink not rejected')
    print('SELF_TEST_PASS: space boundaries, inventory, checksum, missing/extra entries, symlink rejection')


# Candidate transaction core. Only disposable lab paths are exposed by this CLI.
# No publication to /piusb.img and no service-control calls.
def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def journal(work, state, **fields):
    path=work/'state.json'
    temp=work/('state-'+uuid.uuid4().hex+'.tmp')
    with temp.open('x') as f:
        json.dump(dict(state=state, **fields),f,sort_keys=True)
        f.flush(); os.fsync(f.fileno())
    os.replace(temp,path); sync_dir(work)


def check_space(root, amount):
    if shutil.disk_usage(root).free < RESERVE+amount:
        raise RuntimeError('Insufficient physical storage and reserve')


def assert_released(image, *, probe=None, clock=time.monotonic, sleep=time.sleep, timeout=15):
    # Linux loop autoclear can complete asynchronously after umount.
    # Never detach a loop device or accept a still-attached image.
    if probe is None:
        probe=lambda: run('losetup','-j',str(image),timeout=3)
    deadline=clock()+timeout
    while True:
        if not probe():
            return
        remaining=deadline-clock()
        if remaining<=0:
            raise RuntimeError('Image still has a loop attachment after bounded wait')
        sleep(min(0.25,remaining))


def flush_image(image):
    with image.open('rb') as f: os.fsync(f.fileno())


def clone_verified(source, target):
    # Byte-for-byte backup; fixed chunk size avoids buffering the whole image.
    assert_released(source)
    run('fsck.fat','-n',str(source))
    check_space(target.parent,source.stat().st_size)
    expected=digest(source)
    with source.open('rb') as a, target.open('xb') as b:
        os.posix_fallocate(b.fileno(),0,source.stat().st_size)
        shutil.copyfileobj(a,b,256*1024)
        b.flush(); os.fsync(b.fileno())
    if target.stat().st_size != source.stat().st_size or digest(target)!=expected or digest(source)!=expected:
        raise RuntimeError('Backup byte verification failed')
    run('fsck.fat','-n',str(target)); sync_dir(target.parent)
    return expected


def build_candidate(work, source, size, inject=False):
    # Dedicated transaction workspace, no existing destination overwritten.
    if size<=source.stat().st_size:
        raise RuntimeError('Expansion requires larger target')
    check_space(work,size)
    assert_released(source)
    run('fsck.fat','-n',str(source))
    before=digest(source)
    a,b=work/'source-mount',work/'candidate-mount'
    a.mkdir(); b.mkdir()
    partial,ready=work/'candidate.partial.img',work/'candidate.ready.img'
    journal(work,'PREPARING',target_bytes=size)
    allocate(partial,size)
    # Lab label only; production volume label, serial and FAT attributes remain to be qualified.
    with mounted(source,a,True), mounted(partial,b,False):
        expected=inventory(a)
        run('rsync','-rt','--modify-window=2','--',str(a)+'/',str(b)+'/',timeout=3600)
        verify(expected,inventory(b))
    assert_released(source); assert_released(partial)
    flush_image(partial)
    if inject:
        raise RuntimeError('INJECTED_BEFORE_PUBLICATION')
    run('fsck.fat','-n',str(partial))
    with mounted(partial,b,True):
        verify(expected,inventory(b))
        capacity=os.statvfs(b).f_blocks*os.statvfs(b).f_frsize
    assert_released(partial)
    if capacity < size*0.95 or digest(source)!=before:
        raise RuntimeError('Capacity or source integrity verification failed')
    candidate_hash=digest(partial)
    journal(work,'VERIFIED',target_bytes=size,sha256=candidate_hash,source_sha256=before)
    # A ready filename alone is never authorization for production activation.
    os.rename(partial,ready); sync_dir(work)
    journal(work,'READY',target_bytes=size,sha256=candidate_hash,source_sha256=before)
    return expected, candidate_hash


def stage_test():
    if os.geteuid()!=0: raise RuntimeError('Root required for disposable FAT mounts')
    base=Path('/var/tmp'); check_space(base,1024*MIB)
    work=Path(tempfile.mkdtemp(prefix='cloudstick-storage-stage-',dir=base))
    print('Disposable stage workspace:',work,flush=True)
    source=work/'source.img'; m=work/'populate'; m.mkdir()
    allocate(source,128*MIB)
    with mounted(source,m,False): populate(m)
    original=digest(source)
    backup=work/'backup.img'; restored=work/'restored.img'
    clone_verified(source,backup)
    failure=work/'interrupted'; failure.mkdir()
    try: build_candidate(failure,source,256*MIB,inject=True)
    except RuntimeError as e:
        if str(e)!='INJECTED_BEFORE_PUBLICATION': raise
    else: raise RuntimeError('Fault injection did not stop')
    if (failure/'candidate.ready.img').exists() or json.loads((failure/'state.json').read_text())['state']!='PREPARING':
        raise RuntimeError('Incomplete candidate was published')
    good=work/'successful'; good.mkdir()
    expected,sha=build_candidate(good,source,256*MIB)
    ready=good/'candidate.ready.img'
    if digest(ready)!=sha or json.loads((good/'state.json').read_text())['state']!='READY':
        raise RuntimeError('Ready transaction verification failed')
    clone_verified(backup,restored)
    if any(digest(p)!=original for p in (source,backup,restored)):
        raise RuntimeError('Source, backup or restored image differs')
    with mounted(restored,m,True): verify(expected,inventory(m))
    images=(source,backup,restored,ready,failure/'candidate.partial.img')
    for img in images: assert_released(img)
    for mountpoint in (m,good/'source-mount',good/'candidate-mount',failure/'source-mount',failure/'candidate-mount'):
        if subprocess.run(['/usr/bin/mountpoint','-q',str(mountpoint)],capture_output=True).returncode!=32:
            raise RuntimeError('Cannot confirm mount released')
        mountpoint.rmdir()
    for img in images: img.unlink()
    for directory in (good,failure):
        (directory/'state.json').unlink(); directory.rmdir()
    work.rmdir()
    print(json.dumps({'result':'STAGE_PASS','files_verified':sum(v[0]=='file' for v in expected.values()),
        'backup_byte_identical':True,'restored_byte_identical':True,'candidate_verified':True,
        'injected_failure_blocked_publication':True,'source_unchanged':True,'lab_cleaned':True,
        'live_image_modified':False,'services_modified':False,'activation_supported':False},indent=2))


def stage_self_test():
    self_test()
    with tempfile.TemporaryDirectory(prefix='cs-stage-selftest-') as d:
        w=Path(d)
        journal(w,'PREPARING',target_bytes=256*MIB)
        assert json.loads((w/'state.json').read_text())['state']=='PREPARING'
        journal(w,'READY',target_bytes=256*MIB,sha256='fixture')
        assert json.loads((w/'state.json').read_text())['sha256']=='fixture'
        assert sorted(p.name for p in w.iterdir())==['state.json']
    # Simulate delayed autoclear and persistent attachment without real devices.
    ticks=[0.0]
    def advance(n): ticks[0]+=n
    answers=iter(['attached','attached',''])
    assert_released(Path('fixture.img'),probe=lambda:next(answers),clock=lambda:ticks[0],sleep=advance)
    assert ticks[0]==0.5
    ticks[0]=0
    try:
        assert_released(Path('fixture.img'),probe=lambda:'attached',clock=lambda:ticks[0],sleep=advance,timeout=1)
    except RuntimeError as e:
        assert 'bounded wait' in str(e) and ticks[0]==1
    else: raise AssertionError('Persistent attachment accepted')
    def broken(): raise OSError('probe failed')
    try: assert_released(Path('fixture.img'),probe=broken)
    except OSError: pass
    else: raise AssertionError('Failed probe accepted')
    print('STAGE_SELF_TEST_PASS: atomic journal replacement, delayed loop release, timeout, probe failure')


# Stage 0.4: offline preparation only. Nothing can activate a candidate.
import fcntl
import re
import struct
from contextlib import ExitStack

VERSION = 'storage-stage-0.4'
REVIEW_ROOT = Path('/var/backups/cloudstick')
HEADROOM = 256 * MIB
MASK_REQUIRED = (
    'cloudstick.service', 'cloudstick-gadget.service',
    'cloudstick-direct-refresh.timer', 'cloudstick-direct-refresh.service',
    'cloudstick-guardian.timer', 'cloudstick-guardian.service',
    'cloudstick-maintenance.socket', 'cloudstick-maintenance.service',
    'cloudstick-direct-ui.service',
)
TOOLS = ('mkfs.fat','fsck.fat','rsync','mount','umount','mountpoint',
         'losetup','blkid','findmnt','systemctl')
GET_ATTR = 0x80047210  # Linux FAT_IOCTL_GET_ATTRIBUTES (__u32)
SET_ATTR = 0x40047211  # Linux FAT_IOCTL_SET_ATTRIBUTES (__u32)
ATTR_MUTABLE = 0x27    # DOS read-only, hidden, system, archive


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def options04(current, free):
    return [dict(gib=n, backup_bytes=current, candidate_bytes=n*GIB,
                 remaining_bytes=free-current-n*GIB,
                 eligible_by_space_only=(n*GIB>current and
                      free-current-n*GIB>=RESERVE+HEADROOM))
            for n in (8,16,24,32)]


def image_identity(p):
    s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,
         'Image is not a single-link regular file')
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def fat_identity(path):
    # Strictly accept a raw FAT32 volume, not a partitioned disk image.
    size=image_identity(path)[2]
    with path.open('rb') as f:
        b=f.read(512)
    need(len(b)==512 and b[510:512]==b'\x55\xaa' and b[0] in (0xeb,0xe9),
         'Unsupported volume boot sector')
    u16=lambda i: struct.unpack_from('<H',b,i)[0]
    u32=lambda i: struct.unpack_from('<I',b,i)[0]
    sector,spc=u16(11),b[13]
    reserved,fats,total,fsz=u16(14),b[16],u32(32),u32(36)
    need(sector==512 and spc in (1,2,4,8,16,32,64) and reserved>0 and
         fats in (1,2) and u16(17)==u16(19)==u16(22)==0 and u32(28)==0 and
         total>reserved+fats*fsz and fsz>0 and total*sector<=size and
         b[66]==0x29 and b[82:90]==b'FAT32   ',
         'Not the supported unpartitioned FAT32 layout')
    clusters=(total-reserved-fats*fsz)//spc
    need(65525<=clusters<0x0ffffff5 and fsz*sector//4>=clusters+2,
         'Invalid FAT32 cluster count or FAT size')
    label=b[71:82].decode('ascii').rstrip(' ')
    need(bool(re.fullmatch(r'[A-Z0-9 _-]{1,11}',label)),
         'Unsupported FAT label; manual review required')
    return dict(label=label,serial=f'{u32(67):08X}',sector_bytes=sector,
                sectors_per_cluster=spc)


def format_matching(path,size,identity):
    # Fully allocate a new image. Never format an existing file.
    with path.open('xb') as f:
        os.posix_fallocate(f.fileno(),0,size)
        os.fsync(f.fileno())
    run('mkfs.fat','-F','32','-S',str(identity['sector_bytes']),
        '-s',str(identity['sectors_per_cluster']),'-n',identity['label'],
        '-i',identity['serial'],str(path))
    need(fat_identity(path)==identity,'New FAT volume identity differs')


def attr_fd(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    s=os.fstat(fd)
    if not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)):
        os.close(fd)
        raise RuntimeError('Non-file in FAT metadata inventory')
    return fd


def read_attrs(path):
    fd=attr_fd(path)
    try:
        return struct.unpack('I',fcntl.ioctl(fd,GET_ATTR,struct.pack('I',0)))[0]
    finally: os.close(fd)


def write_attrs(path, expected):
    fd=attr_fd(path)
    try:
        current=struct.unpack('I',fcntl.ioctl(fd,GET_ATTR,struct.pack('I',0)))[0]
        need((current & ~ATTR_MUTABLE)==(expected & ~ATTR_MUTABLE),
             'FAT structural attributes differ')
        if current!=expected:
            fcntl.ioctl(fd,SET_ATTR,struct.pack('I',expected))
    finally: os.close(fd)


def metadata(root,entries):
    return {rel:(read_attrs(root/rel),int((root/rel).stat().st_mtime))
            for rel in entries}


def check_metadata(expected,actual):
    need(expected.keys()==actual.keys(),'FAT metadata inventory differs')
    need(all(expected[k][0]==actual[k][0] and abs(expected[k][1]-actual[k][1])<=2
             for k in expected),'FAT attributes or modification times differ')


def root_private_directory(p):
    s=p.lstat()
    need(stat.S_ISDIR(s.st_mode) and s.st_uid==0 and stat.S_IMODE(s.st_mode)==0o700,
         'Review directory must be a root-owned real directory with mode 0700')
    need(p.resolve()==p,'Review directory contains a symbolic path')


def check_lock(fd,path):
    s=os.fstat(fd); p=path.lstat()
    need(stat.S_ISREG(s.st_mode) and stat.S_ISREG(p.st_mode) and
         s.st_nlink==p.st_nlink==1 and s.st_uid==p.st_uid==0 and
         not (s.st_mode & 0o022) and (s.st_dev,s.st_ino)==(p.st_dev,p.st_ino),
         'Unsafe or replaced coordination lock')


@contextmanager
def existing_locks():
    # Same ordering as the existing desktop transition. No new lock inode.
    with ExitStack() as stack:
        pairs=[]
        for p in reversed(LOCKS):
            need(p.resolve()==p,'Symbolic coordination lock path')
            fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
            stack.callback(os.close,fd)
            check_lock(fd,p)
            try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise RuntimeError('Coordination lock is busy') from None
            check_lock(fd,p); pairs.append((fd,p))
        # Check under the operation lock, including after Guardian exits.
        try:
            os.lstat('/run/cloudstick-radio-shutdown')
        except FileNotFoundError:
            pass
        else:
            raise RuntimeError('Storage unavailable during shutdown')
        yield lambda: [check_lock(fd,p) for fd,p in pairs]


def masked_inactive(unit):
    # Must be persistent, not just a runtime mask that disappears on reboot.
    p=Path('/etc/systemd/system')/unit
    return (p.is_symlink() and os.readlink(p)=='/dev/null' and
            run('systemctl','show','-p','LoadState','--value',unit,timeout=10)=='masked' and
            run('systemctl','show','-p','ActiveState','--value',unit,timeout=10)=='inactive')


def offline_gate():
    for unit in MASK_REQUIRED:
        need(masked_inactive(unit),'Offline maintenance mask missing: '+unit)
    need(not os.path.lexists(PAUSE),'Existing desktop pause requires manual review')
    need(not Path('/sys/module/g_mass_storage').exists(),'USB gadget module still loaded')
    udcs=list(Path('/sys/class/udc').glob('*/state'))
    need(bool(udcs) and all(p.read_text().strip()=='not attached' for p in udcs),
         'USB controller disconnection not confirmed')
    cfg=Path('/sys/kernel/config/usb_gadget')
    if cfg.exists():
        need(all(not p.read_text().strip() for p in cfg.glob('*/UDC')),
             'ConfigFS USB gadget remains bound')
    assert_released(LIVE)
    need(run('findmnt','-rn','-o','TARGET').splitlines().count('/mnt/cloudstick_ro')==0,
         'Live website filesystem still mounted')
    s=LIVE.lstat()
    need(s.st_uid==0 and not s.st_mode & 0o022,'Unexpected live image ownership or mode')
    image_identity(LIVE)


def audit04():
    current=image_identity(LIVE)[2]
    available=shutil.disk_usage(REVIEW_ROOT if REVIEW_ROOT.is_dir() else LIVE.parent).free
    return dict(version=VERSION,mode='READ_ONLY_AUDIT',image_bytes=current,
        free_bytes=available,reserve_bytes=RESERVE,extra_headroom_bytes=HEADROOM,
        options=options04(current,available),
        required_persistent_masks={u:masked_inactive(u) for u in MASK_REQUIRED},
        gadget_loaded=Path('/sys/module/g_mass_storage').exists(),
        udc_states={p.parent.name:p.read_text().strip() for p in Path('/sys/class/udc').glob('*/state')},
        loop_attached=bool(run('losetup','-j',str(LIVE))),
        desktop_paused=os.path.lexists(PAUSE),
        tools={x:bool(shutil.which(x)) for x in TOOLS},
        activation_supported=False,
        note='No image contents read. Physical disconnection and offline review required. No service changes made.')


def prepare_candidate04(work,source,size, *, checkpoint=lambda: None,inject=False):
    # Only an offline source is accepted by callers. Keep backup and candidate
    # separate; no rename into the live image path, even on success.
    source_info=image_identity(source)
    need(size>source_info[2],'Target must be larger than source')
    need(shutil.disk_usage(work).free>=RESERVE+HEADROOM+source_info[2]+size,
         'Insufficient space for backup, candidate and reserve')
    checkpoint(); assert_released(source)
    identity=fat_identity(source)
    journal(work,'BACKING_UP',target_bytes=size,activation_supported=False)
    backup=work/'backup.partial.img'
    sha=clone_verified(source,backup)
    checkpoint(); need(image_identity(source)==source_info,'Source identity changed')
    saved=work/'backup.verified.img'
    os.rename(backup,saved); sync_dir(work)
    journal(work,'BACKUP_VERIFIED',target_bytes=size,source_sha256=sha,activation_supported=False)
    a,b=work/'source-mount',work/'candidate-mount'; a.mkdir(); b.mkdir()
    partial=work/'candidate.partial.img'
    journal(work,'PREPARING',target_bytes=size,source_sha256=sha,activation_supported=False)
    need(shutil.disk_usage(work).free>=RESERVE+HEADROOM+size,'Space reserve changed')
    format_matching(partial,size,identity)
    with mounted(saved,a,True), mounted(partial,b,False):
        expected=inventory(a); attributes=metadata(a,expected)
        run('rsync','-rt','--modify-window=2','--',str(a)+'/',str(b)+'/',timeout=3600)
        verify(expected,inventory(b))
        # Children first; set read-only directory bits last.
        for rel in sorted(attributes,key=lambda x:x.count('/'),reverse=True):
            write_attrs(b/rel,attributes[rel][0])
        check_metadata(attributes,metadata(b,expected))
    assert_released(saved); assert_released(partial); flush_image(partial)
    if inject: raise RuntimeError('INJECTED_PREPARATION_FAILURE')
    run('fsck.fat','-n',str(partial))
    with mounted(partial,b,True):
        actual=inventory(b); verify(expected,actual)
        check_metadata(attributes,metadata(b,actual))
        capacity=os.statvfs(b).f_blocks*os.statvfs(b).f_frsize
    assert_released(partial); assert_released(saved)
    need(capacity>=size*0.95 and fat_identity(partial)==identity,
         'Candidate capacity or identity verification failed')
    checkpoint()
    need(image_identity(source)==source_info and digest(source)==sha and digest(saved)==sha,
         'Source or backup verification failed')
    checkpoint()
    need(image_identity(source)==source_info,'Source changed during final verification')
    need(shutil.disk_usage(work).free>=RESERVE+HEADROOM,'Final reserve violated')
    candidate_hash=digest(partial)
    checkpoint()
    journal(work,'VERIFIED_NOT_ACTIVATABLE',target_bytes=size,source_sha256=sha,
            candidate_sha256=candidate_hash,activation_supported=False)
    candidate=work/'candidate.review.img'
    os.rename(partial,candidate); sync_dir(work)
    result=dict(result='PREPARE_PASS',target_bytes=size,source_sha256=sha,
                candidate_sha256=candidate_hash,files_verified=sum(v[0]=='file' for v in expected.values()),
                directories_verified=sum(v[0]=='directory' for v in expected.values()),
                fat_identity_preserved=True,dos_attributes_verified=True,
                modification_times_verified=True,source_unchanged=True,
                activation_supported=False,services_modified=False)
    journal(work,'PREPARED_NOT_ACTIVATABLE',**result)
    return result


def prepare_live04(gib,confirmed):
    need(os.geteuid()==0,'Local root required')
    need(confirmed=='SCANNER-DISCONNECTED-LOCAL-MAINTENANCE',
         'Explicit local physical disconnection confirmation required')
    need(gib in (8,16,24,32),'Choose an allowed capacity')
    need(all(shutil.which(t) for t in TOOLS),'Required tool missing')
    root_private_directory(REVIEW_ROOT)
    with existing_locks() as lockcheck:
        def checkpoint():
            lockcheck(); offline_gate()
        checkpoint()
        need(LIVE.stat().st_dev==REVIEW_ROOT.stat().st_dev,
             'Unexpected backing storage device')
        need(any(x['gib']==gib and x['eligible_by_space_only'] for x in
                 options04(LIVE.stat().st_size,shutil.disk_usage(REVIEW_ROOT).free)),
             'Target exceeds available space or is not an expansion')
        work=Path(tempfile.mkdtemp(prefix='storage-v04-',dir=REVIEW_ROOT))
        sync_dir(REVIEW_ROOT)
        print('Private preparation workspace:',work,flush=True)
        result=prepare_candidate04(work,LIVE,gib*GIB,checkpoint=checkpoint)
        print(json.dumps(result,indent=2))
        print('STOP HERE: candidate is for review only; no activation supported.')


def test04():
    need(os.geteuid()==0,'Root required for disposable FAT mounts')
    base=Path('/var/tmp'); check_space(base,1024*MIB+HEADROOM)
    work=Path(tempfile.mkdtemp(prefix='cloudstick-storage-v04-test-',dir=base))
    print('Disposable V0.4 workspace:',work,flush=True)
    source=work/'source.img'; m=work/'populate'; m.mkdir()
    allocate(source,128*MIB)
    with mounted(source,m,False):
        populate(m)
        for rel,bits in [('QA/Hidden test.txt',0x06),('QA/Monthly/report.txt',0x01),('Empty folder',0x02)]:
            p=m/rel; write_attrs(p,read_attrs(p)|bits)
    assert_released(source); original=digest(source)
    good=work/'success'; good.mkdir()
    result=prepare_candidate04(good,source,256*MIB)
    need(result['source_sha256']==original and digest(source)==original and
         digest(good/'backup.verified.img')==original,'Original or backup differs')
    need(digest(good/'candidate.review.img')==result['candidate_sha256'],'Candidate digest differs')
    need(json.loads((good/'state.json').read_text())['state']=='PREPARED_NOT_ACTIVATABLE',
         'Invalid prepared journal state')
    failed=work/'failure'; failed.mkdir()
    try: prepare_candidate04(failed,source,256*MIB,inject=True)
    except RuntimeError as e:
        if str(e)!='INJECTED_PREPARATION_FAILURE': raise
    else: raise RuntimeError('Fault injection did not stop')
    need(not (failed/'candidate.review.img').exists() and
         json.loads((failed/'state.json').read_text())['state']=='PREPARING',
         'Incomplete candidate appeared ready')
    need(digest(source)==original,'Source changed during injected failure')
    # Cleanup exact, known files only after independent release checks.
    images=[source,good/'backup.verified.img',good/'candidate.review.img',
            failed/'backup.verified.img',failed/'candidate.partial.img']
    mounts=[m]+[w/n for w in (good,failed) for n in ('source-mount','candidate-mount')]
    for img in images: assert_released(img)
    for target in mounts:
        need(subprocess.run(['/usr/bin/mountpoint','-q',str(target)],capture_output=True).returncode==32,
             'Cannot confirm mount release')
        target.rmdir()
    for img in images: img.unlink()
    for w in (good,failed): (w/'state.json').unlink(); w.rmdir()
    work.rmdir()
    result.update(result='V04_TEST_PASS',injected_failure_blocked_publication=True,
                  live_image_modified=False,lab_cleaned=True)
    print(json.dumps(result,indent=2))


def self04():
    stage_self_test()
    assert [x['gib'] for x in options04(4*GIB,40*GIB) if x['eligible_by_space_only']]==[8,16,24]
    assert not options04(4*GIB,30*GIB)[1]['eligible_by_space_only']
    assert options04(4*GIB,30*GIB+HEADROOM)[1]['eligible_by_space_only']
    check_metadata({'x':(0x27,100)},{'x':(0x27,102)})
    for bad in ({'x':(0x20,100)},{'x':(0x27,103)},{'y':(0x27,100)}):
        try: check_metadata({'x':(0x27,100)},bad)
        except RuntimeError: pass
        else: raise AssertionError('Metadata mismatch accepted')
    from unittest.mock import patch
    # No physical device is accessed by these admission tests.
    with patch(__name__+'.masked_inactive',return_value=False):
        try: offline_gate()
        except RuntimeError as e: assert 'mask missing' in str(e)
        else: raise AssertionError('Unmasked live service accepted')
    with patch(__name__+'.masked_inactive',return_value=True), patch('os.path.lexists',return_value=True):
        try: offline_gate()
        except RuntimeError as e: assert 'desktop pause' in str(e)
        else: raise AssertionError('Paused desktop state accepted')
    try: prepare_live04(16,'')
    except RuntimeError as e: assert 'confirmation' in str(e) or 'root required' in str(e).lower()
    else: raise AssertionError('Unconfirmed maintenance accepted')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'fake.img'
        # Synthetic BPB fixture only; no claim of a valid on-disk filesystem.
        b=bytearray(512); b[0]=0xeb; b[510:512]=b'\x55\xaa'
        struct.pack_into('<H',b,11,512); b[13]=8; struct.pack_into('<H',b,14,32); b[16]=2
        struct.pack_into('<I',b,32,8388576); struct.pack_into('<I',b,36,8176)
        b[66]=0x29; struct.pack_into('<I',b,67,0xfb8f20db)
        b[71:82]=b'CLOUDSTICK '; b[82:90]=b'FAT32   '
        with p.open('wb') as f: f.write(b); f.truncate(4*GIB)
        assert fat_identity(p)==dict(label='CLOUDSTICK',serial='FB8F20DB',sector_bytes=512,sectors_per_cluster=8)
        b[510]=0
        with p.open('r+b') as f: f.write(b)
        try: fat_identity(p)
        except RuntimeError: pass
        else: raise AssertionError('Invalid boot sector accepted')
    print('V04_SELF_TEST_PASS: backup-aware reserve, FAT identity, metadata mismatch rejection, offline gate rejection')


def main():
    p=argparse.ArgumentParser(description='CloudStick V0.4: offline preparation only, no activation')
    p.add_argument('action',choices=['audit','self-test','stage-test','prepare-test','prepare'])
    p.add_argument('--capacity',type=int,choices=[8,16,24,32])
    p.add_argument('--confirm-offline')
    a=p.parse_args()
    if a.action=='audit': print(json.dumps(audit04(),indent=2))
    elif a.action=='self-test': self04()
    elif a.action=='stage-test': stage_test()
    elif a.action=='prepare-test': test04()
    else: prepare_live04(a.capacity,a.confirm_offline)

if __name__=='__main__':
    os.umask(0o077)
    try: main()
    except (OSError,RuntimeError,UnicodeError,subprocess.SubprocessError) as e:
        raise SystemExit('STOP: '+str(e))

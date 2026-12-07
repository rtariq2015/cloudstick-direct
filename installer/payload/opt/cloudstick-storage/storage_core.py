#!/usr/bin/env python3
"""CloudStick V8.3.1 core candidate. Read-only audit and disposable FAT32 lab.
No install, live activation, service changes, backup deletion or remote API.
Original 16 GiB USB and website remain untouched.
"""
import argparse, ctypes, fcntl, hashlib, json, os, re, shutil, stat, struct, subprocess, sys, tempfile, time, uuid
from contextlib import contextmanager
from pathlib import Path
GIB=1024**3
MIB=1024**2
RESERVE=10*GIB
HEADROOM=256*MIB
GET_ATTR=0x80047210
SET_ATTR=0x40047211
ATTR_MUTABLE=0x27
LIVE=Path('/piusb.img')
VERSION='8.3.1-core-preview'
# Reused from verified user-supplied archive, Stage04 and Stage10.

def run(*args, timeout=120):
    return subprocess.run(args, check=True, text=True, capture_output=True,
                          timeout=timeout).stdout.strip()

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
    def fail(error):
        raise error
    for base, dirs, files in os.walk(root, followlinks=False, onerror=fail):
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

@contextmanager
def mounted(image, target, read_only):
    # These paths are generated internally inside a private disposable directory.
    options='loop,nosuid,nodev,noexec,noatime,utf8=1,'+('ro' if read_only else 'rw')
    run('mount','-t','vfat','-o',options,str(image),str(target))
    try:
        yield target
    finally:
        run('umount',str(target))  # Never force/lazy unmount.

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

def need(condition, message):
    if not condition:
        raise RuntimeError(message)

def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def identity(p):
    s=p.lstat(); need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and not s.st_mode&0o022,'Unsafe image: '+str(p))
    return [s.st_dev,s.st_ino,s.st_size]

def exchange(a,b):
    # A single atomic namespace operation: never leaves the live path absent.
    libc=ctypes.CDLL(None,use_errno=True)
    fn=libc.renameat2;fn.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint];fn.restype=ctypes.c_int
    if fn(-100,os.fsencode(a),-100,os.fsencode(b),2):
        e=ctypes.get_errno();raise OSError(e,os.strerror(e))
    syncdir(a.parent);syncdir(b.parent)

def exists(p):
    return os.path.lexists(p)

def layout(live,cand,old,j):
    a,b=j['original'],j['expanded']
    if identity(live)==a and exists(cand) and identity(cand)==b and not exists(old):return 'BEFORE'
    if identity(live)==b and exists(cand) and identity(cand)==a and not exists(old):return 'EXCHANGED'
    if identity(live)==b and not exists(cand) and exists(old) and identity(old)==a:return 'AFTER'
    raise RuntimeError('Unexpected image layout; no automatic changes')

def switch(live,cand,old,j,checkpoint=lambda:None):
    state=layout(live,cand,old,j);checkpoint()
    if state=='BEFORE':exchange(live,cand)
    state=layout(live,cand,old,j);checkpoint()
    if state=='EXCHANGED':
        need(not exists(old),'Rollback destination exists')
        os.rename(cand,old)
    need(layout(live,cand,old,j)=='AFTER','Switch verification failed')
    # Replay may observe AFTER after an interrupted rename, before its fsync.
    # Persist both removal and insertion when rollback crosses directories.
    syncdir(cand.parent)
    if old.parent!=cand.parent:syncdir(old.parent)
    checkpoint()


def capacity_plan(current, free, target, *, independent_backup=True):
    """Full allocation budget; no assumption of sparse files or reclaimable backups."""
    need(all(type(x) is int and x >= 0 for x in (current, free, target)), 'Invalid size')
    need(current>0 and target>0, 'Zero capacity')
    backup=current if independent_backup else 0
    remaining=free-backup-target
    return dict(current_bytes=current,target_bytes=target,backup_bytes=backup,
                candidate_bytes=target,available_bytes=free,remaining_bytes=remaining,
                reserve_bytes=RESERVE,headroom_bytes=HEADROOM,
                direction='expand' if target>current else 'shrink' if target<current else 'unchanged',
                space_eligible=target!=current and remaining>=RESERVE+HEADROOM,
                activation_allowed=False)


def audit():
    # Stat only; never open, hash, mount or otherwise access live file contents.
    s=LIVE.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==0 and not s.st_mode&0o022,
         'Unexpected live image identity')
    free=shutil.disk_usage(LIVE.parent).free
    return dict(version=VERSION, mode='READ_ONLY', image_bytes=s.st_size,
                allocated_bytes=s.st_blocks*512, available_bytes=free,
                plans=[capacity_plan(
                    s.st_size, free, n*GIB,
                    independent_backup=False
                ) for n in (4,8,16,24,32)],
                tools={x:bool(shutil.which(x)) for x in ('fsck.fat','mkfs.fat','rsync','losetup','mount','umount','mountpoint')},
                activation_allowed=False,
                note='Space-efficient rollback estimate. Original image retained during atomic replacement. Independent backup not included. Existing backups are never removed. No live operation is enabled.')


def private_lab(work):
    # Only fresh internally created disposable workspaces are accepted by the CLI.
    s=work.lstat()
    need(work.resolve()==work and work.parent==Path('/var/tmp') and work.name.startswith('cloudstick-v83-lab-')
         and stat.S_ISDIR(s.st_mode) and s.st_uid==0 and stat.S_IMODE(s.st_mode)==0o700,
         'Unsafe lab workspace')


def prepare_candidate(work, source, size, *, checkpoint=lambda:None, inject=False):
    """Generic offline copy/verify core. Source must be an isolated fixture.
    Original stays intact; candidate is never published as active.
    A production coordinator must provide its own offline/lock admission before reuse.
    """
    need(source.resolve()==source and work.resolve()==work and source.parent==work.parent and source.name=='source.img',
         'Source and work must be sibling paths in private lab')
    private_lab(work.parent)
    need(stat.S_IMODE(work.stat().st_mode)==0o700 and work.stat().st_uid==0 and not any(work.iterdir()),'Unsafe or nonempty candidate workspace')
    before=image_identity(source)
    need(source.lstat().st_uid==0 and not source.lstat().st_mode&0o022,'Unsafe source')
    need(type(size) is int and size>=128*MIB and size%512==0 and size!=before[2],'Invalid target size')
    need(shutil.disk_usage(work).free>=RESERVE+HEADROOM+size,'Insufficient candidate space and reserve')
    checkpoint();assert_released(source)
    run('fsck.fat','-n',str(source)); ident=fat_identity(source); sha=digest(source)
    a,b=work/'source-mount',work/'candidate-mount';a.mkdir();b.mkdir()
    partial=work/'candidate.partial.img'
    journal(work,'PREPARING',target_bytes=size,source_sha256=sha,activation_supported=False)
    # Reject data/cluster capacity before allocating the candidate, then rely on
    # actual copy success and complete verification for directory/metadata overhead.
    with mounted(source,a,True):
        expected=inventory(a); attrs=metadata(a,expected)
        cluster=ident['sector_bytes']*ident['sectors_per_cluster']
        lower=sum(((v[1]+cluster-1)//cluster)*cluster for v in expected.values() if v[0]=='file')
        need(lower<size,'File allocation exceeds target capacity')
    assert_released(source);checkpoint()
    need(image_identity(source)==before,'Source changed during admission')
    need(shutil.disk_usage(work).free>=RESERVE+HEADROOM+size,'Space reserve changed')
    format_matching(partial,size,ident)
    with mounted(source,a,True),mounted(partial,b,False):
        verify(expected,inventory(a));check_metadata(attrs,metadata(a,expected))
        run('rsync','-rt','--modify-window=2','--',str(a)+'/',str(b)+'/',timeout=3600)
        verify(expected,inventory(b))
        for rel in sorted(attrs,key=lambda x:x.count('/'),reverse=True):write_attrs(b/rel,attrs[rel][0])
        check_metadata(attrs,metadata(b,expected))
    assert_released(source);assert_released(partial);flush_image(partial)
    if inject:raise RuntimeError('INJECTED_FAILURE')
    run('fsck.fat','-n',str(partial))
    with mounted(partial,b,True):
        actual=inventory(b);verify(expected,actual);check_metadata(attrs,metadata(b,actual))
        capacity=os.statvfs(b).f_blocks*os.statvfs(b).f_frsize
    assert_released(partial);checkpoint()
    need(capacity>=size*0.95 and fat_identity(partial)==ident,'Candidate capacity or FAT identity mismatch')
    need(image_identity(source)==before and digest(source)==sha and image_identity(source)==before,'Source changed')
    need(shutil.disk_usage(work).free>=RESERVE+HEADROOM,'Final reserve violated')
    candidate_sha=digest(partial);checkpoint()
    need(image_identity(source)==before,'Source changed before publication')
    candidate=work/'candidate.review.img'
    os.rename(partial,candidate);sync_dir(work)
    result=dict(result='PREPARE_PASS',target_bytes=size,source_sha256=sha,candidate_sha256=candidate_sha,
        files_verified=sum(v[0]=='file' for v in expected.values()),directories_verified=sum(v[0]=='directory' for v in expected.values()),
        activation_supported=False,source_unchanged=True)
    journal(work,'PREPARED_NOT_ACTIVATABLE',**result)
    return result


def self_test():
    # Nonprivileged, no device or filesystem mounts.
    for current,free,target,eligible in [(16,16,4,False),(16,32,4,True),(4,31,16,True),(4,30,16,False),(16,50,16,False)]:
        need(capacity_plan(current*GIB,free*GIB,target*GIB)['space_eligible']==eligible,'Capacity plan mismatch')
    need(capacity_plan(16*GIB,16*GIB,4*GIB,independent_backup=False)['space_eligible'],'Retained-source calculation mismatch')
    for v in (-1,0,True,1.5):
        try:capacity_plan(4*GIB,32*GIB,v)
        except RuntimeError:pass
        else:raise RuntimeError('Invalid capacity accepted')
    check_metadata({'a':(0x27,100)},{'a':(0x27,102)})
    for bad in ({'a':(0x20,100)},{'a':(0x27,103)},{'b':(0x27,100)}):
        try:check_metadata({'a':(0x27,100)},bad)
        except RuntimeError:pass
        else:raise RuntimeError('Metadata mismatch accepted')
    for state in ('BEFORE','EXCHANGED','AFTER'):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a,b,c=(p/x for x in ('live','candidate','rollback'))
            a.write_bytes(b'original');b.write_bytes(b'candidate')
            j=dict(original=identity(a),expanded=identity(b))
            if state!='BEFORE':exchange(a,b)
            if state=='AFTER':os.rename(b,c)
            need(layout(a,b,c,j)==state,'Switch layout mismatch')
            switch(a,b,c,j);switch(a,b,c,j)
            need(a.read_bytes()==b'candidate' and c.read_bytes()==b'original','Switch data mismatch')
            b.write_bytes(b'unexpected')
            try:switch(a,b,c,j)
            except RuntimeError:pass
            else:raise RuntimeError('Unexpected layout accepted')
    print('V83_CORE_SELF_TEST_PASS: capacity, reserve, invalid input, metadata mismatch, three atomic switch layouts and repeated recovery')


def lab_test():
    need(os.geteuid()==0,'Root needed for disposable loop mounts')
    need(all(shutil.which(x) for x in ('fsck.fat','mkfs.fat','rsync','losetup','mount','umount','mountpoint')),'Missing FAT tools')
    need(shutil.disk_usage('/var/tmp').free>=RESERVE+HEADROOM+2*GIB,'Insufficient lab reserve')
    work=Path(tempfile.mkdtemp(prefix='cloudstick-v83-lab-',dir='/var/tmp'));private_lab(work)
    print('Disposable workspace: '+str(work),flush=True)
    src=work/'source.img';m=work/'populate';m.mkdir()
    format_matching(src,512*MIB,dict(label='CSLAB',serial='12345678',sector_bytes=512,sectors_per_cluster=8))
    with mounted(src,m,False):
        populate(m)
        for rel,bits in [('QA/Hidden test.txt',0x06),('QA/Monthly/report.txt',0x01),('Empty folder',0x02)]:
            p=m/rel;write_attrs(p,read_attrs(p)|bits)
    assert_released(src);original=digest(src)
    results=[]
    # Test a shrink and an expansion independently from the same unchanged image.
    for name,size in [('shrink',384*MIB),('expand',640*MIB)]:
        w=work/name;w.mkdir(mode=0o700)
        print('Testing '+name,flush=True)
        r=prepare_candidate(w,src,size);need(r['source_sha256']==original,'Source checksum mismatch')
        results.append(dict(operation=name,**r))
    w=work/'failure';w.mkdir(mode=0o700)
    try:prepare_candidate(w,src,384*MIB,inject=True)
    except RuntimeError as e:need(str(e)=='INJECTED_FAILURE','Unexpected preparation failure: '+str(e))
    else:raise RuntimeError('Failure injection was not rejected')
    need(not (w/'candidate.review.img').exists() and digest(src)==original,'Failure published candidate or changed source')
    # Only remove exact fixture paths, after proving loop and mount release.
    images=[src]+[work/n/'candidate.review.img' for n in ('shrink','expand')]+[w/'candidate.partial.img']
    mounts=[m]+[work/n/k for n in ('shrink','expand','failure') for k in ('source-mount','candidate-mount')]
    for p in images:assert_released(p)
    for p in mounts:
        need(subprocess.run(['/usr/bin/mountpoint','-q',str(p)]).returncode==32,'Mount release not proven');p.rmdir()
    for p in images:p.unlink()
    for n in ('shrink','expand','failure'):
        p=work/n;(p/'state.json').unlink();p.rmdir()
    work.rmdir()
    print(json.dumps(dict(result='V83_FAT_LAB_PASS',results=results,injected_failure_blocked=True,production_modified=False),indent=2))


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['audit','self-test','lab-test']);a=p.parse_args()
    if a.action=='self-test':self_test()
    elif a.action=='audit':print(json.dumps(audit(),indent=2))
    else:lab_test()

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('STOP: '+str(e),file=sys.stderr);sys.exit(1)

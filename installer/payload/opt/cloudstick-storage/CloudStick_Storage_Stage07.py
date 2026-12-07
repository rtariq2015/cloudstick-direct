#!/usr/bin/env python3
"""V0.7: systemd maintenance rehearsal. Never prepares or replaces /piusb.img.
self-test: disposable file fixtures; systemd-test: isolated dummy service;
Production rehearsal/recovery implementation is retained for review, not exposed by this CLI.
No installation, automatic reboot, production image writes or activation.
"""
import argparse, hashlib, json, os, stat, subprocess, tempfile, uuid, types, sys
from pathlib import Path

VERSION='0.7'
UNIT_MODES=(0o600,0o644,0o640,0o444)
SHA04='7a6e5a10c29565a622049e9837e2bc4db730c0606cc34d08cb887ed0d7790294'
BASE=Path('/etc/systemd/system')
ROOT=Path('/var/backups/cloudstick')
WORK=ROOT/'storage-v07-rehearsal'
LIVE=Path('/piusb.img')
UNITS=('cloudstick-direct-refresh.timer','cloudstick-guardian.timer',
       'cloudstick-maintenance.socket','cloudstick-direct-ui.service',
       'cloudstick-direct-refresh.service','cloudstick-guardian.service',
       'cloudstick-maintenance.service','cloudstick-gadget.service')
START=('cloudstick-gadget.service','cloudstick-direct-ui.service',
       'cloudstick-maintenance.socket','cloudstick-direct-refresh.timer','cloudstick-guardian.timer')
CONFIRM='SCANNER-DISCONNECTED-LOCAL-MAINTENANCE'

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def run(*args,timeout=90):
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=timeout).stdout.strip()

def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def exists(p): return os.path.lexists(p)
def mask(p): return p.is_symlink() and os.readlink(p)=='/dev/null'
def sha(b): return hashlib.sha256(b).hexdigest()

def regular(p,owner):
    s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_uid==owner and s.st_nlink==1 and not s.st_mode&0o022,'Unsafe file: '+p.name)
    return s

def private(p,owner):
    s=p.lstat();need(p.resolve()==p and stat.S_ISDIR(s.st_mode) and s.st_uid==owner and stat.S_IMODE(s.st_mode)==0o700,'Unsafe workspace')

def atomic_bytes(p,data,mode):
    fd,tmp=tempfile.mkstemp(prefix='.cs-v07-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p);syncdir(p.parent)
    finally:
        if os.path.lexists(tmp):os.unlink(tmp)

def journal(w,j): atomic_bytes(w/'journal.json',json.dumps(j,sort_keys=True).encode(),0o600)

def snapshot(w,base,units,owner,active=(),image=None):
    private(w,owner); (w/'saved').mkdir(mode=0o700)
    records={}
    for u in units:
        p=base/u;s=regular(p,owner);need(s.st_gid==os.getegid(),'Unexpected unit group')
        need(stat.S_IMODE(s.st_mode) in UNIT_MODES,'Unexpected unit mode')
        b=p.read_bytes();need(len(b)<1024*1024,'Unit too large')
        atomic_bytes(w/'saved'/u,b,0o600)
        records[u]={'sha256':sha(b),'mode':stat.S_IMODE(s.st_mode)}
    syncdir(w/'saved');syncdir(w)
    j={'state':'SNAPSHOT','units':records,'active':list(active),'image':image}
    journal(w,j);return j

def load(w,units,owner):
    private(w,owner);private(w/'saved',owner);regular(w/'journal.json',owner)
    j=json.loads((w/'journal.json').read_text())
    need(set(j)=={'state','units','active','image'} and j['state'] in ('SNAPSHOT','MASKING','MASKED','OFFLINE','RESTORING','RESTORED'),'Invalid journal')
    need(set(j['units'])==set(units) and isinstance(j['active'],list) and set(j['active'])<=set(units),'Invalid unit inventory')
    for u,r in j['units'].items():
        need(set(r)=={'sha256','mode'} and isinstance(r['mode'],int) and r['mode'] in UNIT_MODES,'Unexpected unit mode')
        p=w/'saved'/u;regular(p,owner);need(sha(p.read_bytes())==r['sha256'],'Backup hash mismatch: '+u)
    return j

def known(p,r,owner):
    if not exists(p) or p.is_symlink():return False
    s=regular(p,owner)
    return sha(p.read_bytes())==r['sha256'] and stat.S_IMODE(s.st_mode)==r['mode']

def prevalidate(w,base,units,owner):
    j=load(w,units,owner)
    for u,r in j['units'].items():need(mask(base/u) or known(base/u,r,owner),'Unknown unit state: '+u)
    return j

def install_masks(w,base,units,owner):
    j=prevalidate(w,base,units,owner);need(j['state'] in ('SNAPSHOT','MASKING','MASKED'),'Cannot enter from this state')
    j['state']='MASKING';journal(w,j)
    for u in units:
        p=base/u
        if mask(p):continue
        need(known(p,j['units'][u],owner),'Unit changed: '+u)
        tmp=base/('.cs-v07-mask-'+uuid.uuid4().hex)
        try:
            tmp.symlink_to('/dev/null');os.replace(tmp,p);syncdir(base)
        finally:
            if exists(tmp):tmp.unlink()
    j['state']='MASKED';journal(w,j)

def restore_files(w,base,units,owner):
    j=prevalidate(w,base,units,owner);j['state']='RESTORING';journal(w,j)
    for u in reversed(units):
        p=base/u;r=j['units'][u]
        if known(p,r,owner):continue
        need(mask(p),'Unknown unit state: '+u)
        atomic_bytes(p,(w/'saved'/u).read_bytes(),r['mode'])
    for u,r in j['units'].items():need(known(base/u,r,owner),'Restore mismatch')
    return j

def self_test():
    count=0;owner=os.geteuid()
    for boundary in range(len(UNITS)+1):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);base=root/'units';base.mkdir();w=root/'work';w.mkdir(mode=0o700)
            for u in UNITS:atomic_bytes(base/u,('fixture '+u).encode(),0o644)
            j=snapshot(w,base,UNITS,owner)
            for u in UNITS[:boundary]:
                p=base/u;p.unlink();p.symlink_to('/dev/null')
            restore_files(w,base,UNITS,owner)
            need(all(known(base/u,j['units'][u],owner) for u in UNITS),'Partial recovery failed');count+=1
            # Test complete entry and restore, and refusal to overwrite unexpected content.
            j['state']='SNAPSHOT';journal(w,j);install_masks(w,base,UNITS,owner)
            need(all(mask(base/u) for u in UNITS),'Mask failure')
            p=base/UNITS[0];p.unlink();p.write_text('unexpected')
            try:restore_files(w,base,UNITS,owner)
            except RuntimeError:pass
            else:raise RuntimeError('Unknown file accepted')
            need(p.read_text()=='unexpected','Unexpected file overwritten')
    print(json.dumps({'result':'V07_SELF_TEST_PASS','partial_mask_recovery_cases':count,'unknown_unit_rejected':True,'live_changes':False},indent=2))

def props(u):
    return dict(x.split('=',1) for x in run('systemctl','show',u,'-p','LoadState','-p','ActiveState','-p','UnitFileState','-p','FragmentPath').splitlines() if '=' in x)

def inactive_mask(u):
    p=props(u);return mask(BASE/u) and p['LoadState']=='masked' and p['ActiveState']=='inactive'

def reload():run('systemctl','daemon-reload')

def systemd_test():
    need(os.geteuid()==0,'Root required');u='cloudstick-v07-lab-'+uuid.uuid4().hex+'.service';p=BASE/u
    w=Path(tempfile.mkdtemp(prefix='cloudstick-v07-systemd-',dir='/var/tmp'))
    print('Disposable service:',u,'workspace:',w,flush=True)
    need(not exists(p),'Fixture collision')
    atomic_bytes(p,b'[Unit]\nDescription=CloudStick disposable maintenance test\n[Service]\nType=simple\nExecStart=/bin/sleep infinity\nRuntimeMaxSec=120\nRestart=no\n',0o644)
    snapshot(w,BASE,(u,),0,(u,));reload();run('systemctl','start',u)
    need(props(u)['ActiveState']=='active','Fixture did not start')
    install_masks(w,BASE,(u,),0);reload();run('systemctl','stop',u)
    need(inactive_mask(u),'Fixture mask failed')
    denied=subprocess.run(['/usr/bin/systemctl','start',u],capture_output=True,timeout=30)
    need(denied.returncode!=0 and inactive_mask(u),'Masked start not rejected')
    j=restore_files(w,BASE,(u,),0);reload();run('systemctl','start',u)
    need(props(u)['ActiveState']=='active','Restored fixture did not start')
    run('systemctl','stop',u);need(known(p,j['units'][u],0),'Fixture changed')
    p.unlink();syncdir(BASE);reload();(w/'saved'/u).unlink();(w/'saved').rmdir();(w/'journal.json').unlink();w.rmdir()
    print(json.dumps({'result':'V07_SYSTEMD_TEST_PASS','real_systemd_mask_verified':True,'masked_start_rejected':True,'original_unit_restored':True,'fixture_cleaned':True,'production_services_modified':False,'production_image_modified':False},indent=2))

def load04():
    p=Path(__file__).resolve().with_name('CloudStick_Storage_Stage04.py');data=p.read_bytes()
    need(sha(data)==SHA04,'V0.4 dependency checksum mismatch')
    m=types.ModuleType('cs04');exec(compile(data,str(p),'exec'),m.__dict__);return m

def local_gate():
    need(os.geteuid()==0,'Root required');need(sys.stdin.isatty(),'Interactive local terminal required')
    need(not any(os.environ.get(k) for k in ('SSH_CONNECTION','SSH_CLIENT','SSH_TTY')),'Do not run over SSH')
    # Operator attestation is essential; TTY or UDC alone is not proof of disconnection.
    need(input('Physically disconnect scanner USB, use separate power and local console. Type '+CONFIRM+': ').strip()==CONFIRM,'Physical confirmation missing')
    private(ROOT,0)
    need(mask(BASE/'cloudstick.service') and inactive_mask('cloudstick.service'),'Legacy mask missing')
    need(not exists(Path('/var/lib/cloudstick-desktop/paused')),'Desktop pause present')
    states=list(Path('/sys/class/udc').glob('*/state'))
    need(states and all(p.read_text().strip()=='not attached' for p in states),'USB state not safe')

def image_id():
    s=regular(LIVE,0);return [s.st_dev,s.st_ino,s.st_size]

def restore_live(m):
    # This rehearsal has no preparation/activation operation; only restore the exact original unit files.
    with m.existing_locks() as lockcheck:
        j=load(WORK,UNITS,0);need(j['state']!='RESTORED','Rehearsal already restored');need(j['image']==image_id(),'Live image identity changed; manual recovery required')
        need(inactive_mask('cloudstick.service'),'Legacy mask missing');lockcheck()
        j=restore_files(WORK,BASE,UNITS,0);reload();lockcheck()
    for u in START:
        if u in j['active']:run('systemctl','start',u)
    for u in j['active']:
        if u in START:need(props(u)['ActiveState']=='active','Service not active: '+u)
    need(inactive_mask('cloudstick.service') and j['image']==image_id(),'Final identity or legacy mask failed')
    j['state']='RESTORED';journal(WORK,j)
    print(json.dumps({'result':'V07_REHEARSAL_RESTORED','production_image_replaced':False,'journal':str(WORK/'journal.json'),'reboot_tested':False,'power_loss_tested':False},indent=2))

def rehearse():
    local_gate();m=load04();need(not exists(WORK),'Existing rehearsal journal; use recover or review')
    with m.existing_locks() as lockcheck:
        active=[]
        for u in UNITS:
            p=props(u);need(p['LoadState']=='loaded' and p['FragmentPath']==str(BASE/u),'Unexpected service definition: '+u)
            need(p['ActiveState'] in ('active','inactive'),'Service busy: '+u)
            if p['ActiveState']=='active':active.append(u)
        need(set(START)<=set(active),'Expected running services missing')
        WORK.mkdir(mode=0o700);syncdir(ROOT);j=snapshot(WORK,BASE,UNITS,0,active,image_id())
        lockcheck();install_masks(WORK,BASE,UNITS,0);reload()
        for u in UNITS:run('systemctl','stop',u)
        need(all(inactive_mask(u) for u in UNITS),'Not all maintenance masks inactive')
        if run('findmnt','-rn','-o','TARGET').splitlines().count('/mnt/cloudstick_ro'):
            run('umount','/mnt/cloudstick_ro')
        lockcheck();m.offline_gate();need(j['image']==image_id(),'Image identity changed')
        j=load(WORK,UNITS,0);j['state']='OFFLINE';journal(WORK,j)
        print('V07_OFFLINE_GATE_PASS (no image preparation or activation)',flush=True)
    restore_live(m)

def main():
    os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('self-test','systemd-test'));a=p.parse_args()
    if a.action=='self-test':self_test()
    else:systemd_test()

if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,subprocess.SubprocessError) as e:
        print('STOP: '+str(e),file=sys.stderr)
        if exists(WORK):print('Rehearsal journal retained; do not manually restart USB services. Review before recover.',file=sys.stderr)
        raise SystemExit(1)

"""Review candidate for local-only production activation. Not an executable live CLI.
The disposable tests exercise the same decision logic, not the real service transition.
Do not deploy/enable before physical backup + candidate qualification and independent review.
"""
import os, re, json, shutil, stat, uuid
from pathlib import Path

CAPACITY=16*1024**3
RESERVE=10*1024**3+256*1024**2

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def read_json(path):
    st=path.lstat()
    need(path.resolve()==path and stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1 and not st.st_mode&0o077 and st.st_size<65536,'Unsafe journal or receipt')
    return json.loads(path.read_text())

def candidate_paths(ops,candidate_id):
    need(re.fullmatch(r'candidate-[0-9a-f]{32}',candidate_id) is not None,'Invalid candidate ID')
    w=ops/candidate_id
    for p in (ops,w,w/'restore'):
        st=p.lstat();need(p.resolve()==p and stat.S_ISDIR(st.st_mode) and st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o700,'Unsafe candidate workspace')
    return w,w/'restore'/'restored.verified.img',w/'restore'/'original.rollback.img'

def check_candidate(ops,backups,candidate_id,core):
    w,cand,old=candidate_paths(ops,candidate_id)
    j=read_json(w/'state.json'); r=j['result']; bid=j['backup_id']
    need(j['state']=='RESTORE_VERIFIED' and r['result']=='RESTORE_VERIFIED' and r['capacity_bytes']==CAPACITY,'Candidate not verified')
    need(re.fullmatch(r'[0-9a-f]{32}',bid) is not None,'Invalid backup ID')
    b=backups/bid; receipt=read_json(b/'receipt.json')
    need(receipt['operation_id']==bid and receipt['result']=='BACKUP_VERIFIED' and receipt['type']=='file-level' and receipt['archive']=='backup.verified.zip' and receipt['source_capacity_bytes']==CAPACITY and receipt['archive_sha256']==j['archive_sha256'],'Backup receipt mismatch')
    archive=b/'backup.verified.zip'; s=archive.lstat()
    need(archive.resolve()==archive and stat.S_ISREG(s.st_mode) and s.st_uid==0 and s.st_nlink==1 and not s.st_mode&0o077 and s.st_size==receipt['archive_bytes'],'Unsafe backup archive')
    need(core['digest'](archive)==receipt['archive_sha256'],'Backup checksum mismatch')
    need(not os.path.lexists(old),'Rollback already exists')
    s=cand.lstat();need(cand.resolve()==cand and stat.S_ISREG(s.st_mode) and s.st_uid==0 and s.st_nlink==1 and not s.st_mode&0o077 and s.st_size==CAPACITY,'Unsafe candidate image')
    core['assert_released'](cand); stamp=core['image_identity'](cand)
    need(core['digest'](cand)==r['image_sha256'] and core['image_identity'](cand)==stamp,'Candidate checksum mismatch or change')
    core['run']('fsck.fat','-n',str(cand));need(core['fat_identity'](cand)==r['volume_identity'],'Candidate FAT identity mismatch')
    need(core['image_identity'](cand)==stamp,'Candidate changed during verification')
    return cand,old,stamp,bid

def finalize_layout(core,live,cand,old,rec,offline_checkpoint):
    """Recovery never starts an exchange. It may finish retaining the original only."""
    layout=core['layout'](live,cand,old,rec)
    if layout=='EXCHANGED':
        offline_checkpoint()
        core['switch'](live,cand,old,rec,checkpoint=offline_checkpoint)
        layout='AFTER'
    return layout

def recover(c,m,safety,recovery,core,executor,rec):
    # Caller must have the physical-console gate and operation lock.
    need(rec['kind']=='restore-activation-v1' and re.fullmatch(r'[0-9a-f]{32}',rec['operation_id']) is not None,'Unknown transaction')
    need(rec['state'] in ('PREPARING','OFFLINE','SWITCH_INTENT','RESTORING_SERVICES'),'Unexpected recovery phase')
    w=executor.OPS/rec['operation_id'];executor.private(w)
    _,cand,old=candidate_paths(executor.OPS,rec['candidate_id'])
    m['guard'](recovery)
    with safety.existing_locks() as lockcheck:
        lockcheck();executor.ensure_no_private_mount(m,w)
        j=recovery.prevalidate(w,recovery.BASE,recovery.UNITS,0)
        need(j['image'] in (rec['original'],rec['expanded']) and set(j['active'])==set(recovery.START),'Unexpected service journal')
        def offline():
            lockcheck();safety.offline_gate();m['detached_controller']()
            for p in (cand,old):
                if os.path.lexists(p):core['assert_released'](p)
        layout=core['layout'](executor.LIVE,cand,old,rec)
        if layout!='BEFORE':need(rec['state'] in ('SWITCH_INTENT','RESTORING_SERVICES'),'Exchange without durable intent')
        layout=finalize_layout(core,executor.LIVE,cand,old,rec,offline)
        expected=rec['original'] if layout=='BEFORE' else rec['expanded']
        need(recovery.image_id()==expected,'Unexpected live image')
        j['image']=expected;recovery.journal(w,j)
        executor.save(c,rec,'RESTORING_SERVICES',image=expected,activation_outcome='CANCELLED' if layout=='BEFORE' else 'ACTIVATED')
    # Existing service-restoration path releases coordination locks before starting refresh.
    executor.restore_services(c,m,safety,recovery,rec)
    return rec['activation_outcome']

def activate(c,m,safety,recovery,core,executor,candidate_id):
    # NOT exported by CLI. Caller must first qualify the real backup and candidate flow,
    # pass physical-console authorization and own the persistent operation lock.
    c['require_idle'](executor.STATE);m['guard'](recovery)
    need(c['verify_services_restored']()['verified'],'Initial services not healthy')
    cand,old,stamp,bid=check_candidate(executor.OPS,executor.BACKUPS,candidate_id,core)
    need(shutil.disk_usage(executor.LIVE.parent).free>=RESERVE,'Storage reserve insufficient')
    op=uuid.uuid4().hex;w=executor.OPS/op
    with safety.existing_locks() as lockcheck:
        lockcheck();m['guard'](recovery);m['mount_ok']()
        active=[]
        for u in recovery.UNITS:
            p=recovery.props(u);need(p['LoadState']=='loaded' and p['FragmentPath']==str(recovery.BASE/u) and p['ActiveState'] in ('active','inactive'),'Unexpected service state')
            if p['ActiveState']=='active':active.append(u)
        need(set(active)==set(recovery.START),'Unexpected active services')
        original=recovery.image_id();expanded=core['identity'](cand)
        need(original[0]==expanded[0] and original[1]!=expanded[1] and original[2]==expanded[2]==CAPACITY,'Unsafe image identities')
        need(core['image_identity'](cand)==stamp,'Candidate changed')
        w.mkdir(mode=0o700);recovery.syncdir(executor.OPS)
        recovery.snapshot(w,recovery.BASE,recovery.UNITS,0,active,original)
        rec=dict(kind='restore-activation-v1',operation_id=op,candidate_id=candidate_id,backup_id=bid,original=original,expanded=expanded,image=original)
        executor.save(c,rec,'PREPARING')
        m['stop_before_mask'](recovery,recovery.UNITS,checkpoint=lockcheck)
        m['detached_controller']();recovery.install_masks(w,recovery.BASE,recovery.UNITS,0);recovery.reload()
        if Path('/sys/module/g_mass_storage').exists():m['detached_controller']();m['run']('/sbin/modprobe','-r','g_mass_storage')
        if executor.MOUNT in m['run']('findmnt','-rn','-o','TARGET').splitlines():m['mount_ok']();m['run']('umount',executor.MOUNT)
        def offline():
            lockcheck();safety.offline_gate();m['detached_controller']()
            for p in (cand,old):
                if os.path.lexists(p):core['assert_released'](p)
        offline();need(core['image_identity'](cand)==stamp,'Candidate changed before exchange')
        need(recovery.image_id()==original,'Original changed')
        j=recovery.load(w,recovery.UNITS,0);j['state']='OFFLINE';recovery.journal(w,j)
        executor.save(c,rec,'OFFLINE');executor.save(c,rec,'SWITCH_INTENT')
        core['switch'](executor.LIVE,cand,old,rec,checkpoint=offline)
    return recover(c,m,safety,recovery,core,executor,rec)

if __name__=='__main__':
    raise SystemExit('REVIEW ONLY: live activation disabled; physical qualification required')

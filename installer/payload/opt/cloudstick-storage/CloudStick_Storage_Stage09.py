#!/usr/bin/env python3
"""V0.9: offline preparation of a verified backup and expanded candidate only.
Never writes or replaces the live image; no activation command.
Run from the physical Pi console, with the USB host safely ejected and disconnected.
The tested V0.4/V0.7 dependencies must be present alongside this script.
"""
import argparse, hashlib, json, os, re, stat, subprocess, sys, tempfile, time, types, urllib.request, urllib.error, shutil
from pathlib import Path
from contextlib import contextmanager

DEPS = {
    'CloudStick_Storage_Stage04.py': '7a6e5a10c29565a622049e9837e2bc4db730c0606cc34d08cb887ed0d7790294',
    'CloudStick_Storage_Stage07.py': '554dcc174bb8cce4942fe2da6c02573058b2f94c030b2edc6de009c2868c1840',
}
ROOT=Path('/var/backups/cloudstick')
WORK=ROOT/'storage-v09-preparation'
BASE=Path('/etc/systemd/system')
LIVE=Path('/piusb.img')
MOUNT='/mnt/cloudstick_ro'
CONFIRM='SCANNER-DISCONNECTED-LOCAL-MAINTENANCE'

def need(ok,message):
    if not ok: raise RuntimeError(message)

def load_deps():
    result=[]
    for name, expected in DEPS.items():
        p=Path(__file__).resolve().with_name(name)
        data=p.read_bytes()
        need(hashlib.sha256(data).hexdigest()==expected,'Dependency checksum mismatch: '+name)
        m=types.ModuleType(name[:-3]);m.__file__=str(p)
        exec(compile(data,str(p),'exec'),m.__dict__)
        result.append(m)
    return result

def load_coordinator():
    # External protected installer pins break the Stage09/coordinator hash cycle.
    code = Path('/opt/cloudstick-storage')
    release = code/'backup-release-v1'
    def protected(path, directory=False):
        st = path.lstat()
        need(path.resolve()==path and st.st_uid==0 and not st.st_mode & 0o022
             and (stat.S_ISDIR(st.st_mode) if directory else
                  stat.S_ISREG(st.st_mode) and st.st_nlink==1),
             'Unsafe coordinator dependency: '+str(path))
    for directory in (code, release): protected(directory, True)
    pinfile = release/'backup_executor_pins.json'
    protected(pinfile)
    pins = json.loads(pinfile.read_text())
    need(set(pins)=={'coordinator.py','storage_core.py',
         'CloudStick_Storage_Stage04.py','CloudStick_Storage_Stage07.py',
         'CloudStick_Storage_Stage09.py','file_backup.py'}, 'Unexpected integrity manifest')
    verified = {}
    for name, digest in pins.items():
        path = (release if name=='file_backup.py' else code)/name
        protected(path)
        data = path.read_bytes()
        need(hashlib.sha256(data).hexdigest()==digest, 'Dependency checksum mismatch: '+name)
        verified[name] = data
    module = types.ModuleType('legacy_coordinator')
    module.__file__ = str(code/'coordinator.py')
    exec(compile(verified['coordinator.py'],module.__file__,'exec'),module.__dict__)
    module.verify_components()
    return module

@contextmanager
def shared_operation():
    coordinator = load_coordinator()
    folder = coordinator.TRANSACTIONS
    with coordinator.operation_lock(folder):
        coordinator.require_idle(folder)
        # An absent journal is IDLE only after the protected directory/lock
        # admission above. Reject private mounts even with a completed journal.
        targets = run('findmnt','-rn','-o','TARGET').splitlines()
        private = (str(folder/'operations'), '/var/backups/cloudstick/verified-backups')
        need(not any(t==p or t.startswith(p+'/') for t in targets for p in private),
             'Private backup mount still present; manual review required')
        yield


def run(*args,timeout=60):
    return subprocess.run(args,check=True,text=True,capture_output=True,timeout=timeout).stdout.strip()

def physical_console():
    # A sudo-allocated pty may conceal the original VT; inspect parent chain.
    need(os.geteuid()==0 and sys.stdin.isatty(),'Root and interactive physical console required')
    need(not any(os.environ.get(k) for k in ('SSH_CONNECTION','SSH_CLIENT','SSH_TTY')),'SSH is not permitted')
    pid=os.getpid(); seen=set(); vt=False
    while pid>1 and pid not in seen:
        seen.add(pid)
        comm=Path(f'/proc/{pid}/comm').read_text().strip()
        need(not comm.startswith('sshd'),'SSH ancestry detected')
        tty=run('ps','-p',str(pid),'-o','tty=')
        vt=vt or bool(re.fullmatch(r'tty[1-6]',tty))
        fields=Path(f'/proc/{pid}/status').read_text().splitlines()
        pid=int(next(x.split(':',1)[1].strip() for x in fields if x.startswith('PPid:')))
    need(vt,'Use the physical Pi text console (Ctrl+Alt+F2); remote/desktop terminals refused')
    need(input('Confirm safely ejected/disconnected scanner, separate Pi power and local access. Type '+CONFIRM+': ').strip()==CONFIRM,'Confirmation missing')

def detached_controller():
    states=list(Path('/sys/class/udc').glob('*/state'))
    need(bool(states) and all(p.read_text().strip()=='not attached' for p in states),'USB controller is not confirmed detached')

def guard(m7):
    need(m7.inactive_mask('cloudstick.service'),'Original backup service mask missing')
    need(not os.path.lexists('/var/lib/cloudstick-desktop/paused'),'Desktop pause marker present')
    detached_controller()

def mount_ok():
    text=run('findmnt','-rn','-M',MOUNT,'-o','SOURCE,FSTYPE,OPTIONS')
    fields=text.split()
    need(len(fields)==3 and fields[1]=='vfat' and 'ro' in fields[2].split(','),'Read-only VFAT mount not verified')
    source=fields[0]
    need(re.fullmatch(r'/dev/loop\d+',source),'Unexpected mount source')
    need(run('losetup','-n','-O','BACK-FILE',source)==str(LIVE),'Wrong backing file mounted')

def verify_restored(m7,j):
    for u in m7.START:
        need(m7.props(u)['ActiveState']=='active','Restored service not active: '+u)
    need(m7.inactive_mask('cloudstick.service') and m7.image_id()==j['image'],'Image identity or legacy mask changed')
    mount_ok()
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    for port,expected in ((8091,401),(8092,200)):
        try:
            response=opener.open(f'http://127.0.0.1:{port}/',timeout=10)
        except urllib.error.HTTPError as error:
            # HTTPError owns a response too, including the expected auth challenge.
            response=error
        with response as r:
            need(r.status==expected,'Local HTTP verification failed')

def check_preparation_released(m4, m7):
    prep=WORK/'preparation'
    if not os.path.lexists(prep): return
    m7.private(prep,0)
    targets=run('findmnt','-rn','-o','TARGET').splitlines()
    need(not any(t==str(prep) or t.startswith(str(prep)+'/') for t in targets),
         'Preparation mount still present; manual review required')
    for p in prep.glob('*.img'):
        m7.regular(p,0); m4.assert_released(p)


def prepare_offline(m4,m7,gib,check,original):
    def checkpoint():
        check();m4.offline_gate()
        need(original==m7.image_id(),'Original image identity changed')
    checkpoint()
    prep=WORK/'preparation'
    need(not os.path.lexists(prep),'Preparation workspace already exists')
    prep.mkdir(mode=0o700);m7.syncdir(WORK)
    m7.private(prep,0)
    old_journal=m4.journal
    def progress(work,state,**fields):
        old_journal(work,state,**fields)
        print('Preparation: '+state,flush=True)
    m4.journal=progress
    try:
        result=m4.prepare_candidate04(prep,LIVE,gib*m4.GIB,checkpoint=checkpoint)
    finally:
        m4.journal=old_journal
    checkpoint();check_preparation_released(m4,m7)
    need(result.get('result')=='PREPARE_PASS' and result.get('activation_supported') is False,
         'Candidate preparation did not pass')
    # Result is private and separate from service recovery journal.
    m7.atomic_bytes(WORK/'preparation-result.json',json.dumps(result,sort_keys=True).encode(),0o600)
    return result


def restore(m4,m7):
    with shared_operation():
        _restore_admitted(m4,m7)

def _restore_admitted(m4,m7):
    # Recovery is safe only because this program never replaces or edits the image.
    guard(m7)
    with m4.existing_locks() as check:
        j=m7.load(WORK,m7.UNITS,0)
        need(j['image']==m7.image_id(),'Original image identity changed; stop for manual review')
        need(set(j['active'])==set(m7.START),'Unexpected saved service state')
        check();check_preparation_released(m4,m7);m7.restore_files(WORK,BASE,m7.UNITS,0);m7.reload();check()
    # Refresh must run after release of the old USB lock; shared operation stays held.
    for u in ('cloudstick-gadget.service','cloudstick-direct-ui.service','cloudstick-maintenance.socket'):
        detached_controller();run('systemctl','start',u)
    run('systemctl','start','cloudstick-direct-refresh.service')
    for u in ('cloudstick-direct-refresh.timer','cloudstick-guardian.timer'):
        run('systemctl','start',u)
    verify_restored(m7,j)
    j['state']='RESTORED';m7.journal(WORK,j)
    print(json.dumps({'result':'V09_SERVICES_RESTORED','offline_gate_previously_reached': (WORK/'offline-confirmed').is_file(),'local_http_verified':True,'read_only_mount_verified':True,'original_image_identity_unchanged':True,'image_contents_hash_verified_by_service_restore':False,'production_image_replaced':False,'power_loss_tested':False,'journal':str(WORK/'journal.json')},indent=2))

def stop_before_mask(m7, units, *, command=run, disconnect=detached_controller, checkpoint=lambda:None):
    # Timer/socket triggers MUST be stopped before their targets disappear.
    triggers=tuple(u for u in units if u.endswith(('.timer','.socket')))
    targets=tuple(u for u in units if u not in triggers)
    for group in (triggers,targets):
        for u in group:
            disconnect();checkpoint()
            print('Stopping '+u,flush=True)
            command('systemctl','stop',u)
        for u in group:
            need(m7.props(u)['ActiveState']=='inactive','Not inactive before masking: '+u)
    checkpoint()
    need(all(m7.props(u)['ActiveState']=='inactive' for u in units),'Unit restarted before masking')


def prepare(m4,m7,gib):
    with shared_operation():
        _prepare_admitted(m4,m7,gib)

def _prepare_admitted(m4,m7,gib):
    guard(m7);m7.private(ROOT,0)
    for old in (ROOT/'storage-v08-rehearsal',ROOT/'storage-v081-rehearsal'):
        need(m7.load(old,m7.UNITS,0)['state']=='RESTORED','Previous rehearsal not restored')
    need((ROOT/'storage-v081-rehearsal'/'offline-confirmed').is_file(),'Successful V0.8.1 rehearsal required')
    need(all(shutil.which(t) for t in m4.TOOLS),'Required tool missing')
    need(LIVE.stat().st_dev==ROOT.stat().st_dev,'Unexpected backing storage device')
    need(any(x['gib']==gib and x['eligible_by_space_only'] for x in m4.options04(LIVE.stat().st_size,shutil.disk_usage(ROOT).free)),'Insufficient storage or invalid capacity')
    need(not os.path.lexists(WORK),'Existing V0.9 workspace: recover or review; do not overwrite')
    with m4.existing_locks() as check:
        active=[]
        for u in m7.UNITS:
            p=m7.props(u)
            need(p['LoadState']=='loaded' and p['FragmentPath']==str(BASE/u),'Unexpected unit definition: '+u)
            need(p['ActiveState'] in ('active','inactive'),'Service busy: '+u)
            if p['ActiveState']=='active':active.append(u)
        need(set(active)==set(m7.START),'Transient service is running or expected service missing; retry only after review')
        mount_ok();detached_controller();check()
        need(any(x['gib']==gib and x['eligible_by_space_only'] for x in m4.options04(LIVE.stat().st_size,shutil.disk_usage(ROOT).free)),'Storage eligibility changed')
        WORK.mkdir(mode=0o700);m7.syncdir(ROOT)
        j=m7.snapshot(WORK,BASE,m7.UNITS,0,active,m7.image_id())
        # The saved definitions and journal are durable before any service changes.
        print('Saved original service definitions and recovery journal',flush=True)
        stop_before_mask(m7,m7.UNITS,checkpoint=check)
        print('All services inactive; applying persistent masks',flush=True)
        detached_controller();check();m7.install_masks(WORK,BASE,m7.UNITS,0);m7.reload()
        need(all(m7.inactive_mask(u) for u in m7.UNITS),'Maintenance masks not all inactive')
        # Masking may change systemd ExecStop behavior; explicitly release only
        # the known gadget module if it remains, never force unload or detach.
        if Path('/sys/module/g_mass_storage').exists():
            detached_controller();run('/sbin/modprobe','-r','g_mass_storage')
        targets=run('findmnt','-rn','-o','TARGET').splitlines()
        if MOUNT in targets:
            mount_ok();run('umount',MOUNT)
        check();m4.offline_gate();need(j['image']==m7.image_id(),'Original image identity changed')
        j=m7.load(WORK,m7.UNITS,0);j['state']='OFFLINE';m7.journal(WORK,j)
        m7.atomic_bytes(WORK/'offline-confirmed',b'original image only\n',0o600)
        print('V09_OFFLINE_GATE_PASS — original image unchanged',flush=True)
        result=prepare_offline(m4,m7,gib,check,j['image'])
        print('V09_PREPARATION_PASS — candidate is NOT activated',flush=True)
    print('Restoring original service configuration',flush=True)
    _restore_admitted(m4,m7)
    # The source may change after service restoration; never treat this candidate
    # as automatically current or authorized for activation.
    print(json.dumps(dict(result='V09_PREPARE_AND_RESTORE_PASS',
        candidate_workspace=str(WORK/'preparation'),
        target_bytes=result['target_bytes'],files_verified=result['files_verified'],
        directories_verified=result['directories_verified'],
        source_hash_verified_during_offline_preparation=True,
        live_image_replaced=False,activation_supported=False,
        candidate_requires_fresh_source_verification=True),indent=2))

def preparation_self_test():
    # In-memory orchestration doubles plus a private temporary directory. No
    # real systemd, mounts, /piusb.img or production workspaces are accessed.
    from unittest.mock import patch
    from types import SimpleNamespace
    calls=[]
    identity=[1,2,3]
    def fake_gate(): calls.append('gate')
    def fake_journal(*a,**k): pass
    def fake_prepare(work,source,size,checkpoint):
        calls.append('prepare');checkpoint()
        need(source.name=='fixture.img' and size==16,'Wrong fixture arguments')
        (work/'backup.verified.img').write_bytes(b'fixture')
        (work/'candidate.review.img').write_bytes(b'fixture')
        return {'result':'PREPARE_PASS','activation_supported':False}
    m4=SimpleNamespace(GIB=1,offline_gate=fake_gate,journal=fake_journal,
        prepare_candidate04=fake_prepare,assert_released=lambda p:calls.append('released'))
    m7=SimpleNamespace(image_id=lambda:identity,syncdir=lambda p:None,
        private=lambda p,o:None,regular=lambda p,o:None,
        atomic_bytes=lambda p,b,m:p.write_bytes(b))
    with tempfile.TemporaryDirectory(prefix='cs-v09-orchestration-') as tmp:
        work=Path(tmp); live=work/'fixture.img'
        with patch.dict(globals(),{'WORK':work,'LIVE':live,'run':lambda *a:''}):
            try: prepare_offline(m4,m7,16,lambda:None,[9,9,9])
            except RuntimeError: pass
            else: raise RuntimeError('Changed image accepted')
            need(not (work/'preparation').exists(),'Gate failure created workspace')
            r=prepare_offline(m4,m7,16,lambda:calls.append('lock'),identity)
            need(r['result']=='PREPARE_PASS' and (work/'preparation-result.json').is_file(),
                 'Verified preparation result missing')
            need(calls.index('gate')<calls.index('prepare') and calls.count('released')==2,
                 'Preparation gate or release checks missing')
            try: prepare_offline(m4,m7,16,lambda:None,identity)
            except RuntimeError: pass
            else: raise RuntimeError('Existing workspace overwritten')
            with patch.dict(globals(),{'run':lambda *a:str(work/'preparation'/'source-mount')}):
                try: check_preparation_released(m4,m7)
                except RuntimeError: pass
                else: raise RuntimeError('Attached preparation mount accepted')
    with tempfile.TemporaryDirectory(prefix='cs-v09-failure-') as tmp:
        work=Path(tmp)
        def fail(*a,**k): raise RuntimeError('fixture failure')
        m4.prepare_candidate04=fail
        with patch.dict(globals(),{'WORK':work,'LIVE':work/'fixture.img'}):
            try: prepare_offline(m4,m7,16,lambda:None,identity)
            except RuntimeError: pass
            else: raise RuntimeError('Preparation failure accepted')
            need(not (work/'preparation-result.json').exists() and m4.journal is fake_journal,
                 'Failure published success or left journal hook')
    print('V09_ORCHESTRATION_TEST_PASS: identity gate, preparation result, duplicate rejection, mount rejection, failure isolation')


def self_test(m4,m7):
    m7.self_test()
    # Verify the exact gate sets match before exposing the real rehearsal.
    need(set(m4.MASK_REQUIRED)==set(m7.UNITS)|{'cloudstick.service'},'Offline gate unit set mismatch')
    need(set(m7.START)<=set(m7.UNITS),'Restore order mismatch')
    class Fake:
        def __init__(self): self.states={u:'active' for u in m7.UNITS}
        def props(self,u): return {'ActiveState':self.states[u]}
    f=Fake();calls=[]
    triggers=[u for u in m7.UNITS if u.endswith(('.timer','.socket'))]
    def stop(*args):
        u=args[-1]
        if u not in triggers: need(all(f.states[t]=='inactive' for t in triggers),'Trigger order violation')
        calls.append(u);f.states[u]='inactive'
    stop_before_mask(f,m7.UNITS,command=stop,disconnect=lambda:None)
    need(calls[:len(triggers)]==triggers and len(calls)==len(m7.UNITS),'Shutdown order mismatch')
    f=Fake()
    try: stop_before_mask(f,m7.UNITS,command=lambda *a:None,disconnect=lambda:None)
    except RuntimeError: pass
    else: raise RuntimeError('Active trigger accepted')
    preparation_self_test()
    print('V09_SELF_TEST_PASS: pinned dependencies, mask recovery fixtures, gate inventory, trigger ordering and rejection')

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('self-test','prepare','recover'));p.add_argument('--gib',type=int,choices=(8,16,24,32));a=p.parse_args()
    need((a.action=='prepare')==(a.gib is not None),'Specify --gib only with prepare')
    m4,m7=load_deps()
    if a.action=='self-test':self_test(m4,m7);return
    physical_console()
    if a.action=='prepare':prepare(m4,m7,a.gib)
    else:restore(m4,m7)

if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,KeyError,subprocess.SubprocessError,StopIteration,KeyboardInterrupt) as e:
        print('STOP: '+str(e),file=sys.stderr)
        if os.path.lexists(WORK):
            print('Workspace retained. Do not manually unmask or restart USB services. Keep host disconnected; use local recover after reviewing journal.',file=sys.stderr)
        raise SystemExit(1)

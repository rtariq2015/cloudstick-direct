"""Atomic image replacement and recovery rehearsal, restricted to private disposable files.
No production activation entry point. Uses the existing storage core's actual exchange.
"""
import json, os, runpy, stat, tempfile
from pathlib import Path

ROOT = Path('/opt/cloudstick-storage')

def need(ok, msg):
    if not ok: raise RuntimeError(msg)

def private(work):
    s=work.lstat()
    need(work.resolve()==work and work.parent==Path('/var/tmp') and work.name.startswith('cloudstick-switch-lab-') and stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o700,'Disposable private workspace required')

def paths(work):
    private(work)
    return work/'live.img',work/'candidate.img',work/'rollback.img'

def plan(work,core):
    live,cand,old=paths(work)
    need(not os.path.lexists(old) and not os.path.lexists(work/'state.json'),'Existing transaction')
    a,b=core['identity'](live),core['identity'](cand)
    need(a[0]==b[0] and a[1]!=b[1] and a[2]==b[2] and a[2]>0,'Invalid fixture images')
    j=dict(original=a,expanded=b)
    core['journal'](work,'SWITCH_INTENT',**j)
    return j

def recover(work,core,checkpoint=lambda:None):
    live,cand,old=paths(work)
    p=work/'state.json';s=p.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_nlink==1 and not s.st_mode&0o077 and s.st_size<65536,'Unsafe journal')
    j=json.loads(p.read_text());need(set(j)=={'state','original','expanded'} and j['state'] in ('SWITCH_INTENT','COMPLETED','CANCELLED'),'Invalid journal')
    layout=core['layout'](live,cand,old,j)
    # Recovery never initiates a replacement if the exchange did not occur.
    if layout=='BEFORE':
        need(j['state'] in ('SWITCH_INTENT','CANCELLED'),'Unexpected completed layout')
        core['journal'](work,'CANCELLED',original=j['original'],expanded=j['expanded'])
        return 'CANCELLED'
    need(j['state']!='CANCELLED','Unexpected cancelled layout')
    core['switch'](live,cand,old,j,checkpoint=checkpoint)
    core['journal'](work,'COMPLETED',original=j['original'],expanded=j['expanded'])
    return 'COMPLETED'

def activate(work,core,checkpoint=lambda:None):
    j=plan(work,core)
    live,cand,old=paths(work)
    core['switch'](live,cand,old,j,checkpoint=checkpoint)
    core['journal'](work,'COMPLETED',**j)

if __name__=='__main__':
    print('Production activation disabled. Run test_activation.py for disposable rehearsal.')
